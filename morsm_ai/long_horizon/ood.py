"""Mahalanobis regularizado para o estado da sessão.

Etapas: (1) descarta colunas quase constantes; (2) padroniza (média/desvio da referência); (3) remove colinearidade
(|r| > corr_max, guloso pela ordem das colunas); (4) covariância Ledoit–Wolf; (5) limiar EMPÍRICO = quantil das distâncias
calculadas FORA da amostra (cada grupo/sessão pontuado por um modelo ajustado sem ele). Distância em unidades de D (não D²).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf


class SessionOOD:
    def __init__(self, corr_max: float = 0.95, min_std: float = 1e-9):
        self.corr_max, self.min_std = corr_max, min_std
        self.cols: list[str] = []
        self.dropped: dict[str, str] = {}
        self.mu = self.sd = self.prec = None
        self.thr: float | None = None
        self.calibration: dict = {}

    def fit(self, X: pd.DataFrame) -> "SessionOOD":
        X = X.astype(float)
        cols = []
        for c in X.columns:
            if X[c].std(ddof=0) <= self.min_std:
                self.dropped[c] = "constante"
            else:
                cols.append(c)
        Z = (X[cols] - X[cols].mean()) / X[cols].std(ddof=0)
        keep = []
        for c in cols:
            if any(abs(np.corrcoef(Z[c], Z[k])[0, 1]) > self.corr_max for k in keep):
                self.dropped[c] = f"colinear (|r|>{self.corr_max})"
            else:
                keep.append(c)
        self.cols = keep
        self.mu, self.sd = X[keep].mean().to_numpy(), X[keep].std(ddof=0).to_numpy()
        lw = LedoitWolf().fit(((X[keep].to_numpy() - self.mu) / self.sd))
        self.prec, self.shrinkage = np.linalg.pinv(lw.covariance_), float(lw.shrinkage_)
        return self

    def dist(self, X: pd.DataFrame) -> np.ndarray:
        Z = (X[self.cols].astype(float).to_numpy() - self.mu) / self.sd
        return np.sqrt(np.einsum("ij,jk,ik->i", Z, self.prec, Z).clip(min=0))

    def calibrate(self, X: pd.DataFrame, groups, q: float) -> float:
        """Limiar = quantil q das distâncias leave-one-group-out (fora da amostra) da referência."""
        groups = np.asarray(groups)
        oos = np.empty(len(X))
        for g in np.unique(groups):
            m = groups == g
            sub = SessionOOD(self.corr_max, self.min_std).fit(X[~m])
            oos[m] = sub.dist(X[m])
        self.fit(X)
        self.thr = float(np.quantile(oos, q))
        self.calibration = {"method": "leave-one-group-out", "quantile": q, "n": int(len(X)), "n_groups": int(len(np.unique(groups))),
                            "threshold": self.thr, "oos_median": float(np.median(oos)), "in_sample_median": float(np.median(self.dist(X)))}
        return self.thr

    def score(self, row: dict) -> dict:
        d = float(self.dist(pd.DataFrame([row]))[0])
        return {"mahalanobis_distance": d, "ood_score": d / self.thr if self.thr else None, "ood_flag": bool(self.thr is not None and d > self.thr)}

    def to_json(self) -> dict:
        return {"cols": self.cols, "dropped": self.dropped, "mu": self.mu.tolist(), "sd": self.sd.tolist(), "prec": self.prec.tolist(),
                "shrinkage": self.shrinkage, "thr": self.thr, "calibration": self.calibration, "corr_max": self.corr_max}

    def save(self, p: Path) -> None:
        Path(p).write_text(json.dumps(self.to_json(), indent=1), encoding="utf-8")

    @classmethod
    def load(cls, p: Path) -> "SessionOOD":
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        o = cls(d["corr_max"])
        o.cols, o.dropped, o.thr, o.calibration, o.shrinkage = d["cols"], d["dropped"], d["thr"], d["calibration"], d["shrinkage"]
        o.mu, o.sd, o.prec = np.array(d["mu"]), np.array(d["sd"]), np.array(d["prec"])
        return o
