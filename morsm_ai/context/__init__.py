"""MORSM Context Engine (protótipo do 08A-CONTEXT). Interno; nenhuma API externa é publicada nesta etapa.

Módulos: detector (tipo), lossless (L0 verificável), structural (L1 extrativo), semantic (L2, desativado), store (Context Store),
recovery (retrieve/restore), telemetry (SQLite append-only), policy (braços M0–M4 e prompt).

Uso interno futuro:
    from morsm_ai.context import MORSM
    out = MORSM(store_root, tok_len).optimize_context(task=question, context=text, policy="M4")
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

ENGINE_VERSION = "morsm_ai.context-0.1.0"


class MORSM:
    def __init__(self, store_root: Path, tok_len: Callable[[str], int]):
        from morsm_ai.context.store import ContextStore
        self.store = ContextStore(store_root)
        self.tok_len = tok_len

    def optimize_context(self, task: str, context: str, policy: str = "M4") -> dict:
        from morsm_ai.context import detector, policy as pol
        kind = detector.detect(context)["type"]
        cid = self.store.store(context, {"content_type": kind, "tokens": self.tok_len(context), "engine": ENGINE_VERSION})
        r = pol.build(policy, context, task, kind, self.tok_len)
        return {"optimized_context": r["context"] + (("\n" + r["recovered"]) if r["recovered"] else ""), "context_id": cid,
                "original_tokens": r["meta"]["T_context_original"], "optimized_tokens": r["meta"]["T_context_delivered"] + r["meta"]["T_recovery"],
                "policy": policy, "recovery_available": True, "meta": r["meta"]}
