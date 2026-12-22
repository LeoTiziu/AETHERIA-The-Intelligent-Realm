"""Políticas (braços) do 08A e montagem do prompt. Parâmetros congelados no FREEZE_08A_CONTEXT.

M0 FULL: contexto original. M1 LOSSLESS: L0. M2 STRUCTURAL: L1 (agnóstico à pergunta) sobre o original.
M3 LOSSLESS + STRUCTURAL: L1 sobre a saída do L0. M4 STRUCTURAL + RECOVERY: M2 + trechos recuperados do original
pela pergunta pública, se a regra de disparo indicar; todo token recuperado entra em T_in e em T_recovery.
Âncora M0_D0: M0 com o sistema D0 (só no caso MEDIUM de cada família). M5 SEMANTIC: não executado no 08A.
"""
from __future__ import annotations

import hashlib
from typing import Callable

from morsm_ai.context import lossless, recovery, structural

POLICY_VERSION = "morsm_ai.context.policy-1.0.0"
SYSTEM_D1 = "You are a helpful assistant."
SYSTEM_D0 = "You are Qwen, created by Alibaba Cloud. You are a helpful assistant."
ARMS = ("M0", "M1", "M2", "M3", "M4")
ANCHOR = "M0_D0"
RETENTION = 0.25           # fração de tokens mantida pelo L1
REC_BUDGET_FRAC = 0.10     # orçamento de recovery = 10 % dos tokens do contexto original
REC_TOP_K, REC_WINDOW = 8, 2
CAP = 128                  # teto de saída alto: a resposta é uma linha; truncamento não é mecanismo de economia
INSTR = "Answer with exactly one line in the form: ANSWER: <value>"


def user_prompt(context: str, question: str, recovered: str = "") -> str:
    s = f"Context:\n<<<\n{context}\n>>>\n"
    if recovered:
        s += f"\nRecovered excerpts from the original context (verbatim; L = line numbers of the original):\n<<<\n{recovered}\n>>>\n"
    return s + f"\nQuestion: {question}\n{INSTR}"


def build(arm: str, original: str, question: str, kind: str, tok_len: Callable[[str], int]) -> dict:
    """Renderiza um braço. Retorna system, user, contexto entregue, tokens por componente e metadados de compressão/recovery."""
    sysmsg = SYSTEM_D0 if arm == ANCHOR else SYSTEM_D1
    base = "M0" if arm == ANCHOR else arm
    T_orig = tok_len(original)
    meta: dict = {"arm": arm, "policy_version": POLICY_VERSION, "kind": kind, "T_context_original": T_orig}
    rec = {"triggered": False, "missing": [], "chunks": [], "tokens": 0, "ranks": []}
    if base == "M0":
        ctx, level = original, "none"
    elif base == "M1":
        ctx, m = lossless.compress(original)
        meta["L0"] = m
        meta["L0_verified"] = lossless.verify(original, ctx, m)
        level = "L0"
    elif base == "M2" or base == "M4":
        ctx, m = structural.compress(original, RETENTION, tok_len, kind)
        meta["L1"] = {k: v for k, v in m.items() if k != "kept_lines"}
        meta["L1_kept_lines"] = m["kept_lines"]
        level = "L1"
        if base == "M4":
            trig, missing = recovery.needs_recovery(question, ctx)
            rec["triggered"], rec["missing"] = trig, missing
            if trig:
                r = recovery.retrieve_text(original, question, REC_TOP_K, int(REC_BUDGET_FRAC * T_orig), tok_len, REC_WINDOW, exclude=set(m["kept_lines"]),
                                           kind=kind)
                rec.update({"chunks": r["chunks"], "tokens": r["tokens"], "ranks": r["ranks"], "text": r["text"]})
            level = "L1+REC"
    elif base == "M3":
        c0, m0 = lossless.compress(original)
        ctx, m1 = structural.compress(c0, RETENTION, tok_len, kind)
        meta["L0"], meta["L1"] = m0, {k: v for k, v in m1.items() if k != "kept_lines"}
        meta["L0_verified"] = lossless.verify(original, c0, m0)
        level = "L0+L1"
    else:
        raise ValueError(f"braço desconhecido {arm}")
    user = user_prompt(ctx, question, rec.get("text", ""))
    meta.update({"level": level, "T_context_delivered": tok_len(ctx), "recovery": {k: v for k, v in rec.items() if k != "text"}, "T_recovery": rec["tokens"]})
    meta["CR"] = 1 - meta["T_context_delivered"] / T_orig if T_orig else 0.0
    return {"system": sysmsg, "user": user, "context": ctx, "recovered": rec.get("text", ""), "meta": meta,
            "prompt_sha256": hashlib.sha256((sysmsg + "\x00" + user).encode()).hexdigest()}
