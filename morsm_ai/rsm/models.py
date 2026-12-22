"""Zoológico de modelos do 08B.1 (qualidade binária e tokens). Todos com a mesma API: fit(df) / predict(df).
Qualidade: predict → P(Y=1). Tokens: predict → E[T] na escala original (alvo log T com retransformação por smearing de Duan).
Implementações PRÓPRIAS (sem statsmodels/pygam/xgboost/lightgbm/catboost/pymc, ausentes e sem instalação autorizada): GLMM logístico (Gauss–Hermite),
modelo linear misto para log T (ML), GEE com correlação de independência, GAM por B-splines penalizadas. Status em MODEL_STATUS.
"""
from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logsumexp
from sklearn.base import clone
from sklearn.ensemble import (ExtraTreesClassifier, ExtraTreesRegressor, GradientBoostingClassifier, GradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor)
from sklearn.gaussian_process import GaussianProcessClassifier, GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, Matern, RationalQuadratic, WhiteKernel
from sklearn.linear_model import ElasticNet, Lasso, LogisticRegression, Ridge
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

warnings.filterwarnings("ignore")
MODELS_VERSION = "morsm_ai.rsm.models-1.0.0"
EPS = 1e-4

# ----------------------------------------------------------------------------------------------------------------- conjuntos de características
STRUCT = ["n_lines", "n_units", "prop_code", "prop_json", "prop_text", "dup_line_frac", "ttr", "compressibility", "len_question_words"]
KIND = ["kind_source_code", "kind_log", "kind_test_output", "kind_json", "kind_git_diff", "kind_documentation", "kind_conversation_history", "kind_mixed"]
RELEV = ["n_ids", "id_density", "ids_in_context_frac", "bm25_top1", "bm25_top10_mean", "bm25_entropy_top20", "n_candidates", "bm25_gini"]
SHANNON = ["H_tok", "H_tok_norm", "H_char", "H_char_norm", "H_word", "H_word_norm", "redundancy_tok"]
TSALLIS = [f"Tsallis_tok_q{q}" for q in ("05", "075", "10", "125", "15", "20")] + [f"Tsallis_word_q{q}" for q in ("05", "075", "10", "125", "15", "20")]
DIVERG = ["JS_q_ctx", "KL_q_ctx", "KL_ctx_q"]
POST = ["F2_T_delivered", "F2_T_recovery", "F2_frac_retained", "F2_frac_recovered", "F2_n_chunks", "F2_id_coverage", "F2_jaccard_words", "F2_lex_coverage", "F2_struct_coverage"]
LOGCOLS = {"T_context", "n_lines", "n_words", "n_units", "n_candidates", "F2_T_delivered", "F2_T_recovery"}
SIZE = ["T_context"]
FS = {"F0": [], "A0": [], "A1": SIZE, "A2": SIZE + STRUCT + KIND, "A3": SIZE + STRUCT + KIND + RELEV, "A4": SIZE + STRUCT + KIND + RELEV + SHANNON,
      "A5": SIZE + STRUCT + KIND + RELEV + SHANNON + TSALLIS, "A6": SIZE + STRUCT + KIND + RELEV + SHANNON + TSALLIS + DIVERG,
      "A7": SIZE + STRUCT + KIND + RELEV + POST, "A8": SIZE + STRUCT + KIND + RELEV + SHANNON + TSALLIS + DIVERG + POST}
FS["F1"] = FS["A3"]            # características operacionais pré-compressão (sem informacionais)
FS["F2"] = FS["A7"]            # F1 + pós-compressão
FS["TASK"] = FS["A3"]          # B07: só tarefa (sem r, b)


def design(df: pd.DataFrame, fs: str, quad: bool, with_x: bool = True) -> np.ndarray:
    parts = []
    if with_x:
        x1, x2 = df["x1"].to_numpy(float), df["x2"].to_numpy(float)
        parts.append(np.column_stack([x1, x2]))
        if quad:
            parts.append(np.column_stack([x1 * x1, x2 * x2, x1 * x2]))
    cols = [c for c in FS[fs] if c in df.columns]
    if cols:
        Z = df[cols].to_numpy(float).copy()
        for j, c in enumerate(cols):
            if c in LOGCOLS:
                Z[:, j] = np.log1p(np.maximum(Z[:, j], 0))
        parts.append(np.nan_to_num(Z))
    return np.column_stack(parts) if parts else np.zeros((len(df), 0))


# ----------------------------------------------------------------------------------------------------------------- base
class Model:
    kind = "Q"
    name = "?"

    def __init__(self, fs: str = "F0", quad: bool = True, with_x: bool = True, **hp):
        self.fs, self.quad, self.with_x, self.hp = fs, quad, with_x, hp
        self.info: dict[str, Any] = {}

    def X(self, df):
        return design(df, self.fs, self.quad, self.with_x)

    def target(self, df):
        return df["Y"].to_numpy(float) if self.kind == "Q" else np.log(df["T"].to_numpy(float))

    def fit(self, df):
        raise NotImplementedError

    def predict(self, df):
        raise NotImplementedError

    def predict_sd(self, df):
        return None


class Const(Model):
    name = "B00"

    def fit(self, df):
        self.m = float(df["Y"].mean()) if self.kind == "Q" else float(df["T"].mean())
        return self

    def predict(self, df):
        return np.full(len(df), self.m)


class SkQ(Model):
    """Classificador sklearn com padronização dentro do fold."""
    def __init__(self, est, **kw):
        super().__init__(**kw)
        self.est = est

    def fit(self, df):
        self.pipe = make_pipeline(StandardScaler(), clone(self.est))
        y = df["Y"].to_numpy(int)
        if y.min() == y.max():
            self.const = float(y[0])
            return self
        self.const = None
        self.pipe.fit(self.X(df), y)
        return self

    def predict(self, df):
        if self.const is not None:
            return np.full(len(df), self.const)
        return np.clip(self.pipe.predict_proba(self.X(df))[:, 1], EPS, 1 - EPS)


class SkT(Model):
    """Regressor sklearn para log T, com smearing."""
    kind = "T"

    def __init__(self, est, **kw):
        super().__init__(**kw)
        self.est = est

    def fit(self, df):
        self.pipe = make_pipeline(StandardScaler(), clone(self.est))
        y = self.target(df)
        self.pipe.fit(self.X(df), y)
        r = y - self.pipe.predict(self.X(df))
        self.smear = float(np.mean(np.exp(r)))
        self.sd = float(np.std(r))
        return self

    def predict(self, df):
        return np.exp(self.pipe.predict(self.X(df))) * self.smear

    def predict_sd(self, df):
        return np.full(len(df), self.sd)


class LinProb(Model):
    """B01 / M01: RSM clássica por mínimos quadrados sobre Y (modelo de probabilidade linear), truncado em [ε, 1 − ε]."""
    def fit(self, df):
        self.pipe = make_pipeline(StandardScaler(), Ridge(alpha=1e-6)).fit(self.X(df), df["Y"].to_numpy(float))
        return self

    def predict(self, df):
        return np.clip(self.pipe.predict(self.X(df)), EPS, 1 - EPS)


class Structural(Model):
    """B03: T = T_in exato (conhecido após a compressão, pelo tokenizador) + média de T_out do treino."""
    kind = "T"
    name = "B03"

    def fit(self, df):
        self.tout = float(df["T_out"].mean())
        return self

    def predict(self, df):
        return df["T_in_exact"].to_numpy(float) + self.tout


class GEE(Model):
    """M07: logit com correlação de trabalho de independência e erro-padrão robusto por família. Estimativas pontuais = GLM (idênticas ao M02 sem penalidade)."""
    def fit(self, df):
        X = self.X(df)
        self.sc = StandardScaler().fit(X)
        Z = self.sc.transform(X)
        y = df["Y"].to_numpy(int)
        self.const = float(y[0]) if y.min() == y.max() else None
        if self.const is None:
            self.lr = LogisticRegression(C=1e6, max_iter=2000).fit(Z, y)
            p = self.lr.predict_proba(Z)[:, 1]
            Xc = np.column_stack([np.ones(len(Z)), Z])
            H = Xc.T @ (Xc * (p * (1 - p))[:, None]) + 1e-8 * np.eye(Xc.shape[1])
            Hi = np.linalg.inv(H)
            meat = np.zeros_like(H)
            for g in np.unique(df["family_id"]):
                m = (df["family_id"] == g).to_numpy()
                s = Xc[m].T @ (y[m] - p[m])
                meat += np.outer(s, s)
            self.cov = Hi @ meat @ Hi
            self.info = {"se_robusto_max": float(np.sqrt(np.diag(self.cov)).max()), "separacao_suspeita": bool(np.abs(self.lr.coef_).max() > 15)}
        return self

    def predict(self, df):
        if self.const is not None:
            return np.full(len(df), self.const)
        return np.clip(self.lr.predict_proba(self.sc.transform(self.X(df)))[:, 1], EPS, 1 - EPS)


class GAMLike(Model):
    """M08/M09: GAM por B-splines penalizadas (ridge): s(x1) + s(x2) + s(x1)·s(x2) [escores de 2ª ordem] + f(z) linear. Substitui pygam (ausente)."""
    def __init__(self, kind_="Q", C=1.0, alpha=10.0, **kw):
        super().__init__(**kw)
        self.kind = kind_
        self.C, self.alpha = C, alpha

    def _X(self, df):
        x = df[["x1", "x2"]].to_numpy(float)
        S = self.spl.transform(x)
        k = S.shape[1] // 2
        S1, S2 = S[:, :k], S[:, k:]
        inter = np.einsum("ij,ik->ijk", S1[:, 1:], S2[:, 1:]).reshape(len(x), -1)
        Z = design(df, self.fs, False, with_x=False)
        return np.column_stack([S, inter, Z])

    def fit(self, df):
        self.spl = SplineTransformer(n_knots=3, degree=2, include_bias=False).fit(df[["x1", "x2"]].to_numpy(float))
        X = self._X(df)
        self.sc = StandardScaler().fit(X)
        Z = self.sc.transform(X)
        if self.kind == "Q":
            y = df["Y"].to_numpy(int)
            self.const = float(y[0]) if y.min() == y.max() else None
            if self.const is None:
                self.m = LogisticRegression(C=1 / self.alpha, max_iter=3000).fit(Z, y)
        else:
            y = np.log(df["T"].to_numpy(float))
            self.m = Ridge(alpha=self.alpha).fit(Z, y)
            r = y - self.m.predict(Z)
            self.smear = float(np.mean(np.exp(r)))
        return self

    def predict(self, df):
        Z = self.sc.transform(self._X(df))
        if self.kind == "Q":
            return np.full(len(df), self.const) if self.const is not None else np.clip(self.m.predict_proba(Z)[:, 1], EPS, 1 - EPS)
        return np.exp(self.m.predict(Z)) * self.smear


# ----------------------------------------------------------------------------------------------------------------- GLMM (Gauss–Hermite)
_GH_X, _GH_W = np.polynomial.hermite_e.hermegauss(11)
_GH_LW = np.log(_GH_W / _GH_W.sum())


class GLMM(Model):
    """M05: logit(p_gci) = Xβ + σ_u u_g [+ σ_v v_gc]; marginal sobre os efeitos aleatórios por quadratura de Gauss–Hermite (11 nós). Penalidade L2 pequena
    em β (λ = 1e-2 na escala padronizada) para estabilizar quase-separação (declarada). `levels` 2 = família + caso (Q1); 1 = só família (Q2)."""
    def __init__(self, levels: int = 2, lam: float = 1e-2, **kw):
        super().__init__(**kw)
        self.levels, self.lam = levels, lam

    def _groups(self, df):
        fam = pd.factorize(df["family_id"])[0]
        cas = pd.factorize(df["case_id"])[0]
        return fam, cas

    def _nll_torch(self, theta, T):
        import torch
        p = T["p"]
        beta, lsu = theta[:p], theta[p]
        lsv = theta[p + 1] if self.levels == 2 else torch.tensor(-30.0, dtype=torch.float64)
        su, sv = torch.exp(lsu), torch.exp(lsv)
        eta = T["X"] @ beta
        E = torch.zeros(T["C"], T["M"], dtype=torch.float64).index_put((T["cas"], T["idx"]), eta)
        gx = T["gx"]
        vk = gx if self.levels == 2 else torch.zeros(1, dtype=torch.float64)
        vw = T["glw"] if self.levels == 2 else torch.zeros(1, dtype=torch.float64)
        lin = E[:, None, None, :] + su * gx[None, :, None, None] + sv * vk[None, None, :, None]
        ll = (T["Y"][:, None, None, :] * lin - torch.nn.functional.softplus(lin)) * T["mask"][:, None, None, :]
        lc = torch.logsumexp(ll.sum(-1) + vw[None, None, :], dim=2)
        lg = torch.zeros(T["G"], len(_GH_X), dtype=torch.float64).index_add(0, T["case_fam"], lc)
        tot = torch.logsumexp(lg + T["glw"][None, :], dim=1).sum()
        return -tot + self.lam * (beta[1:] ** 2).sum() + 0.5 * ((lsu + 1) ** 2 + (lsv + 1) ** 2) * 1e-3

    def fit(self, df):
        X0 = self.X(df)
        self.sc = StandardScaler().fit(X0)
        X = self.sc.transform(X0)
        y = df["Y"].to_numpy(float)
        fam, cas = self._groups(df)
        G, C = fam.max() + 1, cas.max() + 1
        case_fam = np.zeros(C, int)
        case_fam[cas] = fam
        idx = np.zeros(len(df), int)
        cnt = np.zeros(C, int)
        for i, c in enumerate(cas):
            idx[i] = cnt[c]
            cnt[c] += 1
        Mmax = int(cnt.max())
        self.info = {"nivel_efetivo": "Q1" if self.levels == 2 else "Q2", "convergiu": False}
        if y.min() == y.max():
            self.const = float(y[0])
            return self
        self.const = None
        lr = LogisticRegression(C=1.0, max_iter=2000).fit(X, y.astype(int))
        th0 = np.concatenate([lr.coef_[0], [np.log(1.0)] + ([np.log(0.5)] if self.levels == 2 else [])])
        b0 = lr.intercept_[0]
        self.b0 = b0
        # intercepto livre: coluna de 1 prepended
        Xc = np.column_stack([np.ones(len(X)), X])
        th0 = np.concatenate([[b0], th0])
        import torch
        d64 = torch.float64
        Ymat = np.zeros((C, Mmax))
        mask = np.zeros((C, Mmax))
        Ymat[cas, idx], mask[cas, idx] = y, 1.0
        T = {"p": Xc.shape[1], "X": torch.tensor(Xc, dtype=d64), "cas": torch.tensor(cas), "idx": torch.tensor(idx), "C": C, "M": Mmax, "G": G, "case_fam": torch.tensor(case_fam),
             "Y": torch.tensor(Ymat, dtype=d64), "mask": torch.tensor(mask, dtype=d64), "gx": torch.tensor(_GH_X, dtype=d64), "glw": torch.tensor(_GH_LW, dtype=d64)}

        def fun(th):
            t = torch.tensor(th, dtype=d64, requires_grad=True)
            loss = self._nll_torch(t, T)
            loss.backward()
            return float(loss.item()), t.grad.numpy().copy()
        res = minimize(fun, th0, jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.theta, self.p = res.x, Xc.shape[1]
        self.info.update({"convergiu": bool(res.success), "nll": float(res.fun), "iter": int(res.nit), "sigma_u": float(np.exp(res.x[self.p])),
                          "sigma_v": float(np.exp(res.x[self.p + 1])) if self.levels == 2 else 0.0, "beta_abs_max": float(np.abs(res.x[:self.p]).max())})
        su, sv = self.info["sigma_u"], self.info["sigma_v"]
        self.info["singular"] = bool(su < 1e-2 or su > 8 or (self.levels == 2 and (sv < 1e-2 or sv > 8)))
        self.info["separacao_suspeita"] = bool(self.info["beta_abs_max"] > 12)
        self.info["icc_latente"] = float((su ** 2 + sv ** 2) / (su ** 2 + sv ** 2 + np.pi ** 2 / 3))
        return self

    def predict(self, df):
        """Predição MARGINAL (população): E_{u,v}[expit(η + σ_u u + σ_v v)]; independe do efeito aleatório da família de teste."""
        if self.const is not None:
            return np.full(len(df), self.const)
        Xc = np.column_stack([np.ones(len(df)), self.sc.transform(self.X(df))])
        eta = Xc @ self.theta[:self.p]
        su, sv = np.exp(self.theta[self.p]), (np.exp(self.theta[self.p + 1]) if self.levels == 2 else 0.0)
        W = np.exp(_GH_LW)
        out = np.zeros(len(df))
        for xi, wi in zip(_GH_X, W):
            if self.levels == 2:
                out += wi * (expit(eta[:, None] + su * xi + sv * _GH_X[None, :]) * W[None, :]).sum(1)
            else:
                out += wi * expit(eta + su * xi)
        return np.clip(out, EPS, 1 - EPS)

    def predict_conditional(self, df):
        """Predição com efeitos aleatórios = 0 (condicional típica); NÃO é a predição para família nova."""
        Xc = np.column_stack([np.ones(len(df)), self.sc.transform(self.X(df))])
        return np.clip(expit(Xc @ self.theta[:self.p]), EPS, 1 - EPS) if self.const is None else np.full(len(df), self.const)


class GLMMChain(Model):
    """Hierarquia pré-registrada Q1 → Q2 → Q3: GLMM família + caso; se não convergir ou ficar singular, GLMM só família; se ainda instável, GEE."""
    def fit(self, df):
        self.tried = []
        for lev, tag in ((2, "Q1"), (1, "Q2")):
            try:
                m = GLMM(levels=lev, fs=self.fs, quad=self.quad, with_x=self.with_x).fit(df)
                ok = m.const is None and m.info["convergiu"] and not m.info["singular"] and not m.info["separacao_suspeita"]
                self.tried.append({"nivel": tag, "ok": bool(ok), **m.info})
                if ok:
                    self.m, self.info = m, {"nivel_efetivo": tag, "tentativas": self.tried, **m.info}
                    return self
            except Exception as e:  # noqa: BLE001
                self.tried.append({"nivel": tag, "ok": False, "erro": str(e)[:100]})
        self.m = GEE(fs=self.fs, quad=self.quad, with_x=self.with_x).fit(df)
        self.info = {"nivel_efetivo": "Q3_GEE", "tentativas": self.tried}
        return self

    def predict(self, df):
        return self.m.predict(df)


# ----------------------------------------------------------------------------------------------------------------- LMM para log T
class LMM(Model):
    """M06: log T = Xβ + u_g + e (ML; β por GLS). Predição marginal para família nova com smearing; sd preditivo = sqrt(σ_u² + σ_e²)."""
    kind = "T"

    def fit(self, df):
        X0 = self.X(df)
        self.sc = StandardScaler().fit(X0) if X0.shape[1] else None
        X = np.column_stack([np.ones(len(df)), self.sc.transform(X0) if self.sc else np.zeros((len(df), 0))])
        y = self.target(df)
        fam = pd.factorize(df["family_id"])[0]
        G = fam.max() + 1
        cnt = np.bincount(fam)

        def beta_of(su2, se2):
            A, b = np.zeros((X.shape[1],) * 2), np.zeros(X.shape[1])
            w = su2 / (se2 + cnt * su2)
            sx = np.zeros((G, X.shape[1]))
            sy = np.zeros(G)
            np.add.at(sx, fam, X)
            np.add.at(sy, fam, y)
            A = (X.T @ X - (sx.T * w) @ sx) / se2 + 1e-9 * np.eye(X.shape[1])
            b = (X.T @ y - (sx.T * w) @ sy) / se2
            return np.linalg.solve(A, b)

        def nll(t):
            su2, se2 = np.exp(2 * t[0]), np.exp(2 * t[1])
            beta = beta_of(su2, se2)
            r = y - X @ beta
            sr = np.zeros(G)
            np.add.at(sr, fam, r)
            w = su2 / (se2 + cnt * su2)
            q = (r @ r - (w * sr ** 2).sum()) / se2
            ld = (cnt * np.log(se2) + np.log1p(cnt * su2 / se2)).sum()
            return 0.5 * (q + ld)
        res = minimize(nll, [np.log(0.3), np.log(0.2)], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-6, "maxiter": 400})
        self.su, self.se = float(np.exp(res.x[0])), float(np.exp(res.x[1]))
        self.beta = beta_of(self.su ** 2, self.se ** 2)
        r = y - X @ self.beta
        self.smear = float(np.mean(np.exp(r)))
        self.info = {"convergiu": bool(res.success), "sigma_u": self.su, "sigma_e": self.se, "icc": self.su ** 2 / (self.su ** 2 + self.se ** 2)}
        return self

    def _lin(self, df):
        X0 = self.X(df)
        X = np.column_stack([np.ones(len(df)), self.sc.transform(X0) if self.sc else np.zeros((len(df), 0))])
        return X @ self.beta

    def predict(self, df):
        return np.exp(self._lin(df)) * self.smear

    def predict_sd(self, df):
        return np.full(len(df), np.sqrt(self.su ** 2 + self.se ** 2))


# ----------------------------------------------------------------------------------------------------------------- GP e híbridos
def _subsample(df, n, seed=0):
    if len(df) <= n:
        return df
    return df.sample(n, random_state=seed)


KERNELS = {"rbf": lambda: ConstantKernel(1.0) * RBF(1.0), "matern32": lambda: ConstantKernel(1.0) * Matern(1.0, nu=1.5), "matern52": lambda: ConstantKernel(1.0) * Matern(1.0, nu=2.5),
           "rq": lambda: ConstantKernel(1.0) * RationalQuadratic(1.0, 1.0)}


class GPQ(Model):
    """M22: GP classificação (Laplace, sklearn), kernel escolhido pela verossimilhança marginal no TREINO; subamostra de ≤ n_max linhas (RESOURCE_LIMIT declarado)."""
    def __init__(self, kernel="auto", n_max=700, **kw):
        super().__init__(**kw)
        self.kernel, self.n_max = kernel, n_max

    def fit(self, df):
        d = _subsample(df, self.n_max)
        X = self.X(d)
        self.sc = StandardScaler().fit(X)
        Z = self.sc.transform(X)
        y = d["Y"].to_numpy(int)
        if y.min() == y.max():
            self.const = float(y[0])
            return self
        self.const = None
        best = None
        for k in (list(KERNELS) if self.kernel == "auto" else [self.kernel]):
            g = GaussianProcessClassifier(KERNELS[k](), n_restarts_optimizer=0, random_state=0).fit(Z, y)
            lml = g.log_marginal_likelihood_value_
            if best is None or lml > best[0]:
                best = (lml, k, g)
        self.g, self.info = best[2], {"kernel": best[1], "lml": float(best[0]), "n_treino_gp": len(d)}
        return self

    def predict(self, df):
        if self.const is not None:
            return np.full(len(df), self.const)
        return np.clip(self.g.predict_proba(self.sc.transform(self.X(df)))[:, 1], EPS, 1 - EPS)


class GPT(Model):
    """M23: GP regressão para log T (kernel por LML no treino; subamostra ≤ n_max)."""
    kind = "T"

    def __init__(self, kernel="auto", n_max=700, **kw):
        super().__init__(**kw)
        self.kernel, self.n_max = kernel, n_max

    def fit(self, df):
        d = _subsample(df, self.n_max)
        X = self.X(d)
        self.sc = StandardScaler().fit(X)
        Z = self.sc.transform(X)
        y = np.log(d["T"].to_numpy(float))
        self.mu = float(y.mean())
        best = None
        for k in (list(KERNELS) if self.kernel == "auto" else [self.kernel]):
            g = GaussianProcessRegressor(KERNELS[k]() + WhiteKernel(0.1), n_restarts_optimizer=0, random_state=0, normalize_y=False).fit(Z, y - self.mu)
            if best is None or g.log_marginal_likelihood_value_ > best[0]:
                best = (g.log_marginal_likelihood_value_, k, g)
        self.g, self.info = best[2], {"kernel": best[1], "lml": float(best[0]), "n_treino_gp": len(d)}
        r = (np.log(df["T"].to_numpy(float)) - self.mu) - self.g.predict(self.sc.transform(self.X(df)))
        self.smear = float(np.mean(np.exp(r)))
        return self

    def predict(self, df):
        return np.exp(self.mu + self.g.predict(self.sc.transform(self.X(df)))) * self.smear

    def predict_sd(self, df):
        _, sd = self.g.predict(self.sc.transform(self.X(df)), return_std=True)
        return sd


class Hybrid(Model):
    """M25–M27: base RSM (logit quadrática em F0) + componente residual treinado SOMENTE em resíduos out-of-fold internos (grupos = família).
    Qualidade: resíduo Y − p_base_OOF; predição = clip(p_base + resíduo_pred). Tokens: resíduo de log T da base."""
    def __init__(self, kind_="Q", resid="et", **kw):
        super().__init__(**kw)
        self.kind, self.resid = kind_, resid

    def _base(self):
        return SkQ(LogisticRegression(C=1e6, max_iter=2000), fs="F0", quad=True) if self.kind == "Q" else SkT(Ridge(alpha=1e-6), fs="F0", quad=True)

    def _res(self):
        if self.kind == "Q":
            return {"et": ExtraTreesRegressor(200, min_samples_leaf=15, random_state=0, n_jobs=1), "gb": GradientBoostingRegressor(n_estimators=80, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=0)}[self.resid]
        return {"et": ExtraTreesRegressor(200, min_samples_leaf=5, random_state=0, n_jobs=1), "gb": GradientBoostingRegressor(n_estimators=120, max_depth=3, learning_rate=0.05, random_state=0)}[self.resid]

    def fit(self, df, folds: int = 4):
        fam = df["family_id"].astype(str).to_numpy()
        ufam = np.unique(fam)
        rng = np.random.default_rng(0)
        assign = dict(zip(ufam, rng.permutation(len(ufam)) % folds))
        k = np.array([assign[f] for f in fam])
        oof = np.zeros(len(df))
        for j in range(folds):
            b = self._base().fit(df[k != j])
            oof[k == j] = b.predict(df[k == j])
        self.b = self._base().fit(df)
        tgt = df["Y"].to_numpy(float) - oof if self.kind == "Q" else np.log(df["T"].to_numpy(float)) - np.log(oof)
        Z = design(df, self.fs, False, with_x=True)
        self.sc = StandardScaler().fit(Z)
        self.r = self._res().fit(self.sc.transform(Z), tgt)
        return self

    def predict(self, df):
        b = self.b.predict(df)
        rp = self.r.predict(self.sc.transform(design(df, self.fs, False, with_x=True)))
        return np.clip(b + rp, EPS, 1 - EPS) if self.kind == "Q" else b * np.exp(rp)


class Ensemble(Model):
    """M28: média ponderada; pesos = softmax(−log loss interna OOF) (Q) ou inverso do MAE interno (T), calculados em folds internos por família."""
    def __init__(self, members, kind_="Q", **kw):
        super().__init__(**kw)
        self.members, self.kind = members, kind_

    def fit(self, df, folds: int = 4):
        fam = df["family_id"].astype(str).to_numpy()
        ufam = np.unique(fam)
        assign = dict(zip(ufam, np.random.default_rng(1).permutation(len(ufam)) % folds))
        k = np.array([assign[f] for f in fam])
        y = df["Y"].to_numpy(float) if self.kind == "Q" else df["T"].to_numpy(float)
        P = np.zeros((len(df), len(self.members)))
        for j in range(folds):
            for i, mk in enumerate(self.members):
                P[k == j, i] = mk().fit(df[k != j]).predict(df[k == j])
        if self.kind == "Q":
            ll = np.array([-np.mean(y * np.log(P[:, i]) + (1 - y) * np.log(1 - P[:, i])) for i in range(P.shape[1])])
            w = np.exp(-(ll - ll.min()) * 20)
        else:
            mae = np.abs(P - y[:, None]).mean(0)
            w = 1 / (mae + 1e-9) ** 2
        self.w = w / w.sum()
        self.fitted = [mk().fit(df) for mk in self.members]
        self.info = {"pesos": [float(x) for x in self.w]}
        return self

    def predict(self, df):
        return sum(w * m.predict(df) for w, m in zip(self.w, self.fitted))


class Stack(Model):
    """M29: meta-modelo (logística em logit das previsões; regressão linear em T) treinado em previsões OOF internas dos modelos-base."""
    def __init__(self, members, kind_="Q", **kw):
        super().__init__(**kw)
        self.members, self.kind = members, kind_

    def fit(self, df, folds: int = 4):
        fam = df["family_id"].astype(str).to_numpy()
        ufam = np.unique(fam)
        assign = dict(zip(ufam, np.random.default_rng(2).permutation(len(ufam)) % folds))
        k = np.array([assign[f] for f in fam])
        P = np.zeros((len(df), len(self.members)))
        for j in range(folds):
            for i, mk in enumerate(self.members):
                P[k == j, i] = mk().fit(df[k != j]).predict(df[k == j])
        self.fitted = [mk().fit(df) for mk in self.members]
        Z = np.log(P / (1 - P)) if self.kind == "Q" else P
        if self.kind == "Q":
            y = df["Y"].to_numpy(int)
            self.meta = LogisticRegression(C=1.0, max_iter=2000).fit(Z, y) if y.min() != y.max() else None
            self.const = float(y[0])
        else:
            self.meta = Ridge(alpha=1.0, positive=True).fit(Z, df["T"].to_numpy(float))
        return self

    def predict(self, df):
        P = np.column_stack([m.predict(df) for m in self.fitted])
        if self.kind == "Q":
            if self.meta is None:
                return np.full(len(df), self.const)
            return np.clip(self.meta.predict_proba(np.log(P / (1 - P)))[:, 1], EPS, 1 - EPS)
        return np.maximum(self.meta.predict(P), 1.0)


# ----------------------------------------------------------------------------------------------------------------- registro
def _svc_cal(C=1.0, kernel="rbf"):
    from sklearn.calibration import CalibratedClassifierCV
    return CalibratedClassifierCV(SVC(C=C, kernel=kernel, gamma="scale"), method="sigmoid", cv=3)


def registry() -> dict[str, dict]:
    """nome → {kind, factory(fs, **hp), grid, status, nota}. A fábrica devolve um Model não treinado."""
    Rq = lambda cls, **b: (lambda fs, **hp: cls(fs=fs, **{**b, **hp}))  # noqa: E731
    R: dict[str, dict] = {}

    def add(name, kind, factory, grid=None, status="EXECUTED", nota="", fsets=("F0", "F1")):
        R[name] = {"kind": kind, "factory": factory, "grid": grid or [{}], "status": status, "nota": nota, "fsets": fsets}
    # --- qualidade
    add("B00", "Q", lambda fs, **hp: Const(fs="F0"), fsets=("F0",), nota="média global")
    add("B01", "Q", lambda fs, **hp: LinProb(fs=fs, quad=False), nota="modelo linear simples (probabilidade linear) em x1, x2 [+ z]")
    add("B02", "Q", lambda fs, **hp: SkQ(LogisticRegression(C=1e6, max_iter=3000), fs=fs, quad=False), nota="regressão logística linear")
    add("B07", "Q", lambda fs, **hp: SkQ(LogisticRegression(C=1.0, max_iter=3000), fs="TASK", quad=False, with_x=False), fsets=("TASK",), nota="somente tarefa, sem r e b")
    add("M01", "Q", lambda fs, **hp: LinProb(fs=fs, quad=True), nota="RSM quadrática clássica (mínimos quadrados sobre Y)")
    add("M02", "Q", lambda fs, **hp: SkQ(LogisticRegression(C=1e6, max_iter=3000), fs=fs, quad=True), nota="RSM logística quadrática (sem penalidade)")
    add("M04", "Q", lambda fs, C=1.0, **hp: SkQ(LogisticRegression(C=C, max_iter=3000), fs=fs, quad=True), [{"C": c} for c in (0.03, 0.3, 3.0)], nota="RSM logística regularizada (L2)")
    add("M05", "Q", lambda fs, **hp: GLMMChain(fs=fs, quad=True), nota="GLMM logístico (Gauss–Hermite) com hierarquia Q1→Q2→Q3; predição marginal")
    add("M07", "Q", lambda fs, **hp: GEE(fs=fs, quad=True), nota="GEE independência + EP robusto; pontuais = M02 sem penalidade")
    add("M08", "Q", lambda fs, alpha=10.0, **hp: GAMLike("Q", alpha=alpha, fs=fs), [{"alpha": a} for a in (3.0, 30.0, 300.0)], nota="GAM por B-splines penalizadas (pygam ausente)")
    add("M10", "Q", lambda fs, C=0.3, **hp: SkQ(LogisticRegression(C=C, max_iter=3000), fs=fs, quad=True), [{"C": c} for c in (0.01, 0.1, 1.0)], nota="Ridge (logística L2)")
    add("M11", "Q", lambda fs, C=0.3, **hp: SkQ(LogisticRegression(C=C, penalty="l1", solver="liblinear", max_iter=3000), fs=fs, quad=True), [{"C": c} for c in (0.03, 0.1, 0.3)], nota="Lasso")
    add("M12", "Q", lambda fs, C=0.3, **hp: SkQ(LogisticRegression(C=C, penalty="elasticnet", l1_ratio=0.5, solver="saga", max_iter=5000), fs=fs, quad=True),
        [{"C": c} for c in (0.03, 0.3)], nota="Elastic Net")
    add("M13", "Q", lambda fs, d=4, **hp: SkQ(DecisionTreeClassifier(max_depth=d, min_samples_leaf=20, random_state=0), fs=fs, quad=False), [{"d": d} for d in (2, 3, 5)], nota="árvore de decisão")
    add("M14", "Q", lambda fs, leaf=10, **hp: SkQ(RandomForestClassifier(200, min_samples_leaf=leaf, max_features="sqrt", random_state=0, n_jobs=1), fs=fs, quad=False),
        [{"leaf": l_} for l_ in (5, 20)], nota="Random Forest")
    add("M15", "Q", lambda fs, leaf=10, **hp: SkQ(ExtraTreesClassifier(200, min_samples_leaf=leaf, max_features="sqrt", random_state=0, n_jobs=1), fs=fs, quad=False),
        [{"leaf": l_} for l_ in (5, 20)], nota="Extra Trees")
    add("M16", "Q", lambda fs, lr=0.05, **hp: SkQ(GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=lr, subsample=0.8, random_state=0), fs=fs, quad=False),
        [{"lr": l_} for l_ in (0.03, 0.1)], nota="Gradient Boosting (sklearn)")
    for n_, lib in (("M17", "xgboost"), ("M18", "lightgbm"), ("M19", "catboost")):
        add(n_, "Q", None, status="NOT_AVAILABLE", nota=f"{lib} ausente; instalação não autorizada")
    add("M20", "Q", lambda fs, C=1.0, kernel="rbf", **hp: SkQ(_svc_cal(C, kernel), fs=fs, quad=False), [{"C": c, "kernel": k} for c in (1.0,) for k in ("linear", "rbf")], nota="SVC com calibração sigmoide (cv=3) dentro do treino",
        fsets=("F0", "F1"))
    add("M22", "Q", lambda fs, **hp: GPQ(fs=fs, quad=False), nota="GP classificação; kernel por LML no treino; subamostra ≤ 700 (RESOURCE_LIMIT parcial)")
    add("M24", "Q", lambda fs, a=1e-2, it=200, **hp: SkQ(MLPClassifier(hidden_layer_sizes=(16,), alpha=a, max_iter=it, random_state=0), fs=fs, quad=False), [{"a": a, "it": it} for a in (1e-2, 1e-1) for it in (60, 250)],
        nota="MLP compacto (16); max_iter faz o papel de parada antecipada, escolhido por validação interna agrupada")
    add("M25", "Q", lambda fs, **hp: Hybrid("Q", "et", fs=fs), fsets=("F1",), nota="RSM + resíduos (Extra Trees), resíduos OOF internos")
    add("M26", "Q", None, status="NOT_APPLICABLE", nota="RSM + GP de resíduos: coberto por M22 com F0/F1 + M25; GP residual exigiria GPR sobre ~2.000 resíduos (RESOURCE_LIMIT)")
    add("M27", "Q", lambda fs, **hp: Hybrid("Q", "gb", fs=fs), fsets=("F1",), nota="RSM + resíduos (Gradient Boosting)")
    add("M28", "Q", lambda fs, **hp: Ensemble([lambda: SkQ(LogisticRegression(C=1e6, max_iter=3000), fs=fs, quad=True), lambda: SkQ(LogisticRegression(C=0.1, max_iter=3000), fs=fs, quad=True),
                                              lambda: SkQ(RandomForestClassifier(150, min_samples_leaf=10, random_state=0), fs=fs, quad=False),
                                              lambda: SkQ(GradientBoostingClassifier(n_estimators=80, max_depth=2, random_state=0), fs=fs, quad=False)], "Q", fs=fs),
        fsets=("F0", "F1"), nota="ensemble ponderado (RSM, Ridge, RF, GB)")
    add("M29", "Q", lambda fs, **hp: Stack([lambda: SkQ(LogisticRegression(C=1e6, max_iter=3000), fs=fs, quad=True), lambda: SkQ(LogisticRegression(C=0.1, max_iter=3000), fs=fs, quad=True),
                                           lambda: SkQ(RandomForestClassifier(150, min_samples_leaf=10, random_state=0), fs=fs, quad=False),
                                           lambda: SkQ(GradientBoostingClassifier(n_estimators=80, max_depth=2, random_state=0), fs=fs, quad=False)], "Q", fs=fs),
        fsets=("F1",), nota="stacking com previsões OOF internas")
    for n_ in ("M30", "M31"):
        add(n_, "Q", None, status="NOT_AVAILABLE", nota="pymc/stan ausentes; modelos bayesianos hierárquicos não executados")
    # --- tokens
    add("B00T", "T", lambda fs, **hp: Const(fs="F0"), fsets=("F0",), nota="média global de T")
    Rr = lambda est, quad: (lambda fs, **hp: SkT(est, fs=fs, quad=quad))  # noqa: E731
    add("B01T", "T", Rr(Ridge(alpha=1e-6), False), nota="modelo linear simples em log T")
    add("B03T", "T", lambda fs, **hp: Structural(fs="F0"), fsets=("F2",), nota="contabilidade estrutural: T_in exato (tokenizador) + média de T_out")
    add("M03", "T", Rr(Ridge(alpha=1e-6), True), nota="RSM quadrática para log T (OLS)")
    add("M04T", "T", lambda fs, alpha=1.0, **hp: SkT(Ridge(alpha=alpha), fs=fs, quad=True), [{"alpha": a} for a in (0.1, 3.0, 30.0)], nota="RSM regularizada (ridge)")
    add("M06", "T", lambda fs, **hp: LMM(fs=fs, quad=True), nota="modelo linear misto (ML) para log T, intercepto de família")
    add("M09", "T", lambda fs, alpha=10.0, **hp: GAMLike("T", alpha=alpha, fs=fs), [{"alpha": a} for a in (1.0, 10.0, 100.0)], nota="GAM por B-splines penalizadas para log T")
    add("M10T", "T", lambda fs, alpha=1.0, **hp: SkT(Ridge(alpha=alpha), fs=fs, quad=True), [{"alpha": a} for a in (0.1, 3.0, 30.0)], nota="Ridge")
    add("M11T", "T", lambda fs, alpha=0.01, **hp: SkT(Lasso(alpha=alpha, max_iter=5000), fs=fs, quad=True), [{"alpha": a} for a in (0.001, 0.01, 0.05)], nota="Lasso")
    add("M12T", "T", lambda fs, alpha=0.01, **hp: SkT(ElasticNet(alpha=alpha, l1_ratio=0.5, max_iter=5000), fs=fs, quad=True), [{"alpha": a} for a in (0.001, 0.01)], nota="Elastic Net")
    add("M13T", "T", lambda fs, d=4, **hp: SkT(DecisionTreeRegressor(max_depth=d, min_samples_leaf=10, random_state=0), fs=fs, quad=False), [{"d": d} for d in (3, 6, 10)], nota="árvore")
    add("M14T", "T", lambda fs, leaf=5, **hp: SkT(RandomForestRegressor(200, min_samples_leaf=leaf, max_features=0.5, random_state=0, n_jobs=1), fs=fs, quad=False), [{"leaf": l_} for l_ in (3, 10)], nota="RF")
    add("M15T", "T", lambda fs, leaf=5, **hp: SkT(ExtraTreesRegressor(200, min_samples_leaf=leaf, max_features=0.5, random_state=0, n_jobs=1), fs=fs, quad=False), [{"leaf": l_} for l_ in (3, 10)], nota="Extra Trees")
    add("M16T", "T", lambda fs, lr=0.05, **hp: SkT(GradientBoostingRegressor(n_estimators=150, max_depth=3, learning_rate=lr, subsample=0.8, random_state=0), fs=fs, quad=False),
        [{"lr": l_} for l_ in (0.03, 0.1)], nota="Gradient Boosting")
    for n_, lib in (("M17T", "xgboost"), ("M18T", "lightgbm"), ("M19T", "catboost")):
        add(n_, "T", None, status="NOT_AVAILABLE", nota=f"{lib} ausente")
    add("M21", "T", lambda fs, C=1.0, **hp: SkT(SVR(C=C, kernel="rbf", gamma="scale"), fs=fs, quad=False), [{"C": c} for c in (0.3, 3.0)], nota="SVR RBF")
    add("M23", "T", lambda fs, **hp: GPT(fs=fs, quad=False), nota="GP regressão; kernel por LML; subamostra ≤ 700")
    add("M24T", "T", lambda fs, a=1e-2, it=300, **hp: SkT(MLPRegressor(hidden_layer_sizes=(16,), alpha=a, max_iter=it, random_state=0), fs=fs, quad=False), [{"a": a, "it": it} for a in (1e-2, 1e-1) for it in (100, 400)], nota="MLP compacto")
    add("M25T", "T", lambda fs, **hp: Hybrid("T", "et", fs=fs), fsets=("F1",), nota="RSM + resíduos (Extra Trees) em log T")
    add("M27T", "T", lambda fs, **hp: Hybrid("T", "gb", fs=fs), fsets=("F1",), nota="RSM + resíduos (Gradient Boosting) em log T")
    return R
