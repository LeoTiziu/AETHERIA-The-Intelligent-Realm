"""Superfícies populacionais, restrições, otimização multiobjetivo (grade, ε-restrição, desejabilidade, SLSQP, Differential Evolution, NSGA-II),
Pareto e otimização robusta (nominal, média-variância, quantis, probabilística, conservadora, por cenários). Sobre dados DEV: exploratório.

Superfície de qualidade: p̄(x) = média, sobre os casos DEV, da predição MARGINAL do modelo escolhido em (x, z_caso) (F1). Superfície de tokens: T_in(x, caso) por interpolação
quadrática dos 9 valores EXATOS observados do caso (T_in é determinístico após a compressão) + média de T_out; é exata nos pontos observados e interpolada fora deles.
Comparador de qualidade: média empírica do M0 no DEV (calibração na média; a incerteza entra no bootstrap de famílias que refaz modelo e M0).
Restrições (congeladas): LCB_q[p] ≥ 0,65; LCB_q[p − p_M0] ≥ −0,05; economia ≥ 0,20; q = 0,10 (bootstrap de famílias, uma cauda de 90 %).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution, minimize
from scipy.interpolate import RectBivariateSpline

from morsm_ai import eco_core as ec

P_MIN, DELTA, E_MIN, Q_LCB = 0.65, 0.05, 0.20, 0.10
TOL = 1e-12


def coded_grid(n: int = 21) -> pd.DataFrame:
    v = np.linspace(-1, 1, n)
    g = pd.DataFrame([(a, b) for a in v for b in v], columns=["x1", "x2"])
    g["r"], g["b"] = 0.25 + 0.10 * g.x1, 0.15 + 0.10 * g.x2
    return g


def per_case_tin_surface(rows: pd.DataFrame, grid: pd.DataFrame) -> pd.DataFrame:
    """Para cada caso: quadrática por mínimos quadrados em (x1, x2) sobre os T_in exatos dos pontos observados → T_in na grade. Retorna (casos × grade)."""
    out = {}
    for c, g in rows.groupby("case_id"):
        d = g.groupby(["x1", "x2"]).T_in.mean().reset_index()
        F = lambda x: np.column_stack([np.ones(len(x)), x.x1, x.x2, x.x1 ** 2, x.x2 ** 2, x.x1 * x.x2])  # noqa: E731
        beta = np.linalg.lstsq(F(d), d.T_in.to_numpy(), rcond=None)[0]
        out[c] = F(grid) @ beta
    return pd.DataFrame(out).T


def case_table(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates("case_id")


def surface(model, cases: pd.DataFrame, grid: pd.DataFrame) -> np.ndarray:
    """Predição marginal do modelo ajustado para cada (caso, ponto da grade): matriz (casos × grade)."""
    n, m = len(cases), len(grid)
    big = cases.loc[cases.index.repeat(m)].copy().reset_index(drop=True)
    big["x1"], big["x2"] = np.tile(grid.x1.to_numpy(), n), np.tile(grid.x2.to_numpy(), n)
    return np.asarray(model.predict(big), float).reshape(n, m)


def bootstrap_stats(factory, fit_df: pd.DataFrame, m0_df: pd.DataFrame, cases: pd.DataFrame, tin_grid: pd.DataFrame, t_out: float, grid: pd.DataFrame, B: int, seed: int = 7) -> dict:
    """B reamostragens de FAMÍLIAS: refaz o modelo, a média do M0 e T do M0; devolve p̄(x), Δ(x) = p̄(x) − p̄_M0, economia(x) por réplica."""
    rng = np.random.default_rng(seed)
    fams = np.array(sorted(fit_df.family_id.unique()))
    P, D, E = [], [], []
    Tm0 = m0_df.groupby("family_id")["T"].mean()
    Pm0 = m0_df.groupby("family_id").Y.mean()
    case_fam = cases.family_id.to_numpy()
    tin = tin_grid.to_numpy()
    for _ in range(B):
        s = rng.choice(fams, len(fams), replace=True)
        parts = [fit_df[fit_df.family_id == f].assign(family_id=f"{f}#{i}", case_id=lambda d, i=i: d.case_id + f"#{i}") for i, f in enumerate(s)]
        try:
            mdl = factory().fit(pd.concat(parts, ignore_index=True))
        except Exception:  # noqa: BLE001
            continue
        S = surface(mdl, cases, grid)
        w = np.array([(s == f).sum() for f in case_fam], float)
        w = w / w.sum()
        pbar = (S * w[:, None]).sum(0)
        pm0 = np.mean([Pm0[f] for f in s])
        tm0 = np.mean([Tm0[f] for f in s])
        tbar = ((tin + t_out) * w[:, None]).sum(0)
        P.append(pbar)
        D.append(pbar - pm0)
        E.append(1 - tbar / tm0)
    return {"p": np.array(P), "d": np.array(D), "e": np.array(E)}


def feasibility(point_p, point_d, point_e, boots: dict | None, q: float = Q_LCB) -> pd.DataFrame:
    """Restrições pontuais e conservadoras (LCB por bootstrap). Retorna colunas booleanas."""
    out = pd.DataFrame({"p": point_p, "delta": point_d, "saving": point_e})
    out["ok_pontual"] = (out.p >= P_MIN) & (out.delta >= -DELTA) & (out.saving >= E_MIN)
    if boots is not None and len(boots["p"]):
        out["p_lcb"] = np.quantile(boots["p"], q, axis=0)
        out["delta_lcb"] = np.quantile(boots["d"], q, axis=0)
        out["saving_lcb"] = np.quantile(boots["e"], q, axis=0)
        out["p_sd_boot"] = boots["p"].std(0)
        out["ok_conservador"] = (out.p_lcb >= P_MIN) & (out.delta_lcb >= -DELTA) & (out.saving >= E_MIN)
    return out


def nondominated(p: np.ndarray, t: np.ndarray, *extra) -> np.ndarray:
    pts = np.column_stack([p, t] + [e for e in extra])
    senses = [1, -1] + [1] * len(extra)
    return ec.pareto_mask(pts, senses)


# --------------------------------------------------------------------------------------------------- métodos de otimização (2 fatores)
def _splines(grid, tbar, pbar, lcbd, n):
    X1 = np.sort(grid.x1.unique())
    sh = (n, n)
    mk = lambda v: RectBivariateSpline(X1, X1, np.asarray(v).reshape(sh), kx=3, ky=3)  # noqa: E731
    return mk(tbar), mk(pbar), mk(lcbd)


def methods(grid: pd.DataFrame, F: pd.DataFrame, tbar: np.ndarray, n: int) -> list[dict]:
    """F: feasibility() sobre a grade (coluna `ok_conservador` se existir). Compara 6 métodos; a grade densa é a referência."""
    ok = F.ok_conservador.to_numpy() if "ok_conservador" in F else F.ok_pontual.to_numpy()
    res = []
    idx = np.where(ok)[0]
    if len(idx):
        b = idx[np.argmin(tbar[idx])]
        res.append({"metodo": "grade_densa_referencia", "x1": grid.x1[b], "x2": grid.x2[b], "T": tbar[b], "p": F.p[b], "factivel": True})
    else:
        res.append({"metodo": "grade_densa_referencia", "x1": np.nan, "x2": np.nan, "T": np.nan, "p": np.nan, "factivel": False})
    res.append({**res[0], "metodo": "epsilon_restricao"})   # ε-restrição sobre a grade densa coincide com a referência (mesmo problema discretizado)
    # desejabilidade: d_T (menor T melhor), d_p (maior p melhor, 0 abaixo do piso); média geométrica; só entre factíveis
    if len(idx):
        dT = (tbar.max() - tbar) / (tbar.max() - tbar.min() + 1e-12)
        dp = np.clip((F.p - P_MIN) / (F.p.max() - P_MIN + 1e-12), 0, 1)
        D = np.sqrt(dT * dp)
        D[~ok] = -1
        b = int(np.argmax(D))
        res.append({"metodo": "desejabilidade", "x1": grid.x1[b], "x2": grid.x2[b], "T": tbar[b], "p": F.p[b], "factivel": bool(ok[b])})
    else:
        res.append({"metodo": "desejabilidade", "x1": np.nan, "x2": np.nan, "T": np.nan, "p": np.nan, "factivel": False})
    sT, sP, sD = _splines(grid, tbar, F.p.to_numpy(), (F.delta_lcb if "delta_lcb" in F else F.delta).to_numpy(), n)
    sPl = _splines(grid, tbar, (F.p_lcb if "p_lcb" in F else F.p).to_numpy(), F.p.to_numpy(), n)[1]
    cons = [{"type": "ineq", "fun": lambda x: float(sPl(x[0], x[1])[0, 0]) - P_MIN}, {"type": "ineq", "fun": lambda x: float(sD(x[0], x[1])[0, 0]) + DELTA}]
    sol = None
    for x0 in ([0, 0], [-0.5, 0.5], [0.5, 0.5], [-1, 1], [0, 1]):
        r = minimize(lambda x: float(sT(x[0], x[1])[0, 0]), x0, bounds=[(-1, 1), (-1, 1)], constraints=cons, method="SLSQP")
        if r.success and (sol is None or r.fun < sol.fun):
            sol = r
    if sol is not None:
        res.append({"metodo": "SLSQP", "x1": sol.x[0], "x2": sol.x[1], "T": float(sT(*sol.x)[0, 0]), "p": float(sP(*sol.x)[0, 0]), "factivel": bool(sPl(*sol.x)[0, 0] >= P_MIN - 1e-6 and sD(*sol.x)[0, 0] >= -DELTA - 1e-6)})
    else:
        res.append({"metodo": "SLSQP", "x1": np.nan, "x2": np.nan, "T": np.nan, "p": np.nan, "factivel": False})

    def pen(x):
        v = max(0, P_MIN - float(sPl(x[0], x[1])[0, 0])) + max(0, -DELTA - float(sD(x[0], x[1])[0, 0]))
        return float(sT(x[0], x[1])[0, 0]) + 1e5 * v
    de = differential_evolution(pen, [(-1, 1), (-1, 1)], seed=1, tol=1e-8, maxiter=200, polish=False)
    res.append({"metodo": "differential_evolution", "x1": de.x[0], "x2": de.x[1], "T": float(sT(*de.x)[0, 0]), "p": float(sP(*de.x)[0, 0]),
                "factivel": bool(sPl(*de.x)[0, 0] >= P_MIN - 1e-6 and sD(*de.x)[0, 0] >= -DELTA - 1e-6)})
    # NSGA-II compacto (2 objetivos: min T, max p; restrições por dominância com violação; 80 × 80)
    rng = np.random.default_rng(3)
    N = 80
    X = rng.uniform(-1, 1, (N, 2))

    def evalx(X):
        T = np.array([sT(a, b)[0, 0] for a, b in X])
        p = np.array([sP(a, b)[0, 0] for a, b in X])
        v = np.array([max(0, P_MIN - sPl(a, b)[0, 0]) + max(0, -DELTA - sD(a, b)[0, 0]) for a, b in X])
        return T, p, v

    def ranks(T, p, v):
        n_ = len(T)
        fr = np.zeros(n_, int)
        dom = lambda i, j: (v[i] < v[j]) if (v[i] > 0 or v[j] > 0) else ((T[i] <= T[j] and p[i] >= p[j]) and (T[i] < T[j] or p[i] > p[j]))  # noqa: E731
        cnt = np.array([sum(dom(j, i) for j in range(n_) if j != i) for i in range(n_)])
        return cnt
    for _ in range(80):
        ch = np.clip(X[rng.integers(0, N, N)] + rng.normal(0, 0.08, (N, 2)), -1, 1)
        U = np.vstack([X, ch])
        T, p, v = evalx(U)
        cnt = ranks(T, p, v)
        order = np.lexsort((T, cnt))
        X = U[order[:N]]
    T, p, v = evalx(X)
    feas = v <= 1e-9
    if feas.any():
        i = np.where(feas)[0][np.argmin(T[feas])]
        res.append({"metodo": "NSGA-II", "x1": X[i, 0], "x2": X[i, 1], "T": T[i], "p": p[i], "factivel": True})
    else:
        res.append({"metodo": "NSGA-II", "x1": np.nan, "x2": np.nan, "T": np.nan, "p": np.nan, "factivel": False})
    return res


# --------------------------------------------------------------------------------------------------- robustez
def robust_table(P_cases: np.ndarray, cases: pd.DataFrame, tbar: np.ndarray, p_m0_by_arch: dict, lam: float = 2.0) -> dict:
    """P_cases: (casos × grade) predições marginais F1. Formulações: nominal, média-variância, quantil, probabilística, conservadora (usa F externo), cenários de arquétipos."""
    arch = cases.archetype.to_numpy()
    archs = sorted(set(arch))
    A = np.array([P_cases[arch == a].mean(0) for a in archs])          # (arq × grade): p̄(x, a)
    mean_p = A.mean(0)                                                 # arquétipos igualmente ponderados
    var_z = A.var(0)                                                   # variância entre condições (não é variância Bernoulli)
    worst = A.min(0)
    fam_q = np.quantile(P_cases, 0.10, axis=0)
    cvar = np.array([np.mean(np.sort(P_cases[:, j])[: max(1, int(0.1 * len(P_cases)))]) for j in range(P_cases.shape[1])])
    loss_vs_m0 = np.array([[p_m0_by_arch.get(a, np.nan) for a in archs]]).T - A      # perda prevista vs M0 por arquétipo (positiva = perde)
    prob_ok = (P_cases >= P_MIN).mean(0)
    return {"archs": archs, "A": A, "mean_p": mean_p, "var_z": var_z, "worst": worst, "q10_cases": fam_q, "cvar10": cvar, "loss_vs_m0": loss_vs_m0, "prob_ok": prob_ok,
            "mv_score": tbar + lam * 1e4 * var_z}


def pick(grid: pd.DataFrame, mask: np.ndarray, key: np.ndarray, maximize: bool = False) -> dict | None:
    idx = np.where(mask)[0]
    if not len(idx):
        return None
    b = idx[np.argmax(key[idx])] if maximize else idx[np.argmin(key[idx])]
    return {"i": int(b), "x1": float(grid.x1[b]), "x2": float(grid.x2[b]), "r": float(grid.r[b]), "b": float(grid.b[b])}
