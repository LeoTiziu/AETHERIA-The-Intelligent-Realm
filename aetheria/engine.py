"""Núcleo do AETHERIA: fachada fina sobre `morsm_ai.ops.pipeline.Optimizer` (Static ativo + telemetria + Adaptive em SHADOW).
Mesma decisão, mesmo prompt, mesma contabilidade; só acrescenta o contrato do produto (model id, usage com rótulos)."""
from __future__ import annotations

import threading

from . import __version__
from . import models as MD
from . import paths  # noqa: F401  (insere o motor no sys.path)
from . import prompts as PR


class Engine:
    def __init__(self, telemetry: bool = True):
        from morsm_ai.ops import config as C
        from morsm_ai.ops.pipeline import Optimizer
        self.cfg = C.load()
        self.opt = Optimizer(self.cfg, store="default" if telemetry else None)
        self.lock = threading.Lock()   # tokenizador/árvores: uma decisão por vez

    @property
    def default_policy(self) -> str:
        return self.opt.static_cfg["robust_control_policy"]

    def info(self) -> dict:
        return {"product": "AETHERIA", "version": __version__, "engine": self.opt.static_cfg["version"], "default_model": MD.resolve(None, self.default_policy)[0],
                "adaptive_mode": self.opt.adaptive_state.get("mode"), "degraded": self.opt.degraded, "telemetry": self.opt.store is not None}

    @staticmethod
    def _usage(r: dict) -> dict:
        llm = r.get("llm") or {}
        return {"input_tokens_logical": r.get("T_in"), "baseline_input_tokens_logical_cf": r.get("T_in_baseline"),
                "tokens_saved_cf": (r["T_in_baseline"] - r["T_in"]) if r.get("T_in") is not None and r.get("T_in_baseline") is not None else None,
                "saving_pct_cf": r.get("saving_pct"), "counterfactual": True, "provider_input_tokens": llm.get("provider_input_tokens"),
                "provider_output_tokens": llm.get("provider_output_tokens"), "logical_output_tokens": llm.get("logical_output_tokens")}

    def optimize(self, context: str, question: str, model: str | None = None, origin: str = "real_world", project=None, session=None, run_llm: bool = False,
                 llm_model: str | None = None, run_id: str | None = None) -> dict:
        mid, pol = MD.resolve(model, self.default_policy)
        with self.lock:
            r = self.opt.optimize(context, question, policy=pol, origin=origin, project=project, session=session, run_llm=run_llm, model=llm_model, run_id=run_id)
        out = {"id": r["request_id"], "object": "aetheria.optimization", "model": mid, "policy": pol, "engine": r["static_version"], "action": r.get("action"),
               "kind": r.get("kind"), "ood": r.get("ood"), "fallback": r.get("fallback"), "messages": [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}],
               "context_view": PR.context_view(r["user"]), "prompt_sha256": r.get("prompt_sha256"), "usage": self._usage(r), "timing_ms": {"decision": r.get("decision_time_ms"), "total": r.get("total_ms"),
                                                                                             "telemetry": r.get("telemetry_overhead_ms")}, "degraded": r.get("degraded")}
        if run_llm:
            llm = r.get("llm") or {}
            out["object"] = "aetheria.chat"
            out["answer"] = llm.get("response")
            out["llm"] = {k: llm.get(k) for k in ("status", "error", "llm_total_ms", "finish_reason")}
        return out

    def feedback(self, request_id: str, value: float, source: str = "user_feedback") -> None:
        self.opt.observe(request_id, value, source, reliable=source != "user_feedback")

    def usage(self) -> dict:
        from morsm_ai.telemetry import aggregate as AG
        if self.opt.store is None:
            return {"telemetry": False}
        R = self.opt.store.query("SELECT * FROM requests")
        out = {}
        for o, g in (R.groupby("origin") if len(R) else []):
            ind = AG.indicators(g)
            out[o] = {k: ind.get(k) for k in ("total_requests", "total_tokens_original_cf", "total_tokens_optimized_logical", "total_tokens_saved_cf", "token_saving_pct_cf",
                                              "mean_quality", "tokens_per_success_logical", "ood_rate", "fallback_rate", "mean_decision_ms")}
        return {"by_origin": out, "note": "_cf = contrafactual (contexto completo renderizado, sem segunda chamada); origens nunca somadas"}
