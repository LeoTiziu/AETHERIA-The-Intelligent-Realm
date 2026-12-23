"""Contabilidade de tokens da sessão.

Duas famílias que NUNCA se misturam:
- lógicos: contados pelo tokenizador Qwen2.5 de revisão fixa (o mesmo do Static), no template de chat exato;
- físicos: os que o provedor informa (Ollama: prompt_eval_count/eval_count; Claude: usage do transcript).
Métrica que o provedor não informa vale `NA_PROVIDER`; nada é estimado em silêncio.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from morsm_ai.long_horizon import NA

USAGE_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens", "cache_creation_tokens", "tool_input_tokens", "tool_output_tokens")


class Counter:
    """Contador lógico. Carrega o tokenizador sob demanda (só arquivos locais, sem rede)."""
    _tae = None

    def __init__(self, tae=None):
        self.tae = tae

    def _get(self):
        if self.tae is None:
            if Counter._tae is None:
                from morsm_ai.static.engine import TokenAccountingEngine
                Counter._tae = TokenAccountingEngine()
                Counter._tae.tok.model_max_length = 10**9   # só silencia o aviso de comprimento (contagem não muda); engine.py congelado não é editado
            self.tae = Counter._tae
        return self.tae

    @property
    def tokenizer_id(self) -> str:
        return self._get().tokenizer_id

    def count(self, text: str) -> int:
        return self._get().length(text) if text else 0

    def chat(self, system: str, user: str) -> int:
        return self._get().chat(system, user)


def normalize_usage(raw: dict, mapping: dict) -> dict:
    """Converte o usage de um provedor nos campos canônicos; campo sem origem → NA_PROVIDER (nunca 0)."""
    out = {}
    for k in USAGE_FIELDS:
        src = mapping.get(k)
        v = raw.get(src) if src else None
        out[k] = int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else NA
    return out


def num(v) -> int:
    """Valor numérico para somas; NA_PROVIDER conta como 0 só onde o chamador declarar (ver SessionLedger)."""
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


@dataclass
class SessionLedger:
    """Acumulador da sessão. session_tokens_cumulative = Σ (input + output) físicos das chamadas.
    Se alguma chamada não tem contagem física, `physical_complete` fica False e o acumulado físico deixa de ser afirmado."""
    calls: int = 0
    session_tokens_cumulative: int = 0
    logical_tokens_cumulative: int = 0
    context_tokens_peak: int = 0
    tokens_saved_cumulative: int = 0
    tokens_retrieved_cumulative: int = 0
    tokens_summarized_cumulative: int = 0
    tokens_discarded_cumulative: int = 0
    physical_complete: bool = True
    truncations_detected: int = 0
    history: list = field(default_factory=list)

    def add(self, usage: dict, logical_in: int, logical_out: int, saved: int = 0, retrieved: int = 0, summarized: int = 0, discarded: int = 0,
            truncated: bool = False) -> dict:
        self.calls += 1
        pin, pout = usage.get("input_tokens", NA), usage.get("output_tokens", NA)
        if pin == NA or pout == NA:
            self.physical_complete = False
        self.session_tokens_cumulative += num(pin) + num(pout)
        self.logical_tokens_cumulative += logical_in + logical_out
        self.context_tokens_peak = max(self.context_tokens_peak, num(pin) if pin != NA else logical_in)
        self.tokens_saved_cumulative += saved
        self.tokens_retrieved_cumulative += retrieved
        self.tokens_summarized_cumulative += summarized
        self.tokens_discarded_cumulative += discarded
        self.truncations_detected += int(bool(truncated))
        snap = {"calls": self.calls, "session_tokens_cumulative": self.session_tokens_cumulative, "logical_tokens_cumulative": self.logical_tokens_cumulative,
                "context_tokens_peak": self.context_tokens_peak, "physical_complete": self.physical_complete}
        self.history.append(snap)
        return snap


def detect_truncation(logical_in: int, provider_in, tolerance: int = 16) -> bool | str:
    """Truncamento silencioso do runtime: o provedor avaliou menos tokens do que o prompt lógico tem.
    A contagem do Ollama não muda com cache de prefixo (reconciliação do 08B), então a comparação é direta."""
    if provider_in == NA or provider_in is None:
        return NA
    return int(provider_in) < int(logical_in) - tolerance


def scale_of(cum: int, scales: dict) -> str | None:
    for name, (lo, hi) in scales.items():
        if cum >= lo and (hi is None or cum < hi):
            return name
    return None
