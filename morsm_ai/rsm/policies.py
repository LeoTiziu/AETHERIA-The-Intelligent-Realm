"""Avaliação HONESTA de políticas (P0–P9) por validação externa agrupada (família) com menu restrito aos pontos OBSERVADOS (P01–P09, M0, M1).
Em cada fold externo: treino só com famílias de treino → regra de seleção aplicada às características públicas dos casos de teste → consulta só da resposta
experimental da AÇÃO escolhida (réplica 0 nos pontos centrais). Previsões nunca são reportadas como respostas reais do LLM.
Regras (congeladas): factível se LCB_q[p] ≥ 0,65, LCB_q[p − p_M0] ≥ −0,05 e economia prevista ≥ 0,20, com q = 0,10 (κ = 1,2816 sobre o DP de bootstrap de famílias);
economia prevista usa T_in EXATO (tokenizador, após a compressão) + média de T_out do treino. Custo de decisão = tempo de CPU (compressões candidatas + características);
chamadas auxiliares ao LLM = 0.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from morsm_ai.rsm import models as M
from morsm_ai.rsm.bench import EPS

KAPPA = 1.2816
P_MIN, DELTA, E_MIN = 0.65, 0.05, 0.20
PTS = [f"P{i:02d}" for i in range(1, 10)]
CTX_CANDIDATES = [("M10", "F1"), ("M14", "F1"), ("M16", "F1"), ("M05", "F1")]


class Maha:
    """Distância de Mahalanobis com covariância encolhida (Ledoit–Wolf) estimada só no treino; limiar = quantil 0,95 do treino."""
    def __init__(self, cols):
        self.cols = cols

    def fit(self, cases: pd.DataFrame, q: float = 0.95):
        X = self._x(cases, fit=True)
        self.lw = LedoitWolf().fit(X)
        self.mu = self.lw.location_
        d = self.dist(cases)
        self.thr = float(np.quantile(d, q))
        return self

    def _x(self, cases, fit=False):
        Z = cases[self.cols].to_numpy(float).copy()
        for j, c in enumerate(self.cols):
            if c in M.LOGCOLS:
                Z[:, j] = np.log1p(np.maximum(Z[:, j], 0))
        Z = np.nan_to_num(Z)
        if fit:
            self.m, self.s = Z.mean(0), Z.std(0) + 1e-9
        return (Z - self.m) / self.s

    def dist(self, cases):
        X = self._x(cases)
        d = X - self.mu
        return np.sqrt(np.einsum("ij,jk,ik->i", d, self.lw.precision_, d))


def maha_cols(cases: pd.DataFrame) -> list[str]:
    cols = [c for c in (M.SIZE + M.STRUCT + M.RELEV) if c in cases.columns and cases[c].nunique() > 1]
    return cols


def _boot_fit(factory, train, B, rng, extra=None):
    fams = np.array(sorted(train.family_id.unique()))
    out = []
    for i in range(B):
        s = rng.choice(fams, len(fams), replace=True)
        parts = [train[train.family_id == f].assign(family_id=f"{f}#{j}", case_id=lambda d, j=j: d.case_id + f"#{j}") for j, f in enumerate(s)]
        out.append(factory().fit(pd.concat(parts, ignore_index=True)))
    return out


def _action_frame(cases: pd.DataFrame, tbl: pd.DataFrame) -> pd.DataFrame:
    """(casos × 9 pontos) em formato longo com x1, x2 e T_in exato."""
    A = tbl[tbl.action.isin(PTS)].merge(cases[["case_id"]], on="case_id")
    return A


def decide_static(model_factory, train_rows, train_cases, tbl_train, rng, B, p0_train, t_out):
    boots = _boot_fit(model_factory, train_rows, B, rng)
    full = model_factory().fit(train_rows)
    rows = []
    T0 = (tbl_train[tbl_train.action == "M0"].T_in.mean() + t_out)
    for a in PTS:
        g = tbl_train[tbl_train.action == a][["case_id", "x1", "x2", "T_in"]].merge(train_cases, on="case_id")
        pm = full.predict(g)
        pb = np.array([b.predict(g).mean() for b in boots])
        sd = pb.std()
        rows.append({"action": a, "p": pm.mean(), "p_lcb": pm.mean() - KAPPA * sd, "delta_lcb": pm.mean() - p0_train - KAPPA * sd, "saving": 1 - (g.T_in.mean() + t_out) / T0, "T": g.T_in.mean() + t_out})
    D = pd.DataFrame(rows)
    D["ok"] = (D.p_lcb >= P_MIN) & (D.delta_lcb >= -DELTA) & (D.saving >= E_MIN)
    if D.ok.any():
        return D[D.ok].sort_values("T").iloc[0].action, D
    return "M0", D


def evaluate(df_design: pd.DataFrame, tbl: pd.DataFrame, cases: pd.DataFrame, cv: dict, B_fast: int = 20, B_slow: int = 8, seed: int = 11, feat_cost_s: float = 0.0, fixed_pt: str = "P05") -> tuple[pd.DataFrame, pd.DataFrame]:
    """df_design: linhas de delineamento (fit) com F1; tbl: (caso × ação) com Y, T, T_in, x1, x2, build_s; cases: tabela de casos (F1 + família + arquétipo).
    Retorna (decisões por caso e política, resumo)."""
    reg = M.registry()
    outer = cv["outer"]
    rng = np.random.default_rng(seed)
    out = []
    pol_static = {"P3_static_RSM": (lambda: M.SkQ(LogisticRegression(C=1e6, max_iter=3000), fs="F0", quad=True), B_fast),
                  "P4_static_ML": (lambda: M.SkQ(RandomForestClassifier(200, min_samples_leaf=20, max_features=1.0, random_state=0, n_jobs=1), fs="F0", quad=False), B_fast),
                  "P5_static_GP": (lambda: M.GPQ(fs="F0", quad=False, n_max=500), B_slow),
                  "P6_static_hibrido": (lambda: reg["M28"]["factory"]("F0"), B_slow)}
    for k in range(8):
        tr_fam = [f for f, v in outer.items() if v != k]
        te_fam = [f for f, v in outer.items() if v == k]
        rows_tr = df_design[df_design.family_id.isin(tr_fam)]
        c_tr, c_te = cases[cases.family_id.isin(tr_fam)], cases[cases.family_id.isin(te_fam)]
        t_tr = tbl[tbl.case_id.isin(c_tr.case_id)]
        t_te = tbl[tbl.case_id.isin(c_te.case_id)]
        t_out = float(rows_tr["T_out"].mean())
        m0_tr = t_tr[t_tr.action == "M0"]
        p0_train = float(m0_tr.Y.mean())
        fixed = {"P0_M0": "M0", "P1_M1": "M1", "P2_R25B15": fixed_pt}
        chosen = {}
        for pol, act in fixed.items():
            chosen[pol] = {c: act for c in c_te.case_id}
        for pol, (fac, B) in pol_static.items():
            act, D = decide_static(fac, rows_tr, c_tr, t_tr, rng, B, p0_train, t_out)
            chosen[pol] = {c: act for c in c_te.case_id}
        # --- contextuais: modelo escolhido por validação interna agrupada (perda logarítmica), sem ajuste de hiperparâmetros
        inner = cv["inner"][str(k)]
        fam_in = rows_tr.family_id.map(inner)
        best, bl = None, 9.0
        for name, fs in CTX_CANDIDATES:
            ls = []
            for j in sorted(fam_in.unique()):
                try:
                    m = reg[name]["factory"](fs).fit(rows_tr[fam_in != j])
                    p = np.clip(m.predict(rows_tr[fam_in == j]), EPS, 1 - EPS)
                    y = rows_tr[fam_in == j].Y.to_numpy()
                    ls.append(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))))
                except Exception:  # noqa: BLE001
                    ls.append(9.0)
            if np.mean(ls) < bl:
                best, bl = (name, fs), float(np.mean(ls))
        fac = lambda: reg[best[0]]["factory"](best[1])  # noqa: E731
        boots = _boot_fit(fac, rows_tr, B_fast if best[0] != "M05" else B_slow, rng)
        full = fac().fit(rows_tr)
        # p0(z): logística ridge só-tarefa treinada nos M0 do treino (+ bootstrap pareado com os mesmos reamostrados é desnecessário: usa-se o DP do M0 empírico)
        m0rows = m0_tr.merge(c_tr, on="case_id", suffixes=("", "_c"))
        p0m = M.SkQ(LogisticRegression(C=0.3, max_iter=3000), fs="TASK", quad=False, with_x=False).fit(m0rows.assign(Y=m0rows.Y)) if m0rows.Y.nunique() > 1 else None
        sd0 = float(np.sqrt(p0_train * (1 - p0_train) / max(m0rows.family_id.nunique() * 3, 1)))
        cols = maha_cols(cases)
        mh = Maha(cols).fit(c_tr)
        d_te = dict(zip(c_te.case_id, mh.dist(c_te)))
        # limiar de incerteza (treino): percentil 75 do DP de bootstrap sobre (casos de treino × pontos)
        G_tr = t_tr[t_tr.action.isin(PTS)].merge(c_tr, on="case_id")
        samp = G_tr.sample(min(len(G_tr), 600), random_state=0)
        sd_tr = np.std([b.predict(samp) for b in boots], axis=0)
        sd_thr = float(np.quantile(sd_tr, 0.75))
        G = t_te[t_te.action.isin(PTS)].merge(c_te, on="case_id")
        Pm = full.predict(G)
        Pb = np.array([b.predict(G) for b in boots])
        G["p"], G["sd"] = Pm, Pb.std(0)
        G["p0"] = p0m.predict(G) if p0m is not None else p0_train
        M0t = t_te[t_te.action == "M0"].set_index("case_id")
        M1_train_delta = float(t_tr[t_tr.action == "M1"].Y.mean() - p0_train)
        m1_ok = (M1_train_delta - KAPPA * sd0) >= -DELTA
        G["p_lcb"] = G.p - KAPPA * G.sd
        G["delta_lcb"] = G.p - G.p0 - KAPPA * np.sqrt(G.sd ** 2 + sd0 ** 2)
        G["T_pred"] = G.T_in + t_out
        G["saving"] = 1 - G.T_pred / (G.case_id.map(M0t.T_in) + t_out)
        G["ok"] = (G.p_lcb >= P_MIN) & (G.delta_lcb >= -DELTA) & (G.saving >= E_MIN)
        for pol in ("P7_ctx", "P8_ctx_fallback", "P9_ctx_incerteza"):
            chosen[pol] = {}
        for c, g in G.groupby("case_id"):
            feas = g[g.ok]
            if len(feas):
                a = feas.sort_values("T_pred").iloc[0].action
                chosen["P7_ctx"][c] = a
                chosen["P8_ctx_fallback"][c] = a
                ok9 = feas[(feas.sd <= sd_thr)] if d_te[c] <= mh.thr else feas.iloc[0:0]
                chosen["P9_ctx_incerteza"][c] = ok9.sort_values("T_pred").iloc[0].action if len(ok9) else "M0"
            else:
                chosen["P7_ctx"][c] = g.sort_values("p", ascending=False).iloc[0].action
                chosen["P8_ctx_fallback"][c] = "M1" if m1_ok else "M0"
                chosen["P9_ctx_incerteza"][c] = "M0"
        cost = G.groupby("case_id").build_s.sum()
        for pol, mp in chosen.items():
            for c, a in mp.items():
                r = tbl[(tbl.case_id == c) & (tbl.action == a)].iloc[0]
                m0 = M0t.loc[c]
                out.append({"fold": k, "policy": pol, "case_id": c, "family_id": r.family_id if "family_id" in r else cases.set_index("case_id").family_id[c], "archetype": cases.set_index("case_id").archetype[c],
                            "tier": cases.set_index("case_id").tier[c], "action": a, "Y": r.Y, "T": r["T"], "Y_M0": m0.Y, "T_M0": m0["T"],
                            "fallback": (pol == "P8_ctx_fallback" and a in ("M0", "M1")) or (pol == "P9_ctx_incerteza" and a == "M0") or (pol.startswith("P3") and a == "M0") or (pol.startswith("P4") and a == "M0")
                            or (pol.startswith("P5") and a == "M0") or (pol.startswith("P6") and a == "M0"),
                            "decisao_cpu_s": float(cost.get(c, 0.0) + feat_cost_s) if pol.startswith(("P7", "P8", "P9")) else 0.0, "modelo_contextual": f"{best[0]}|{best[1]}" if pol.startswith(("P7", "P8", "P9")) else ""})
    R = pd.DataFrame(out)
    return R, summarize_policies(R)


def summarize_policies(R: pd.DataFrame, B: int = 2000, seed: int = 5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for pol, g in R.groupby("policy"):
        fam = g.groupby("family_id").agg(Y=("Y", "mean"), Y0=("Y_M0", "mean"), T=("T", "sum"), T0=("T_M0", "sum"))
        fam["d"] = fam.Y - fam.Y0
        G = len(fam)
        idx = rng.integers(0, G, (B, G))
        sav_b = 1 - fam["T"].to_numpy()[idx].sum(1) / fam["T0"].to_numpy()[idx].sum(1)
        d_b = fam.d.to_numpy()[idx].mean(1)
        sav = 1 - fam["T"].sum() / fam["T0"].sum()
        arch = g.assign(d=g.Y - g.Y_M0).groupby("archetype").d.mean()
        rows.append({"policy": pol, "G": G, "qualidade": fam.Y.mean(), "qualidade_M0": fam.Y0.mean(), "delta_vs_M0": fam.d.mean(), "delta_ic95_lo": np.quantile(d_b, 0.025), "delta_ic95_hi": np.quantile(d_b, 0.975),
                     "economia_razao_medias": sav, "economia_ic95_lo": np.quantile(sav_b, 0.025), "economia_ic95_hi": np.quantile(sav_b, 0.975),
                     "economia_media_casos": float((1 - g["T"] / g["T_M0"]).mean()), "economia_ponderada_tokens": sav, "taxa_fallback": float(g.fallback.mean()),
                     "taxa_compressao": float(g.action.str.startswith("P").mean()), "frac_familias_lt_065": float((fam.Y < 0.65).mean()), "Q10_familiar": float(np.quantile(fam.Y, 0.10)),
                     "pior_arquetipo_delta": float(arch.min()), "pior_arquetipo": arch.idxmin(), "decisao_cpu_s_por_tarefa": float(g.decisao_cpu_s.mean()),
                     "passa_exploratorio": bool(fam.Y.mean() >= P_MIN and fam.d.mean() >= -DELTA and sav >= E_MIN)})
    return pd.DataFrame(rows)
