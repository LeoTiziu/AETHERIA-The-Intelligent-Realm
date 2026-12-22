"""Replay store: uma linha por requisição com vetor de features, arquétipo, tamanho, OOD, candidatos, ação, tokens, rótulo, versões e origem.
Construído a partir do SQLite da telemetria (que é reconstruível do JSONL). Conteúdo bruto nunca entra."""
from __future__ import annotations

import json

import pandas as pd


def build(store) -> pd.DataFrame:
    R = store.query("SELECT * FROM requests")
    if R.empty:
        return R
    F = store.query("SELECT request_id, feature_schema_version, features_json FROM features")
    Cd = store.query("SELECT * FROM candidates")
    cand = Cd.groupby("request_id").apply(lambda g: json.dumps(g.to_dict("records")), include_groups=False).rename("candidates_json")
    X = R.merge(F, on="request_id", how="left").merge(cand, left_on="request_id", right_index=True, how="left")
    keep = ["request_id", "ts_utc", "origin", "run_id", "case_id", "family_id", "archetype", "kind", "size_bucket", "ood_flag", "ood_zone", "mahalanobis",
            "selected_action", "fallback_type", "p_selected", "logical_input_tokens", "M0_counterfactual_input_tokens", "provider_input_tokens", "provider_output_tokens",
            "logical_output_tokens", "quality_value", "quality_source", "label_reliable", "confirmatory", "train_eligible", "policy", "static_version", "model",
            "feature_schema_version", "features_json", "candidates_json"]
    return X[[c for c in keep if c in X.columns]]


def export(store) -> dict:
    X = build(store)
    p = store.root / "parquet" / "replay_store.parquet"
    try:
        X.to_parquet(p, index=False)
    except Exception:  # noqa: BLE001
        p = p.with_suffix(".csv")
        X.to_csv(p, index=False)
    return {"path": str(p), "n": int(len(X)), "by_origin": X.origin.value_counts().to_dict() if len(X) else {},
            "labeled": int(X.quality_value.notna().sum()) if len(X) else 0, "train_eligible_labeled": int((X.quality_value.notna() & (X.train_eligible == 1)).sum()) if len(X) else 0}
