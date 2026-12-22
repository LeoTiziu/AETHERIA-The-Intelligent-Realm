"""Agregações da telemetria (diária, semanal, mensal e por dimensão) e IC por bootstrap agrupado (família/projeto) quando houver unidade agrupável.
Economia sempre rotulada: `_cf` = contrafactual (M0 renderizado, sem chamada); qualidade só de rótulos observados."""
from __future__ import annotations

import numpy as np
import pandas as pd

DIMS = ("model", "provider", "project_hash", "archetype", "size_bucket", "policy", "selected_action", "static_version", "ood_zone", "origin")
PERIODS = {"daily": "D", "weekly": "W-MON", "monthly": "MS"}


def _num(R: pd.DataFrame, c: str) -> pd.Series:
    return pd.to_numeric(R[c], errors="coerce") if c in R else pd.Series(dtype=float)


def indicators(R: pd.DataFrame) -> dict:
    if R.empty:
        return {"total_requests": 0}
    t0, t1 = _num(R, "M0_counterfactual_input_tokens"), _num(R, "logical_input_tokens")
    q = _num(R, "quality_value")
    lab = R[q.notna()]
    succ = float(q.sum()) if q.notna().any() else None
    tot_used = float(t1.sum()) if t1.notna().any() else None
    acts = R.selected_action.value_counts(normalize=True).to_dict() if "selected_action" in R else {}
    out = {"total_requests": int(len(R)), "total_tokens_original_cf": float(t0.sum()) if t0.notna().any() else None, "total_tokens_optimized_logical": tot_used,
           "total_tokens_saved_cf": float((t0 - t1).sum()) if t0.notna().any() else None,
           "token_saving_pct_cf": float(100 * (1 - t1.sum() / t0.sum())) if t0.notna().any() and t0.sum() else None,
           "provider_tokens_total": float(_num(R, "provider_total_tokens").sum()) if _num(R, "provider_total_tokens").notna().any() else None,
           "estimated_cost_avoided": None, "labeled_requests": int(len(lab)), "mean_quality": float(q.mean()) if q.notna().any() else None,
           "tokens_per_success_logical": (tot_used / succ) if (tot_used is not None and succ) else None,
           "fallback_rate": float(_num(R, "fallback_used").mean()) if "fallback_used" in R else None, "ood_rate": float(_num(R, "ood_flag").mean()) if "ood_flag" in R else None,
           "recovery_rate": float(_num(R, "recovery_enabled").mean()) if "recovery_enabled" in R else None,
           "compression_rate": float((R.selected_action.isin(["M0"]) == False).mean()) if "selected_action" in R else None,  # noqa: E712
           "action_distribution": acts, "mean_decision_ms": float(_num(R, "decision_time_ms").mean()) if "decision_time_ms" in R else None,
           "mean_llm_total_ms": float(_num(R, "llm_total_ms").mean()) if _num(R, "llm_total_ms").notna().any() else None,
           "llm_requests": int(R.llm_status.notna().sum()) if "llm_status" in R else 0}
    if len(lab) >= 20 and "p_selected" in R:
        p = np.clip(_num(lab, "p_selected").to_numpy(float), 1e-4, 1 - 1e-4)
        y = _num(lab, "quality_value").to_numpy(float)
        ok = ~np.isnan(p) & ~np.isnan(y)
        if ok.sum() >= 20:
            p, y = p[ok], y[ok]
            out.update({"calibration_error": float(abs(np.mean(y - p))), "brier": float(np.mean((p - y) ** 2)),
                        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))})
            try:
                from sklearn.metrics import average_precision_score, roc_auc_score
                if len(np.unique(y)) == 2:
                    out.update({"auroc": float(roc_auc_score(y, p)), "auprc": float(average_precision_score(y, p))})
            except Exception:  # noqa: BLE001
                pass
    return out


def grouped_ci(R: pd.DataFrame, value: str, group: str = "family_id", B: int = 2000, seed: int = 0) -> list | None:
    X = R[[group, value]].dropna() if group in R and value in R else pd.DataFrame()
    if X.empty or X[group].nunique() < 5:
        return None
    G = X.groupby(group)[value].mean().to_numpy(float)
    rng = np.random.default_rng(seed)
    m = rng.choice(G, size=(B, len(G)), replace=True).mean(1)
    return [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]


def by_period(R: pd.DataFrame, period: str = "daily") -> pd.DataFrame:
    if R.empty:
        return pd.DataFrame()
    ts = pd.to_datetime(R.ts_utc.str[:19], errors="coerce")
    rows = []
    for k, g in R.groupby(ts.dt.to_period({"daily": "D", "weekly": "W", "monthly": "M"}[period]).astype(str)):
        rows.append({"period": k, **{a: b for a, b in indicators(g).items() if not isinstance(b, dict)}})
    return pd.DataFrame(rows)


def by_dim(R: pd.DataFrame, dim: str) -> pd.DataFrame:
    if R.empty or dim not in R:
        return pd.DataFrame()
    return pd.DataFrame([{dim: k, **{a: b for a, b in indicators(g).items() if not isinstance(b, dict)}} for k, g in R.groupby(R[dim].fillna("NA"))])
