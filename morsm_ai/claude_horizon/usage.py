"""Contabilidade de uso do Claude (provedor) e ledger de sessão com D-LH2 corrigido.

Campos brutos preservados, nunca somados em silêncio: input_tokens (fresh), cache_read_input_tokens, cache_creation_input_tokens, output_tokens.
active_context_tokens_call (fórmula F1, DERIVED) = input_tokens + cache_read_input_tokens + cache_creation_input_tokens: na API de mensagens
os três campos são partes disjuntas do prompt da requisição (antes do 1.º breakpoint de cache = fresh; lidos do cache; gravados no cache).
A fórmula é conferida empiricamente por `prefix_consistency` (o cache lido na chamada k+1 deve cobrir ≈ o prompt da chamada k).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from morsm_ai.claude_horizon import NA

RAW = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def num(v) -> int | None:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def normalize(u: dict | None) -> dict:
    u = u or {}
    out = {k: (num(u.get(k)) if num(u.get(k)) is not None else NA) for k in RAW}
    out["active_context_tokens_call"] = (sum(out[k] for k in RAW[:3]) if all(out[k] != NA for k in RAW[:3]) else NA)
    cc = u.get("cache_creation") or {}
    out["cache_creation_1h"] = num(cc.get("ephemeral_1h_input_tokens"))
    out["cache_creation_5m"] = num(cc.get("ephemeral_5m_input_tokens"))
    out["thinking_tokens"] = num((u.get("output_tokens_details") or {}).get("thinking_tokens"))
    return out


@dataclass
class SessionLedger2:
    """Acumulador por sessão/braço. D-LH2 corrigido: pico físico só com contagem física; pico lógico separado; nunca há fallback."""
    calls: int = 0
    fresh_input: int = 0
    cache_read: int = 0
    cache_creation: int = 0
    output: int = 0
    active_peak_physical: int | None = None
    logical_peak: int | None = None
    physical_complete: bool = True

    def add(self, u: dict, logical_in: int | None = None) -> None:
        self.calls += 1
        if any(u.get(k) == NA for k in RAW):
            self.physical_complete = False
        self.fresh_input += u["input_tokens"] if u["input_tokens"] != NA else 0
        self.cache_read += u["cache_read_input_tokens"] if u["cache_read_input_tokens"] != NA else 0
        self.cache_creation += u["cache_creation_input_tokens"] if u["cache_creation_input_tokens"] != NA else 0
        self.output += u["output_tokens"] if u["output_tokens"] != NA else 0
        a = u.get("active_context_tokens_call")
        if a not in (None, NA):
            self.active_peak_physical = a if self.active_peak_physical is None else max(self.active_peak_physical, a)
        if logical_in is not None:
            self.logical_peak = logical_in if self.logical_peak is None else max(self.logical_peak, logical_in)

    @property
    def session_tokens_cumulative(self) -> int:
        return self.fresh_input + self.cache_read + self.cache_creation + self.output

    def as_dict(self) -> dict:
        return {"calls": self.calls, "fresh_input": self.fresh_input, "cache_read": self.cache_read, "cache_creation": self.cache_creation, "output": self.output,
                "session_tokens_cumulative": self.session_tokens_cumulative, "active_peak_physical": self.active_peak_physical,
                "logical_peak": self.logical_peak, "physical_complete": self.physical_complete}


def prefix_consistency(calls: list[dict]) -> dict:
    """Validação empírica de F1: fração de chamadas consecutivas em que cache_read(k+1) ≥ 0,9 × active(k)."""
    ok = n = 0
    for a, b in zip(calls, calls[1:]):
        if a.get("active_context_tokens_call") in (None, NA) or b.get("cache_read_input_tokens") in (None, NA):
            continue
        n += 1
        ok += int(b["cache_read_input_tokens"] >= 0.9 * a["active_context_tokens_call"])
    return {"pairs": n, "share_prefix_reused": ok / n if n else None}


def cost_view(model_usage: dict | None) -> dict:
    """Custo a PREÇO DE TABELA informado pelo próprio Claude Code (costBasis=list). Não é cobrança verificada (assinatura)."""
    mu = model_usage or {}
    return {"cost_usd_list": sum(float(v.get("costUSD") or 0) for v in mu.values()), "cost_basis": sorted({str(v.get("costBasis")) for v in mu.values()}),
            "models": sorted(mu)}
