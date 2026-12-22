"""Dados SIMULADOS (nunca entram em relatório científico): resultados sintéticos no esquema do executor, a partir do plano físico real.
Logit(p) = β0 + u_família + v_caso + 2,0·(b − 0,15)/0,1·0,35 − 0,25·x1² − 0,6·(tamanho) + 0,3·prop_id; M0/M1 sem compressão têm logit maior."""
from __future__ import annotations

import numpy as np
import pandas as pd


def simulate(plan: pd.DataFrame, f1: pd.DataFrame, seed: int = 0, effect_b: float = 0.8, family_sd: float = 1.3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    d = plan.merge(f1[["case_id", "T_context", "id_density", "ids_in_context_frac"]], on="case_id", how="left")
    ug = {f: rng.normal(0, family_sd) for f in d.family_id.unique()}
    vc = {c: rng.normal(0, 0.8) for c in d.case_id.unique()}
    size = np.log(d.T_context.to_numpy() / 6000)
    comp = d.arm.str.startswith("R")
    x1, x2 = d.x1.fillna(0).to_numpy(), d.x2.fillna(0).to_numpy()
    eta = 1.0 + d.family_id.map(ug).to_numpy() + d.case_id.map(vc).to_numpy() - 0.35 * size
    eta = eta + np.where(comp, effect_b * x2 - 0.25 * x1 ** 2 + 0.15 * x1 - 0.5 * (1 - 0 * x1), 0.3)
    p = 1 / (1 + np.exp(-eta))
    y = (rng.random(len(d)) < p).astype(int)
    out = d.copy()
    out["status"] = "OK"
    out["Y"] = y
    out["T_in"] = d.T_in_expected
    out["T_out"] = np.clip(rng.normal(31, 6, len(d)), 12, 120).round().astype(int)
    out["T"] = out.T_in + out.T_out
    out["FR"] = np.clip(0.4 + 0.5 * p + rng.normal(0, 0.1, len(d)), 0, 1)
    out["trunc"], out["lat"], out["prefill_s"], out["decode_s"], out["load_s"] = 0, rng.gamma(4, 0.4, len(d)), rng.gamma(3, 0.3, len(d)), 0.15, 0.0
    # determinismo simulado: réplica 1 do centro repete a réplica 0 (mesma seed)
    k0 = out[(out.design_point == "P05") & (out.replicate == 0)].set_index("case_id")
    m1 = (out.design_point == "P05") & (out.replicate == 1)
    for col in ("Y", "T_out"):
        out.loc[m1, col] = out.loc[m1, "case_id"].map(k0[col]).to_numpy()
    out["T"] = out.T_in + out.T_out
    out["cold"] = False
    out["count_matches"] = True
    out["resp_sha256"] = (out.case_id + out.design_point + out.seed_gen.astype(str) + out.Y.astype(str) + out.T_out.astype(str)).map(lambda x: str(hash(x) % 10**12))
    out["failure_mode"] = np.where(y == 1, "OK", "WRONG_ANSWER")
    return out
