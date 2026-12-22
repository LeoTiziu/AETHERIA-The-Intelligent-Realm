"""Delineamentos para o modelo quadrático em 2 fatores codificados (x1, x2) ∈ [-1, 1]²: critérios, CCD, troca de Fedorov com múltiplas
inicializações (D e I), e delineamentos de cobertura (LHS, maximin, Sobol, sequencial por GP). Offline, sem LLM.

Normalizações (declaradas): M = XᵀX; p = 6.
  D_eff  = det(M/N)^(1/p);  D_rel = D_eff / máx D_eff entre os desenhos comparados com o mesmo N.
  I      = média sobre a região (grade 41×41) de N·f(x)ᵀM⁻¹f(x);  I_rel = mín I / I.
  G_eff  = p / máx_x N·f(x)ᵀM⁻¹f(x);   A_eff = p / tr(N·M⁻¹).
Região operacional uniforme no quadrado codificado.
"""
from __future__ import annotations

import itertools

import numpy as np

P = 6


def fmat(X: np.ndarray) -> np.ndarray:
    X = np.atleast_2d(X)
    a, b = X[:, 0], X[:, 1]
    return np.column_stack([np.ones(len(X)), a, b, a * a, b * b, a * b])


def grid(n: int) -> np.ndarray:
    v = np.linspace(-1, 1, n)
    return np.array(list(itertools.product(v, v)))


EVAL = grid(41)
FE = fmat(EVAL)
B_REGION = FE.T @ FE / len(FE)


def criteria(X: np.ndarray) -> dict:
    F = fmat(X)
    N = len(F)
    M = F.T @ F
    ev = np.linalg.eigvalsh(M)
    rank = int(np.linalg.matrix_rank(M))
    uniq = np.unique(np.round(X, 9), axis=0)
    out = {"N": N, "pontos_unicos": len(uniq), "posto": rank, "autovalor_min": float(ev[0]), "autovalor_max": float(ev[-1]),
           "cond": float(ev[-1] / ev[0]) if ev[0] > 1e-12 else float("inf"), "centros": int((np.abs(X).sum(1) < 1e-9).sum()),
           "gl_erro_puro": int(N - len(uniq)), "gl_falta_ajuste": int(len(uniq) - P)}
    if rank < P:
        out.update({"singular": True, "D_eff": 0.0, "I": float("inf"), "G_eff": 0.0, "A_eff": 0.0})
        return out
    Mi = np.linalg.inv(M)
    pv = N * np.einsum("ij,jk,ik->i", FE, Mi, FE)
    lev = np.einsum("ij,jk,ik->i", F, Mi, F)
    dmin = np.sqrt(((EVAL[:, None, :] - uniq[None, :, :]) ** 2).sum(-1)).min(1)
    out.update({"singular": False, "det_M": float(np.linalg.det(M)), "det_info_normalizada": float(np.linalg.det(M / N)), "D_eff": float(np.linalg.det(M / N) ** (1 / P)),
                "I": float(pv.mean()), "var_pred_max": float(pv.max()), "G_eff": float(P / pv.max()), "A_eff": float(P / (N * np.trace(Mi))), "leverage_max": float(lev.max()),
                "leverage_medio": float(lev.mean()), "dist_max_ao_ponto": float(dmin.max()), "dist_media_ao_ponto": float(dmin.mean())})
    return out


def ccd(kind: str, n_center: int = 4) -> np.ndarray:
    ax = np.array([[1, 0], [-1, 0], [0, 1], [0, -1]], float)
    c = np.zeros((n_center, 2))
    if kind == "rot":      # α = √2 truncado ao domínio: estrela nos limites físicos e fatorial em ±1/√2
        h = 1 / np.sqrt(2)
        return np.vstack([np.array([[a, b] for a in (-h, h) for b in (-h, h)]), ax, c])
    if kind == "face":     # α = 1 (CCF)
        return np.vstack([np.array([[a, b] for a in (-1, 1) for b in (-1, 1)]), ax, c])
    raise ValueError(kind)


def exchange(N: int, kind: str, cand: np.ndarray, rng, n_start: int, fixed: np.ndarray | None = None, max_pass: int = 60) -> tuple[np.ndarray, dict]:
    """Troca de Fedorov (D ou I) com n_start inicializações aleatórias; `fixed` = linhas obrigatórias (não trocáveis).
    Retorna o melhor desenho e a distribuição dos ótimos locais (para auditar a heurística, sem alegar otimalidade global)."""
    Fc = fmat(cand)
    Ff = fmat(fixed) if fixed is not None and len(fixed) else np.zeros((0, P))
    nfree = N - len(Ff)
    best, scores = None, []
    for _ in range(n_start):
        idx = list(rng.integers(0, len(cand), nfree))
        for _p in range(max_pass):
            moved = False
            for i in range(nfree):
                rows = Fc[[j for k, j in enumerate(idx) if k != i]]
                M0 = Ff.T @ Ff + rows.T @ rows + 1e-9 * np.eye(P)
                M0i = np.linalg.inv(M0)
                q = np.einsum("ij,jk,ik->i", Fc, M0i, Fc)
                if kind == "D":
                    sc = -(np.log(np.linalg.det(M0)) + np.log1p(q))
                else:
                    W = M0i @ B_REGION @ M0i
                    sc = np.trace(M0i @ B_REGION) - np.einsum("ij,jk,ik->i", Fc, W, Fc) / (1 + q)
                cur = idx[i]
                c = int(np.argmin(sc))
                if sc[c] < sc[cur] - 1e-10:
                    idx[i], moved = c, True
            if not moved:
                break
        X = np.vstack([cand[idx], fixed]) if len(Ff) else cand[idx]
        cr = criteria(X)
        val = -cr["D_eff"] if kind == "D" else cr["I"]
        scores.append(val)
        if best is None or val < best[0] - 1e-12:
            best = (val, X)
    s = np.round(np.array(scores), 6)
    info = {"n_start": n_start, "melhor": float(np.min(s)), "pior": float(np.max(s)), "frac_starts_no_melhor": float(np.mean(s == s.min())), "n_otimos_locais_distintos": int(len(np.unique(s)))}
    return best[1], info


def lhs(N: int, rng) -> np.ndarray:
    from scipy.stats import qmc
    return 2 * qmc.LatinHypercube(d=2, seed=int(rng.integers(1 << 31))).random(N) - 1


def maximin(N: int, rng, n_try: int = 2000) -> np.ndarray:
    best, bd = None, -1
    for _ in range(n_try):
        X = lhs(N, rng)
        d = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))
        d = d[np.triu_indices(N, 1)].min()
        if d > bd:
            best, bd = X, d
    return best


def sobol(N: int, rng) -> np.ndarray:
    from scipy.stats import qmc
    m = int(np.ceil(np.log2(N)))
    return 2 * qmc.Sobol(d=2, scramble=True, seed=int(rng.integers(1 << 31))).random_base2(m)[:N] - 1


def gp_sequential(N: int, ls: float = 0.6, noise: float = 0.05) -> np.ndarray:
    """Planejamento sequencial offline: a cada passo, adiciona o ponto da grade com maior variância posterior de um GP (RBF fixo)."""
    cand = grid(21)
    X = [np.zeros(2)]
    k = lambda A, B: np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ls ** 2)  # noqa: E731
    while len(X) < N:
        A = np.array(X)
        Kinv = np.linalg.inv(k(A, A) + noise * np.eye(len(A)))
        var = 1 - np.einsum("ij,jk,ik->i", k(cand, A), Kinv, k(cand, A))
        X.append(cand[int(np.argmax(var))])
    return np.array(X)


def to_physical(X: np.ndarray) -> np.ndarray:
    return np.column_stack([0.25 + 0.10 * X[:, 0], 0.15 + 0.10 * X[:, 1]])
