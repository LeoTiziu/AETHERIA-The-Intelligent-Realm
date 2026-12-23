"""Interface de provedor (agnóstica). Implementados só os adapters que existem neste ambiente:
- OllamaAdapter: executa no LLM local (loopback, sem :cloud, trava MORSM_NO_REAL_LLM do projeto via ops.llm).
- ClaudeTranscriptAdapter: SÓ LEITURA do usage gravado nos transcripts do Claude Code; `execute` recusa (BLOCKED_EXTERNAL sem orçamento).
OpenAI/Codex, Gemini e outros: não implementados (nenhuma integração fictícia).
"""
from __future__ import annotations

import json
import urllib.request

from morsm_ai.long_horizon import NA
from morsm_ai.long_horizon.tokens import Counter, normalize_usage
from morsm_ai.ops import llm as LLM


class BlockedExternal(RuntimeError):
    pass


class ProviderAdapter:
    name = "abstract"
    usage_map: dict = {}

    def count_tokens(self, system: str, user: str) -> int:
        raise NotImplementedError

    def get_context_limit(self) -> dict:
        raise NotImplementedError

    def get_usage(self, response: dict) -> dict:
        raise NotImplementedError

    def normalize_usage(self, raw: dict) -> dict:
        return normalize_usage(raw, self.usage_map)

    def execute(self, system: str, user: str, seed: int) -> dict:
        raise NotImplementedError


class OllamaAdapter(ProviderAdapter):
    name = "ollama"
    usage_map = {"input_tokens": "provider_input_tokens", "output_tokens": "provider_output_tokens"}   # cache/tool: o Ollama não informa → NA_PROVIDER

    def __init__(self, cfg: dict, counter: Counter | None = None, post=None):
        p = cfg["provider"]
        self.endpoint, self.model, self.num_ctx, self.cap, self.timeout = p["endpoint"], p["model"], int(p["num_ctx"]), int(p["output_cap"]), float(p.get("timeout_s", 600))
        self.counter = counter or Counter()
        self.post = post

    def count_tokens(self, system: str, user: str) -> int:
        return self.counter.chat(system, user)

    def get_context_limit(self) -> dict:
        native = NA
        try:
            req = urllib.request.Request(self.endpoint.rstrip("/") + "/api/show", data=json.dumps({"model": self.model}).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:   # noqa: S310 (loopback)
                info = json.loads(r.read().decode()).get("model_info", {})
            native = next((int(v) for k, v in info.items() if k.endswith(".context_length")), NA)
        except Exception:  # noqa: BLE001
            pass
        return {"configured_num_ctx": self.num_ctx, "model_native_context": native, "output_cap": self.cap,
                "limit_reason": "VRAM 8 GB: maior num_ctx com o 7B inteiro na GPU (preflight 08A)"}

    def get_usage(self, response: dict) -> dict:
        return self.normalize_usage(response)

    def execute(self, system: str, user: str, seed: int) -> dict:
        if self.post is None:
            LLM.check(self.endpoint, self.model)
        r = LLM.chat(system, user, self.model, self.endpoint, self.num_ctx, self.cap, seed, self.timeout, post=self.post)
        r["usage"] = self.get_usage(r)
        return r


class ClaudeTranscriptAdapter(ProviderAdapter):
    name = "claude_transcript"
    usage_map = {"input_tokens": "input_tokens", "output_tokens": "output_tokens", "cached_input_tokens": "cache_read_input_tokens",
                 "cache_creation_tokens": "cache_creation_input_tokens"}

    def count_tokens(self, system: str, user: str) -> int:
        raise BlockedExternal("tokenizador do Claude não disponível localmente; use o usage do transcript")

    def get_context_limit(self) -> dict:
        return {"configured_num_ctx": NA, "model_native_context": NA, "limit_reason": "definido pelo Claude Code; não exposto no transcript"}

    def get_usage(self, message_usage: dict) -> dict:
        u = self.normalize_usage(message_usage)
        u["context_tokens_call"] = sum(int(message_usage.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        return u

    def execute(self, system: str, user: str, seed: int) -> dict:
        raise BlockedExternal("execução no Claude Code exige autorização de orçamento (CLAUDE.md do projeto)")
