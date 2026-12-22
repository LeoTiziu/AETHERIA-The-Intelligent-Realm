"""Calibradores de probabilidade para o challenger (raw, Platt, isotônico, beta) e seleção por CV agrupada DENTRO do treino.

- raw: identidade;
- platt: regressão logística em logit(p);
- isotonic: regressão isotônica (monótona, recorte nas bordas);
- beta: logística em [ln p, −ln(1 − p)] (forma de 3 parâmetros da calibração beta).
A seleção usa log-loss médio em dobras agrupadas por família sobre probabilidades out-of-fold; nunca usa o lote de validação final.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-4
METHODS = ("raw", "platt", "isotonic", "beta")


def _clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


class Calibrator:
    def __init__(self, method: str):
        if method not in METHODS:
            raise ValueError(method)
        self.method = method
        self.m = None

    def _X(self, p):
        p = _clip(p)
        if self.method == "platt":
            return np.log(p / (1 - p)).reshape(-1, 1)
        return np.column_stack([np.log(p), -np.log(1 - p)])

    def fit(self, p, y) -> "Calibrator":
        y = np.asarray(y, int)
        if self.method == "raw" or len(np.unique(y)) < 2:
            self.method_effective = "raw" if self.method != "raw" and len(np.unique(y)) < 2 else self.method
            return self
        self.method_effective = self.method
        if self.method == "isotonic":
            from sklearn.isotonic import IsotonicRegression
            self.m = IsotonicRegression(y_min=EPS, y_max=1 - EPS, out_of_bounds="clip").fit(_clip(p), y)
        else:
            from sklearn.linear_model import LogisticRegression
            self.m = LogisticRegression(C=1e6, max_iter=1000).fit(self._X(p), y)
        return self

    def transform(self, p):
        p = _clip(p)
        if self.m is None:
            return p
        if self.method == "isotonic":
            return _clip(self.m.predict(p))
        return _clip(self.m.predict_proba(self._X(p))[:, 1])

    def describe(self) -> dict:
        d = {"method": self.method, "effective": getattr(self, "method_effective", self.method)}
        if self.m is not None and hasattr(self.m, "coef_"):
            d["coef"] = self.m.coef_.ravel().tolist()
            d["intercept"] = float(self.m.intercept_[0])
        return d


def metrics(p, y) -> dict:
    p, y = _clip(p), np.asarray(y, float)
    bins = np.minimum((p * 10).astype(int), 9)
    ece = sum(abs(y[bins == b].mean() - p[bins == b].mean()) * (bins == b).mean() for b in np.unique(bins))
    return {"log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "brier": float(np.mean((p - y) ** 2)),
            "calib_in_the_large": float(abs(np.mean(y - p))), "ece10": float(ece), "n": int(len(y))}


def select_grouped(p_oof, y, groups, k: int = 5, seed: int = 0) -> tuple[str, pd.DataFrame]:
    """Escolhe o calibrador por log-loss médio em k dobras agrupadas (fit nas outras dobras, avalia na dobra)."""
    p_oof, y, groups = np.asarray(p_oof, float), np.asarray(y, int), np.asarray(groups)
    ug = np.array(sorted(set(groups)))
    rng = np.random.default_rng(seed)
    rng.shuffle(ug)
    fold_of = {g: i % k for i, g in enumerate(ug)}
    f = np.array([fold_of[g] for g in groups])
    rows = []
    for m in METHODS:
        for i in range(k):
            tr, te = f != i, f == i
            c = Calibrator(m).fit(p_oof[tr], y[tr])
            rows.append({"method": m, "fold": i, **metrics(c.transform(p_oof[te]), y[te])})
    T = pd.DataFrame(rows)
    S = T.groupby("method")[["log_loss", "brier", "calib_in_the_large", "ece10"]].mean().reset_index().sort_values(["log_loss", "brier"])
    return S.iloc[0].method, S
