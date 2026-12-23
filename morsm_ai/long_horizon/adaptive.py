"""MORSM-AI Long Horizon Adaptive — SHADOW apenas.

Fluxo: sessão → telemetria → validação → buffer de experiência → retreino agendado → promotion gate → promove só se superior.
Nada aprende durante uma sessão nem durante um benchmark. O ShadowPolicy registra o modo que escolheria (ExtraTrees: P(falha | estado));
nunca altera o prompt. O promotion gate exige não inferioridade em qualidade, retenção e sucesso e melhora (ou Pareto) em tokens,
com IC por bootstrap de sessões; sem amostra suficiente devolve INSUFFICIENT_DATA.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier

from morsm_ai.long_horizon.controller import STATE_FEATURES


class ShadowPolicy:
    def __init__(self, model=None, features=STATE_FEATURES, threshold: float = 0.5, meta: dict | None = None):
        self.model, self.features, self.threshold, self.meta = model, tuple(features), threshold, meta or {}

    @classmethod
    def train(cls, states: pd.DataFrame, fail: np.ndarray, seed: int, threshold: float = 0.5) -> "ShadowPolicy":
        m = ExtraTreesClassifier(n_estimators=300, min_samples_leaf=5, random_state=seed, n_jobs=1).fit(states[list(STATE_FEATURES)].astype(float), fail)
        return cls(m, STATE_FEATURES, threshold, {"n_train": int(len(states)), "fail_rate": float(np.mean(fail)), "seed": seed, "model": "ExtraTreesClassifier(300, leaf=5)"})

    def __call__(self, state: dict) -> dict:
        p = float(self.model.predict_proba(pd.DataFrame([{k: state[k] for k in self.features}]).astype(float))[0, 1])
        return {"p_fail": p, "would_mode": "quality" if p > self.threshold else "balanced", "applied": False}

    def save(self, p: Path) -> str:
        joblib.dump({"model": self.model, "features": self.features, "threshold": self.threshold, "meta": self.meta}, p)
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()

    @classmethod
    def load(cls, p: Path) -> "ShadowPolicy":
        d = joblib.load(p)
        return cls(d["model"], d["features"], d["threshold"], d["meta"])


def session_boot(df: pd.DataFrame, value: str, by: str = "session_id", B: int = 4000, seed: int = 0) -> tuple[float, float, float]:
    """Média e IC95 percentil por bootstrap de sessões (unidade = sessão)."""
    g = df.groupby(by)[value].mean().to_numpy()
    rng = np.random.default_rng(seed)
    bs = rng.choice(g, size=(B, len(g)), replace=True).mean(axis=1)
    return float(g.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def promotion_gate(paired: pd.DataFrame, margin: float = 0.05, min_sessions: int = 8, B: int = 4000, seed: int = 0) -> dict:
    """`paired`: uma linha por sessão com colunas d_quality, d_retention, d_success (desafiante − campeão) e r_tokens (razão desafiante/campeão)."""
    if paired["session_id"].nunique() < min_sessions:
        return {"decision": "INSUFFICIENT_DATA", "n_sessions": int(paired["session_id"].nunique()), "min_sessions": min_sessions}
    res = {}
    for c in ("d_quality", "d_retention", "d_success"):
        m, lo, hi = session_boot(paired, c, B=B, seed=seed)
        res[c] = {"mean": m, "ci95": [lo, hi], "non_inferior": lo > -margin}
    m, lo, hi = session_boot(paired, "r_tokens", B=B, seed=seed)
    res["r_tokens"] = {"mean": m, "ci95": [lo, hi], "better": hi < 1.0}
    ok = all(res[c]["non_inferior"] for c in ("d_quality", "d_retention", "d_success")) and res["r_tokens"]["better"]
    return {"decision": "PROMOTE" if ok else "REJECT", "margin": margin, "criteria": res}


def append_experience(rows: list[dict], path: Path, train_eligible: bool) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({"call_id": r["call_id"], "arm": r["arm"], "stage": r["stage"], "state": r["state"], "task_success": r["task_success"],
                                "train_eligible": train_eligible}, ensure_ascii=False) + "\n")
    return len(rows)
