"""Runtime da P11 congelada para o MORSM-AI Static, SEM a guarda de socket do script de pesquisa (runs/08B1R.../run_08b1r.py).

O joblib congelado referencia classes do módulo `run_08b1r` (AC). Aqui instalamos em sys.modules um módulo-stub com as MESMAS definições de
AC/amat/EPS e com a mesma regra de decisão (_apply/_choose), para desserializar e decidir sem importar o script de pesquisa.
A equivalência é verificada por teste contra as decisões congeladas do 10-ROBUST (planning/10ROBUST/plan/P11_DECISIONS_10ROB_DEV.csv).
"""
from __future__ import annotations

import hashlib
import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

from morsm_ai.rsm import models as M
from morsm_ai.rsm import policies as POL

EPS = 1e-4
P_MIN, DELTA = 0.65, 0.05
PTS = [f"P{i:02d}" for i in range(1, 10)]
ACTIONS = ["M0", "M1"] + PTS
PT_RB = {f"P{i:02d}": (rr, bb) for i, (rr, bb) in enumerate([(r_, b_) for r_ in (0.15, 0.25, 0.35) for b_ in (0.05, 0.15, 0.25)], start=1)}


def amat(rows: pd.DataFrame, fcols) -> np.ndarray:
    act = rows["action"].to_numpy()
    r = np.where(np.isin(act, ["M0", "M1"]), 1.0, rows["retention"].to_numpy(float) if "retention" in rows else 0.0)
    b = np.where(np.isin(act, ["M0", "M1"]), 0.0, rows["rec_budget"].to_numpy(float) if "rec_budget" in rows else 0.0)
    Z = rows[fcols].to_numpy(float).copy()
    for j, c in enumerate(fcols):
        if c in M.LOGCOLS:
            Z[:, j] = np.log1p(np.maximum(Z[:, j], 0))
    return np.column_stack([r, b, (act == "M0").astype(float), (act == "M1").astype(float), np.nan_to_num(Z)])


class AC:
    """Mesma definição do script de pesquisa (necessária para desserializar o objeto congelado)."""

    def __init__(self, leaf: int, fcols):
        self.leaf, self.fcols = leaf, fcols

    def tree_probs(self, rows):
        if getattr(self, "const", None) is not None:
            return np.full((1, len(rows)), self.const)
        X = amat(rows, self.fcols)
        return np.stack([t.predict_proba(X)[:, 1] for t in self.m.estimators_])

    def predict(self, rows):
        return np.clip(self.tree_probs(rows).mean(0), EPS, 1 - EPS)


class Maha2(POL.Maha):
    pass


def _install_stub():
    if "run_08b1r" in sys.modules and getattr(sys.modules["run_08b1r"], "__morsm_static_stub__", False):
        return
    if "run_08b1r" in sys.modules:   # o script de pesquisa já foi importado neste processo: usa as classes dele
        return
    mod = types.ModuleType("run_08b1r")
    mod.AC, mod.amat, mod.EPS, mod.Maha2, mod.__morsm_static_stub__ = AC, amat, EPS, Maha2, True
    sys.modules["run_08b1r"] = mod


def load_p11(path: Path, expected_sha: str) -> dict:
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if sha != expected_sha:
        raise RuntimeError(f"P11 congelada alterada: {sha}")
    _install_stub()
    import joblib
    obj = joblib.load(path)
    params = json.loads((path.parent / "P11_FROZEN_PARAMS.json").read_text(encoding="utf-8"))
    return {"obj": obj, "params": params, "sha256": sha}


def hyp(cases: pd.DataFrame, tbl: pd.DataFrame, fcols) -> pd.DataFrame:
    H = cases[["case_id"] + fcols].merge(pd.DataFrame({"action": ACTIONS}), how="cross")
    H["retention"] = H.action.map(lambda a: PT_RB.get(a, (1.0, 0.0))[0])
    H["rec_budget"] = H.action.map(lambda a: PT_RB.get(a, (1.0, 0.0))[1])
    return H.merge(tbl[["case_id", "action", "T_in"]], on=["case_id", "action"], how="left")


def decide(p11: dict, F1: pd.DataFrame, A: pd.DataFrame) -> pd.DataFrame:
    """F1: uma linha por caso (case_id + colunas F1); A: (case_id, action, T_in exato). Retorna decisão por caso com p, U, OOD."""
    o = p11["obj"]
    ac, lam, t_out = o["ac"], o["lambda"], o["t_out"]
    fcols = ac.fcols
    H = hyp(F1, A, fcols)
    P = ac.tree_probs(H)
    H["p"], H["U"] = P.mean(0), P.std(0)
    m0pos = H.reset_index(drop=True).groupby("case_id").apply(lambda g: g.index[g.action == "M0"][0], include_groups=False)
    Dl = P - P[:, H.case_id.map(m0pos).to_numpy()]
    H["d"], H["dU"] = Dl.mean(0), Dl.std(0)
    H["T_pred"] = H.T_in + t_out
    H["ok"] = (H.p - lam * H.U >= P_MIN) & (H.d - lam * H.dU >= -DELTA)
    out = []
    dmap = dict(zip(F1.case_id, o["maha"].dist(F1)))
    for cid, g in H.groupby("case_id", sort=False):
        f = g[g.ok]
        act = f.sort_values("T_pred").iloc[0].action if len(f) else "M0"
        ood = bool(dmap[cid] > o["thr"])
        final = "M1" if ood else act
        row = g[g.action == final].iloc[0]
        out.append({"case_id": cid, "acao_P10": act, "acao_P11": final, "ood_flag": ood, "mahalanobis": float(dmap[cid]), "p_pred": float(row.p), "U": float(row.U),
                    "d_pred_vs_M0": float(row.d), "T_pred": float(row.T_pred), "n_viaveis": int(g.ok.sum()), "fallback_M0": act == "M0" and not ood})
    return pd.DataFrame(out)
