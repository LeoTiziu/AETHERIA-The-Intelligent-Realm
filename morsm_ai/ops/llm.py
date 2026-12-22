"""Cliente LLM LOCAL (Ollama em loopback). Recusa endpoint não-loopback e modelos remotos (:cloud). Sem API paga.
Inferência real só com MORSM_NO_REAL_LLM=0 no ambiente (padrão bloqueia), como em todo o projeto."""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request

KNOWN = {"model", "created_at", "message", "done", "done_reason", "total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration", "eval_count",
         "eval_duration", "context"}
OPTIONS = {"temperature": 0.1, "top_p": 0.8, "top_k": 0, "repeat_penalty": 1.0}   # mesmas opções das campanhas


class LLMBlocked(RuntimeError):
    pass


def check(endpoint: str, model: str, forbidden=(":cloud", "-cloud")) -> None:
    host = urllib.parse.urlparse(endpoint).hostname
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise LLMBlocked(f"endpoint não local recusado: {host}")
    if any(model.endswith(s) or s in model for s in forbidden):
        raise LLMBlocked(f"modelo remoto/pago recusado: {model}")
    if os.environ.get("MORSM_NO_REAL_LLM", "1") != "0":
        raise LLMBlocked("inferência real bloqueada (defina MORSM_NO_REAL_LLM=0)")


def chat(system: str, user: str, model: str, endpoint: str, num_ctx: int, cap: int, seed: int, timeout_s: float, post=None) -> dict:
    """Retorna contagens do provedor (prompt_eval_count/eval_count), tempos do runtime e campos inesperados. `post` permite injeção em testes."""
    body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "stream": False, "keep_alive": "15m",
            "options": {**OPTIONS, "num_predict": cap, "num_ctx": num_ctx, "seed": int(seed)}}
    t0 = time.monotonic()
    if post is None:
        req = urllib.request.Request(endpoint.rstrip("/") + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout_s) as r:   # noqa: S310 (loopback conferido em check)
            d = json.loads(r.read().decode())
    else:
        d = post(body, timeout_s)
    wall = time.monotonic() - t0
    ns = lambda k: (float(d[k]) / 1e6) if isinstance(d.get(k), (int, float)) else None  # noqa: E731  ns → ms
    pin = d.get("prompt_eval_count") if isinstance(d.get("prompt_eval_count"), int) else None
    pout = d.get("eval_count") if isinstance(d.get("eval_count"), int) else None
    gen = ns("eval_duration")
    return {"response": (d.get("message") or {}).get("content", ""), "provider_input_tokens": pin, "provider_output_tokens": pout,
            "provider_total_tokens": (pin + pout) if pin is not None and pout is not None else None, "llm_prefill_ms": ns("prompt_eval_duration"),
            "llm_generation_ms": gen, "llm_total_ms": ns("total_duration"), "load_ms": ns("load_duration"), "wall_ms": wall * 1000,
            "tokens_per_second": (pout / (gen / 1000)) if pout and gen else None, "finish_reason": d.get("done_reason"),
            "unexpected_provider_fields": sorted(set(d) - KNOWN)}
