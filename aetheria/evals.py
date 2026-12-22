"""Evals de regressão (`aeth evals ci`): reexecuta casos-fixture congelados e FALHA se ação, OOD, prompt ou tokens divergirem.
Fixtures: 10-ROBUST DEV (decisões P11 e plano físico) e 14-CONF (decisões P11/P11G). Sem LLM."""
from __future__ import annotations

import json

import pandas as pd

from .paths import ENGINE_ROOT


def ci(engine, n: int = 40, seed: int = 0) -> dict:
    rb = ENGINE_ROOT / "planning" / "10ROBUST"
    cases = {c["case_id"]: c for c in json.loads((rb / "corpus" / "corpus_10ROB_dev_public.json").read_text(encoding="utf-8"))["cases"]}
    D = pd.read_csv(rb / "plan" / "P11_DECISIONS_10ROB_DEV.csv")
    P = pd.read_csv(rb / "plan" / "PHYSICAL_PLAN_10ROB_DEV.csv").set_index("physical_attempt_id")
    S = pd.concat([D[D.acao_P11 == a].head(2) for a in D.acao_P11.unique()] + [D.sample(min(n, len(D)), random_state=seed)]).drop_duplicates("case_id")
    c14 = ENGINE_ROOT / "planning" / "14CONF"
    D14 = pd.read_csv(c14 / "plan" / "P11_DECISIONS_14CONF.csv").sample(min(n, 768), random_state=seed)
    cases14 = {c["case_id"]: c for c in json.loads((c14 / "corpus" / "corpus_14CONF_conf_public.json").read_text(encoding="utf-8"))["cases"]}
    fails, k = [], 0
    for r in S.itertuples():
        c = cases[r.case_id]
        o = engine.optimize(c["context"], c["question"], model="aetheria-trim-1", origin="synthetic")
        row = P.loc[f"DEV__{r.case_id}__P11"]
        ok = o["action"] == r.acao_P11 and o["ood"] == bool(r.ood_flag) and o["prompt_sha256"] == row.prompt_sha256 and o["usage"]["input_tokens_logical"] == int(row.T_in_expected)
        k += 1
        if not ok:
            fails.append({"fixture": "10ROB", "case_id": r.case_id, "esperado": r.acao_P11, "obtido": o["action"]})
    for r in D14.itertuples():
        c = cases14[r.case_id]
        for mid, exp in (("aetheria-trim-1", r.acao_P11), ("aetheria-guard-1", r.acao_P11G)):
            o = engine.optimize(c["context"], c["question"], model=mid, origin="synthetic")
            k += 1
            if o["action"] != exp:
                fails.append({"fixture": "14CONF", "case_id": r.case_id, "model": mid, "esperado": exp, "obtido": o["action"]})
    return {"checks": k, "failures": fails, "PASS": not fails}
