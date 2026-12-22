"""MORSM-AI Adaptive — drift (§63), gates de promoção (§67) e domínio candidato a partir de casos OOD (§64). Determinístico."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

Q_MIN, DELTA, E_MIN, HARM = 0.65, 0.05, 0.20, -0.10
PSI_ALERT, KS_ALPHA = 0.25, 0.01


def psi(ref: np.ndarray, cur: np.ndarray, bins: int = 10) -> float:
    ref, cur = np.asarray(ref, float), np.asarray(cur, float)
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref) + 1e-6
    c = np.histogram(cur, edges)[0] / len(cur) + 1e-6
    return float(np.sum((c - r) * np.log(c / r)))


def feature_drift(ref: pd.DataFrame, cur: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for c in cols:
        a, b = ref[c].to_numpy(float), cur[c].to_numpy(float)
        sd = np.std(a) or 1.0
        rows.append({"feature": c, "PSI": psi(a, b), "KS_p": float(stats.ks_2samp(a, b).pvalue), "energy_std": float(stats.energy_distance(a / sd, b / sd))})
    D = pd.DataFrame(rows)
    D["alerta"] = (D.PSI > PSI_ALERT) | (D.KS_p < KS_ALPHA / max(len(cols), 1))
    return D


def drift_report(ref: pd.DataFrame, cur: pd.DataFrame, cols: list[str], maha, thr: float, ref_archetypes: pd.Series, cur_archetypes: pd.Series,
                 cur_labeled: pd.DataFrame | None = None, ref_fallback: float | None = None, cur_fallback: float | None = None,
                 ref_tokens: np.ndarray | None = None, cur_tokens: np.ndarray | None = None) -> dict:
    fd = feature_drift(ref, cur, cols)
    dref, dcur = maha.dist(ref), maha.dist(cur)
    rep = {"feature_drift_n_alertas": int(fd.alerta.sum()), "feature_drift_top": fd.sort_values("PSI", ascending=False).head(5).to_dict("records"),
           "ood_rate_ref": float((dref > thr).mean()), "ood_rate_cur": float((dcur > thr).mean()), "mahalanobis_mediana_ref": float(np.median(dref)), "mahalanobis_mediana_cur": float(np.median(dcur))}
    ra, ca = ref_archetypes.value_counts(normalize=True), cur_archetypes.value_counts(normalize=True)
    keys = sorted(set(ra.index) | set(ca.index))
    r_, c_ = np.array([ra.get(k, 0) for k in keys]) + 1e-6, np.array([ca.get(k, 0) for k in keys]) + 1e-6
    rep["archetype_PSI"] = float(np.sum((c_ - r_) * np.log(c_ / r_)))
    if cur_labeled is not None and len(cur_labeled):
        res = cur_labeled.Y - cur_labeled.p_pred
        rep["calibracao_residuo_medio"] = float(res.mean())
        rep["calibracao_residuo_ic95"] = [float(res.mean() - 1.96 * res.std(ddof=1) / np.sqrt(len(res))), float(res.mean() + 1.96 * res.std(ddof=1) / np.sqrt(len(res)))]
        rep["qualidade_observada"] = float(cur_labeled.Y.mean())
    if ref_fallback is not None and cur_fallback is not None:
        rep["fallback_ref"], rep["fallback_cur"] = ref_fallback, cur_fallback
    if ref_tokens is not None and cur_tokens is not None:
        rep["token_PSI"] = psi(np.log(ref_tokens), np.log(cur_tokens))
    flags = {"feature": rep["feature_drift_n_alertas"] > 0, "ood_rate": rep["ood_rate_cur"] > max(2 * rep["ood_rate_ref"], 0.05), "archetype": rep["archetype_PSI"] > PSI_ALERT,
             "calibration": bool(cur_labeled is not None and len(cur_labeled) and not (rep["calibracao_residuo_ic95"][0] <= 0 <= rep["calibracao_residuo_ic95"][1])),
             "tokens": rep.get("token_PSI", 0) > PSI_ALERT, "fallback": bool(ref_fallback is not None and cur_fallback is not None and abs(cur_fallback - ref_fallback) > 0.10)}
    rep["flags"], rep["DRIFT"] = flags, any(flags.values())
    return rep


def _fam_boot_lcb(v_by_fam: np.ndarray, rng, alpha=0.05, B=5000) -> float:
    idx = rng.integers(0, len(v_by_fam), (B, len(v_by_fam)))
    return float(np.quantile(v_by_fam[idx].mean(1), alpha))


def promotion_gates(V: pd.DataFrame, seed: int = 20280701, min_coverage: float = 0.90) -> tuple[dict, dict]:
    """V: uma linha por caso avaliável com colunas family_id, archetype, Y_ch, T_ch (challenger), Y_cp, T_cp (champion), Y0, T0 (M0),
    p_ch (previsão do challenger), ood_ch (bool), evaluable (bool: ação do challenger observada). Gates §67 (todos devem passar)."""
    rng = np.random.default_rng(seed)
    cov = float(V.evaluable.mean())
    E = V[V.evaluable]
    F = E.groupby("family_id").agg(q=("Y_ch", "mean"), q0=("Y0", "mean"), qc=("Y_cp", "mean"), T=("T_ch", "sum"), T0=("T0", "sum"), Tc=("T_cp", "sum"))
    lcb_q = _fam_boot_lcb(F.q.to_numpy(), rng)
    lcb_d = _fam_boot_lcb((F.q - F.q0).to_numpy(), rng)
    lcb_dc = _fam_boot_lcb((F.q - F.qc).to_numpy(), rng)
    lcb_s = _fam_boot_lcb((1 - F["T"] / F.T0).to_numpy(), rng)
    cal = abs(float((E.Y_ch - E.p_ch).mean()))
    arch = E.groupby("archetype").apply(lambda g: (g.Y_ch - g.Y0).mean(), include_groups=False)
    ood_ok = E[E.ood_ch].Y_ch.mean() >= E[E.ood_ch].Y0.mean() - DELTA if E.ood_ch.any() else True
    m = {"cobertura_avaliavel": cov, "lcb_q": lcb_q, "lcb_d_vs_M0": lcb_d, "lcb_d_vs_champion": lcb_dc, "lcb_economia": lcb_s, "erro_calibracao": cal,
         "pior_arquetipo": arch.idxmin(), "d_pior_arquetipo": float(arch.min()), "n_familias": int(len(F))}
    g = {"quality_gate": lcb_q >= Q_MIN, "noninferiority_gate": lcb_d >= -DELTA and lcb_dc >= -DELTA, "economy_gate": lcb_s >= E_MIN, "calibration_gate": cal <= 0.05,
         "OOD_gate": bool(ood_ok), "worst_domain_gate": float(arch.min()) > HARM, "robustness_gate": cov >= min_coverage}
    return {k: ("PASS" if v else "FAIL") for k, v in g.items()}, m


def candidate_domains(F_ood: pd.DataFrame, cols: list[str], min_support: int = 50, min_families: int = 5, k_max: int = 4, seed: int = 0) -> list[dict]:
    """§64: agrupa casos OOD; só propõe domínio com suporte mínimo (casos e famílias). Nunca cria expert a partir de poucos casos."""
    if len(F_ood) < min_support:
        return [{"status": "SUPORTE_INSUFICIENTE", "n_ood": int(len(F_ood)), "min_support": min_support}]
    from sklearn.cluster import KMeans
    Z = F_ood[cols].to_numpy(float)
    Z = (Z - Z.mean(0)) / (Z.std(0) + 1e-9)
    out = []
    lab = KMeans(n_clusters=min(k_max, len(F_ood) // min_support or 1), n_init=10, random_state=seed).fit_predict(Z)
    for k in np.unique(lab):
        g = F_ood[lab == k]
        ok = len(g) >= min_support and g.family_id.nunique() >= min_families
        out.append({"cluster": int(k), "n": int(len(g)), "familias": int(g.family_id.nunique()), "status": "CANDIDATO_NOVO_DOMINIO" if ok else "SUPORTE_INSUFICIENTE"})
    return out
