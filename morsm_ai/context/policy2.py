"""Políticas do 08A-2 (módulo ADITIVO; policy.py do 08A fica congelado).

Desenho: fatorial 3 × 3 de retenção estrutural r (L1 agnóstico à pergunta, versão 1.0.1) × orçamento de recovery SEMPRE LIGADO b
(fração dos tokens do original; b = 0 desliga), mais as referências M0 (completo) e M1 (L0 sem perda). O braço L0 + L1 do 08A sai do
desenho (defeito: o L0 minifica JSON para uma linha e o L1 por linha colapsa).
Recovery sempre ligado: a consulta é a pergunta pública; pontuação 3 × identificadores + BM25; trechos na unidade estrutural; linhas já
mantidas pelo L1 excluídas; até 12 trechos e b × T_original tokens. Nenhuma entrada oculta é usada.
"""
from __future__ import annotations

import hashlib
from typing import Callable

from morsm_ai.context import lossless, recovery, structural
from morsm_ai.context.policy import CAP, INSTR, SYSTEM_D1, user_prompt  # noqa: F401  (mesmo prompt e teto do 08A)

POLICY2_VERSION = "morsm_ai.context.policy2-1.0.0"
R_LEVELS = (0.25, 0.40, 0.60)
B_LEVELS = (0.0, 0.05, 0.15)
TOP_K, WINDOW = 12, 2
REFS = ("M0", "M1")
CELLS = tuple(f"R{int(r * 100):02d}B{int(round(b * 100)):02d}" for r in R_LEVELS for b in B_LEVELS)
ARMS = REFS + CELLS


def cell_params(arm: str) -> tuple[float, float]:
    return int(arm[1:3]) / 100, int(arm[4:6]) / 100


def build(arm: str, original: str, question: str, kind: str, tok_len: Callable[[str], int]) -> dict:
    T_orig = tok_len(original)
    meta: dict = {"arm": arm, "policy_version": POLICY2_VERSION, "kind": kind, "T_context_original": T_orig, "recovery": {"triggered": False, "chunks": [], "ranks": []}}
    rec_text = ""
    if arm == "M0":
        ctx, level, r, b = original, "none", None, None
    elif arm == "M1":
        ctx, m = lossless.compress(original)
        meta["L0_verified"] = lossless.verify(original, ctx, m)
        level, r, b = "L0", None, None
    else:
        r, b = cell_params(arm)
        ctx, m = structural.compress(original, r, tok_len, kind)
        level = "L1" if b == 0 else "L1+REC"
        if b > 0:
            rr = recovery.retrieve_text(original, question, TOP_K, int(b * T_orig), tok_len, WINDOW, exclude=set(m["kept_lines"]), kind=kind)
            rec_text = rr["text"]
            meta["recovery"] = {"triggered": bool(rr["chunks"]), "chunks": rr["chunks"], "ranks": rr["ranks"]}
    user = user_prompt(ctx, question, rec_text)
    T_rec_block = (tok_len(user) - tok_len(user_prompt(ctx, question, ""))) if rec_text else 0   # inclui o cabeçalho dos trechos (correção do 08A)
    meta.update({"level": level, "retention": r, "rec_budget": b, "T_context_delivered": tok_len(ctx), "T_recovery": T_rec_block})
    meta["CR"] = 1 - meta["T_context_delivered"] / T_orig if T_orig else 0.0
    meta["CR_total"] = 1 - (meta["T_context_delivered"] + T_rec_block) / T_orig if T_orig else 0.0
    return {"system": SYSTEM_D1, "user": user, "context": ctx, "recovered": rec_text, "meta": meta,
            "prompt_sha256": hashlib.sha256((SYSTEM_D1 + "\x00" + user).encode()).hexdigest()}
