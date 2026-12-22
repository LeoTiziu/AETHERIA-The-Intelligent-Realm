"""Avaliação de TODAS as ações candidatas da P11 (para telemetria e para o challenger em SHADOW).

Reproduz exatamente a regra de `morsm_ai.static.p11_runtime.decide` (mesmo ET, mesma ordem, mesmo desempate por T_pred) e acrescenta, por ação,
os motivos de rejeição. A igualdade da ação final com `p11_runtime.decide` é verificada nos testes e na equivalência pós-upgrade.
Com λ = 0 (P11 congelada), quality_lcb = p − λU = p e delta_lcb = d − λ·dU = d: os campos existem para versões futuras com λ > 0.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from morsm_ai.static import p11_runtime as PR


def evaluate(obj: dict, F1: pd.DataFrame, A: pd.DataFrame, qmin: float = PR.P_MIN, delta: float = PR.DELTA, calibrator=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """obj: dicionário congelado (ac, maha, thr, lambda, t_out). Retorna (H por caso×ação, decisão por caso)."""
    ac, lam, t_out = obj["ac"], obj["lambda"], obj["t_out"]
    fcols = ac.fcols
    H = PR.hyp(F1, A, fcols)
    P = ac.tree_probs(H)
    H["p"], H["U"] = P.mean(0), P.std(0)   # média crua das árvores, como em p11_runtime.decide
    m0pos = H.reset_index(drop=True).groupby("case_id").apply(lambda g: g.index[g.action == "M0"][0], include_groups=False)
    m0idx = H.case_id.map(m0pos).to_numpy()
    Dl = P - P[:, m0idx]
    H["d"], H["dU"] = Dl.mean(0), Dl.std(0)
    if calibrator is not None:   # challenger calibrado: calibra a média (p) e recalcula d = p_cal(a) − p_cal(M0); U e dU ficam os crus das árvores
        pc = calibrator.transform(H.p.to_numpy())
        H["p"], H["d"] = pc, pc - pc[m0idx]
    H["T_pred"] = H.T_in + t_out
    H["quality_lcb"] = H.p - lam * H.U
    H["delta_lcb"] = H.d - lam * H.dU
    H["feasible_quality"] = H.quality_lcb >= qmin
    H["feasible_noninferiority"] = H.delta_lcb >= -delta
    H["ok"] = H.feasible_quality & H.feasible_noninferiority
    dmap = dict(zip(F1.case_id, obj["maha"].dist(F1)))
    rows = []
    H["rank_cost"] = np.nan
    H["selected"] = False
    H["rejection_reason"] = None
    for cid, g in H.groupby("case_id", sort=False):
        f = g[g.ok].sort_values("T_pred")
        act = f.iloc[0].action if len(f) else "M0"
        ood = bool(dmap[cid] > obj["thr"])
        final = "M1" if ood else act
        for i, r in g.iterrows():
            if r.action == final:
                why = None
            elif ood:
                why = "ood_override_M1"
            elif not r.feasible_quality and not r.feasible_noninferiority:
                why = "quality_and_noninferiority"
            elif not r.feasible_quality:
                why = "quality_below_qmin"
            elif not r.feasible_noninferiority:
                why = "noninferiority_vs_M0"
            else:
                why = "feasible_but_costlier"
            H.at[i, "rejection_reason"] = why
            H.at[i, "selected"] = r.action == final
        H.loc[f.index, "rank_cost"] = np.arange(1, len(f) + 1)
        row = g[g.action == final].iloc[0]
        rows.append({"case_id": cid, "acao_P10": act, "acao_P11": final, "ood_flag": ood, "mahalanobis": float(dmap[cid]), "p_pred": float(row.p), "U": float(row.U),
                     "d_pred_vs_M0": float(row.d), "T_pred": float(row.T_pred), "n_viaveis": int(g.ok.sum()), "fallback_M0": act == "M0" and not ood})
    H["feasible_cost"] = H.rank_cost == 1
    return H, pd.DataFrame(rows)


def candidates_payload(H: pd.DataFrame, case_id: str) -> list[dict]:
    g = H[H.case_id == case_id]
    return [{"action_id": r.action, "predicted_quality": float(r.p), "predicted_uncertainty": float(r.U), "predicted_delta_vs_M0": float(r.d),
             "quality_lcb": float(r.quality_lcb), "delta_lcb": float(r.delta_lcb), "predicted_tokens": float(r.T_pred), "exact_logical_tokens": int(r.T_in),
             "feasible_quality": bool(r.feasible_quality), "feasible_noninferiority": bool(r.feasible_noninferiority), "feasible_cost": bool(r.feasible_cost),
             "rejection_reason": r.rejection_reason, "selected": bool(r.selected)} for r in g.itertuples()]
