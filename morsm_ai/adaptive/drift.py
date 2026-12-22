"""Drift separado por natureza (feature, prediction, policy, quality, cost, ood). Drift apenas ABRE treino de challenger; nunca promove.
Referência: snapshot de features do treino do champion (08B.1 DEV) e/ou uma janela de referência da telemetria."""
from __future__ import annotations

import numpy as np
import pandas as pd

from morsm_ai.adaptive import monitor as MON

PSI_ALERT = MON.PSI_ALERT


def _psi_cat(ref: pd.Series, cur: pd.Series) -> float:
    ra, ca = ref.value_counts(normalize=True), cur.value_counts(normalize=True)
    keys = sorted(set(ra.index) | set(ca.index), key=str)
    r = np.array([ra.get(k, 0) for k in keys]) + 1e-6
    c = np.array([ca.get(k, 0) for k in keys]) + 1e-6
    return float(np.sum((c - r) * np.log(c / r)))


def _boot_diff(a, b, B=2000, seed=0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return None
    rng = np.random.default_rng(seed)
    d = [rng.choice(b, len(b)).mean() - rng.choice(a, len(a)).mean() for _ in range(B)]
    return [float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975))]


def report(ref_feat: pd.DataFrame, cur_feat: pd.DataFrame, cols: list[str], ref_req: pd.DataFrame | None, cur_req: pd.DataFrame) -> dict:
    """ref_feat/cur_feat: features F1; ref_req/cur_req: linhas da tabela requests (p_selected, selected_action, quality_value, logical_input_tokens, ood_flag)."""
    out = {}
    fd = MON.feature_drift(ref_feat, cur_feat, [c for c in cols if c in ref_feat and c in cur_feat]) if len(cur_feat) >= 20 else None
    out["feature_drift"] = {"n_alertas": int(fd.alerta.sum()) if fd is not None else None, "top": fd.sort_values("PSI", ascending=False).head(5).to_dict("records") if fd is not None else [],
                            "alert": bool(fd is not None and fd.alerta.any()), "n_cur": int(len(cur_feat))}
    if ref_req is not None and len(ref_req) >= 20 and len(cur_req) >= 20:
        p_ref, p_cur = ref_req.p_selected.dropna().to_numpy(float), cur_req.p_selected.dropna().to_numpy(float)
        ps = MON.psi(p_ref, p_cur) if len(p_ref) > 10 and len(p_cur) > 10 else None
        out["prediction_drift"] = {"PSI_p": ps, "alert": bool(ps is not None and ps > PSI_ALERT)}
        pa = _psi_cat(ref_req.selected_action, cur_req.selected_action)
        out["policy_drift"] = {"PSI_actions": pa, "alert": pa > PSI_ALERT, "dist_ref": ref_req.selected_action.value_counts(normalize=True).to_dict(),
                               "dist_cur": cur_req.selected_action.value_counts(normalize=True).to_dict()}
        qr, qc = ref_req.quality_value.dropna(), cur_req.quality_value.dropna()
        ci = _boot_diff(qr, qc)
        out["quality_drift"] = {"mean_ref": float(qr.mean()) if len(qr) else None, "mean_cur": float(qc.mean()) if len(qc) else None, "diff_ic95": ci,
                                "alert": bool(ci is not None and (ci[1] < 0))}
        tr, tc = ref_req.logical_input_tokens.dropna().to_numpy(float), cur_req.logical_input_tokens.dropna().to_numpy(float)
        pc = MON.psi(np.log1p(tr), np.log1p(tc)) if len(tr) > 10 and len(tc) > 10 else None
        out["cost_drift"] = {"PSI_log_tokens": pc, "alert": bool(pc is not None and pc > PSI_ALERT)}
        orr, ocr = float(ref_req.ood_flag.astype(float).mean()), float(cur_req.ood_flag.astype(float).mean())
        out["ood_drift"] = {"rate_ref": orr, "rate_cur": ocr, "alert": ocr > max(2 * orr, 0.05)}
    else:
        for k in ("prediction_drift", "policy_drift", "quality_drift", "cost_drift", "ood_drift"):
            out[k] = {"alert": False, "nota": "janela insuficiente (< 20 requisições)"}
    out["DRIFT"] = any(v.get("alert") for v in out.values() if isinstance(v, dict))
    out["acao"] = "abrir treino de challenger" if out["DRIFT"] else "nenhuma"
    out["nota"] = "drift não implica promoção"
    return out
