"""Simulação RETROSPECTIVA de planejamento sequencial sobre o banco DEV (sem novas chamadas; sem respostas simuladas por surrogate).
Problema: achar o ponto de menor T entre os 9 pontos observados que seja factível (p ≥ 0,65 e p − p_M0 ≥ −0,05), usando poucas AVALIAÇÕES.
Uma avaliação = observar um ponto numa família sorteada (com reposição) do banco: devolve a média de Y dos casos da família nesse ponto e o T médio; o M0 da mesma família é
revelado junto (referência pareada gratuita; declarado). O algoritmo só vê o que pediu. Verdade: médias empíricas completas do DEV.
Estratégias: aleatória, ciclo do CCF, alocação ótima D, alocação ótima I, LHS, Sobol, e BO com GP (cEI, UCB-c, LCB-c, EHVI). Métricas por orçamento: sucesso (ponto escolhido é
factível na verdade e é o melhor), arrependimento relativo em T, violação, hipervolume (p × economia) do conjunto estimado e estabilidade entre sementes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm, qmc

from morsm_ai.rsm import designs as D

P_MIN, DELTA = 0.65, 0.05


def build_bank(tbl: pd.DataFrame, cases: pd.DataFrame, pts: pd.DataFrame) -> dict:
    """tbl: (caso × ação) com Y, T. Retorna matrizes por família: Yf[g, point], Tf[g, point], Y0[g], T0[g]."""
    t = tbl.merge(cases[["case_id", "family_id"]], on="case_id", suffixes=("", "_c"))
    fam = sorted(t.family_id.unique())
    P = list(pts.id)
    Y = t[t.action.isin(P)].groupby(["family_id", "action"]).Y.mean().unstack().reindex(index=fam, columns=P)
    T = t[t.action.isin(P)].groupby(["family_id", "action"])["T"].mean().unstack().reindex(index=fam, columns=P)
    Y0 = t[t.action == "M0"].groupby("family_id").Y.mean().reindex(fam)
    T0 = t[t.action == "M0"].groupby("family_id")["T"].mean().reindex(fam)
    return {"Y": Y.to_numpy(), "T": T.to_numpy(), "Y0": Y0.to_numpy(), "T0": T0.to_numpy(), "X": pts[["x1", "x2"]].to_numpy(float), "ids": P}


def truth(bank: dict) -> dict:
    p, t = bank["Y"].mean(0), bank["T"].mean(0)
    d = p - bank["Y0"].mean()
    feas = (p >= P_MIN) & (d >= -DELTA)
    best = int(np.argmin(np.where(feas, t, np.inf))) if feas.any() else -1
    return {"p": p, "t": t, "feas": feas, "best": best, "t0": bank["T0"].mean(), "p0": bank["Y0"].mean()}


class Obs:
    def __init__(self, n_pts):
        self.y = [[] for _ in range(n_pts)]
        self.t = [[] for _ in range(n_pts)]
        self.d = [[] for _ in range(n_pts)]

    def add(self, j, y, t, d):
        self.y[j].append(y)
        self.t[j].append(t)
        self.d[j].append(d)

    def stats(self):
        n = np.array([len(v) for v in self.y])
        mu = np.array([np.mean(v) if v else 0.7 for v in self.y])
        sd = np.array([np.std(v, ddof=1) if len(v) > 1 else 0.35 for v in self.y])
        dm = np.array([np.mean(v) if v else 0.0 for v in self.d])
        dsd = np.array([np.std(v, ddof=1) if len(v) > 1 else 0.3 for v in self.d])
        tm = np.array([np.mean(v) if v else np.nan for v in self.t])
        return n, mu, sd, dm, dsd, tm


def gp_post(X, obs: Obs, which: str, ls=0.8, amp=0.15):
    """GP RBF sobre (x1, x2) para a média de `which` (y ou d); ruído por ponto = variância amostral / n (piso 0,02)."""
    n, mu, sd, dm, dsd, _ = obs.stats()
    m, s = (mu, sd) if which == "y" else (dm, dsd)
    have = n > 0
    if not have.any():
        return np.full(len(X), 0.7 if which == "y" else 0.0), np.full(len(X), amp)
    Xo, yo, noise = X[have], m[have], np.maximum(s[have] ** 2 / n[have], 0.02)
    k = lambda A, B: amp ** 2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ls ** 2)  # noqa: E731
    mean0 = yo.mean()
    K = k(Xo, Xo) + np.diag(noise)
    Ks = k(X, Xo)
    Ki = np.linalg.inv(K)
    mu_p = mean0 + Ks @ Ki @ (yo - mean0)
    var = amp ** 2 - np.einsum("ij,jk,ik->i", Ks, Ki, Ks)
    return mu_p, np.sqrt(np.maximum(var, 1e-6))


def hv2d(pts: np.ndarray, ref=(0.0, 0.0)) -> float:
    """Hipervolume 2D (maximizar ambos): pts = [(p, economia)]."""
    P = pts[(pts[:, 0] > ref[0]) & (pts[:, 1] > ref[1])]
    if not len(P):
        return 0.0
    P = P[np.argsort(-P[:, 0])]
    hv, best_e = 0.0, ref[1]
    for p, e in P:
        if e > best_e:
            hv += (p - ref[0]) * (e - best_e)
            best_e = e
    return float(hv)


def choose_final(X, obs: Obs, tr_t0, lcb_z=1.2816):
    n, mu, sd, dm, dsd, tm = obs.stats()
    mp, sp = gp_post(X, obs, "y")
    md, sdd = gp_post(X, obs, "d")
    ok = (mp - lcb_z * sp >= P_MIN) & (md - lcb_z * sdd >= -DELTA) & (n > 0)
    if not ok.any():
        return -1, ok
    cand = np.where(ok)[0]
    return int(cand[np.argmin(np.where(np.isnan(tm[cand]), np.inf, tm[cand]))]), ok


def run_strategy(name: str, bank: dict, tr: dict, budget: int, rng) -> list[int]:
    """Devolve a sequência de índices de pontos avaliados (tamanho = budget)."""
    X = bank["X"]
    n_pts = len(X)
    G = len(bank["Y0"])
    obs = Obs(n_pts)
    seq: list[int] = []
    famseq: list[int] = []
    sob = D.sobol(64, rng)
    lh = D.lhs(64, rng)
    wD = np.array([1, 1, 1, 1, 4, 1, 1, 1, 1], float) if n_pts == 9 else np.ones(n_pts)          # CCF: centro com 4 réplicas
    ccf_cycle = [i for i in range(n_pts) for _ in range(int(wD[i]))]
    for step in range(budget):
        if name == "aleatoria":
            j = int(rng.integers(n_pts))
        elif name == "CCF_ciclo":
            j = ccf_cycle[step % len(ccf_cycle)]
        elif name == "D_otimo":
            w = np.array([0.15, 0.04, 0.15, 0.04, 0.24, 0.04, 0.15, 0.04, 0.15]) if n_pts == 9 else np.ones(n_pts) / n_pts   # aproximação de pesos D-ótimos (cantos e centro)
            j = int(rng.choice(n_pts, p=w / w.sum()))
        elif name == "I_otimo":
            j = int(rng.choice(n_pts, p=wD / wD.sum()))
        elif name in ("LHS", "Sobol"):
            tgt = (lh if name == "LHS" else sob)[step % 64]
            j = int(np.argmin(((X - tgt) ** 2).sum(1)))
        else:   # BO com GP
            if step < 3:
                j = int(rng.integers(n_pts))
            else:
                n, mu, sd, dm, dsd, tm = obs.stats()
                mp, sp = gp_post(X, obs, "y")
                md, sdd = gp_post(X, obs, "d")
                tt = np.where(np.isnan(tm), np.nanmean(tm), tm)
                best_f = np.nanmin(np.where((mp >= P_MIN) & (md >= -DELTA), tt, np.inf)) if ((mp >= P_MIN) & (md >= -DELTA)).any() else tr["t0"]
                pf = norm.cdf((mp - P_MIN) / sp) * norm.cdf((md + DELTA) / sdd)
                if name == "cEI":
                    a = pf * np.maximum(best_f - tt, 0)
                elif name == "UCBc":
                    ok = (mp + 1.2816 * sp >= P_MIN) & (md + 1.2816 * sdd >= -DELTA)
                    a = np.where(ok, -tt, -np.inf) + 1e-6 * sp
                elif name == "LCBc":
                    ok = (mp - 1.2816 * sp >= P_MIN) & (md - 1.2816 * sdd >= -DELTA)
                    a = np.where(ok, -tt, -1e9 + (mp - 1.2816 * sp)) + 1e-6 * sp
                else:   # EHVI por Monte Carlo (p̂ amostrado do GP, economia exata dos T observados)
                    S = rng.normal(mp, sp, (60, n_pts))
                    sav = 1 - tt / tr["t0"]
                    base = np.array([[mp[i], sav[i]] for i in range(n_pts) if (mp[i] >= P_MIN and sav[i] > 0)]).reshape(-1, 2)
                    hv0 = hv2d(base)
                    a = np.array([np.mean([hv2d(np.vstack([base, [max(s[i], 0), max(sav[i], 0)]])) - hv0 for s in S]) for i in range(n_pts)])
                if not np.isfinite(a).any() or np.all(a == a.flat[0]):
                    a = sp
                j = int(np.argmax(a))
        seq.append(j)
        g = int(rng.integers(G))
        famseq.append(g)
        obs.add(j, bank["Y"][g, j], bank["T"][g, j], bank["Y"][g, j] - bank["Y0"][g])
    return seq, famseq


STRATS = ["aleatoria", "CCF_ciclo", "D_otimo", "I_otimo", "LHS", "Sobol", "cEI", "UCBc", "LCBc", "EHVI"]


def simulate(bank: dict, budgets=(9, 18, 27, 45, 90), n_seeds: int = 100, seed: int = 123) -> pd.DataFrame:
    tr = truth(bank)
    X = bank["X"]
    rows = []
    for s in STRATS:
        for sd in range(n_seeds):
            full = max(budgets)
            seq, fams = run_strategy(s, bank, tr, full, np.random.default_rng(seed + sd))
            obs = Obs(len(X))   # reconstrução incremental com as MESMAS famílias que guiaram as escolhas
            for step, j in enumerate(seq):
                g = fams[step]
                obs.add(j, bank["Y"][g, j], bank["T"][g, j], bank["Y"][g, j] - bank["Y0"][g])
                if step + 1 in budgets:
                    c0, _ = choose_final(X, obs, tr["t0"], lcb_z=0.0)
                    pont_ok = (c0 >= 0) and bool(tr["feas"][c0])
                    c, ok = choose_final(X, obs, tr["t0"])
                    if c < 0:
                        sel_ok, regret, found = False, np.nan, False
                    else:
                        sel_ok = bool(tr["feas"][c])
                        regret = float((tr["t"][c] - tr["t"][tr["best"]]) / tr["t0"]) if tr["best"] >= 0 else np.nan
                        found = c == tr["best"]
                    est = np.array([[tr["p"][i], 1 - tr["t"][i] / tr["t0"]] for i in np.where(ok)[0]]).reshape(-1, 2)
                    rows.append({"estrategia": s, "orcamento": step + 1, "semente": sd, "escolheu": c >= 0, "factivel_na_verdade": sel_ok, "achou_o_melhor": bool(found), "pontual_factivel": pont_ok, "pontual_achou_melhor": bool(c0 == tr["best"] and c0 >= 0),
                                 "arrependimento_rel_T": regret, "violacao": (c >= 0) and (not sel_ok), "hipervolume_est": hv2d(est) if len(est) else 0.0})
    R = pd.DataFrame(rows)
    return R


def summarize(R: pd.DataFrame) -> pd.DataFrame:
    return R.groupby(["estrategia", "orcamento"]).agg(frac_achou_melhor=("achou_o_melhor", "mean"), frac_factivel=("factivel_na_verdade", "mean"), frac_violacao=("violacao", "mean"), frac_factivel_pontual=("pontual_factivel", "mean"), frac_achou_melhor_pontual=("pontual_achou_melhor", "mean"),
                                                        regret_medio=("arrependimento_rel_T", "mean"), hipervolume_medio=("hipervolume_est", "mean"), hipervolume_dp=("hipervolume_est", "std")).reset_index()
