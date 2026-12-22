"""Recovery seletivo, local e auditável: `retrieve(context_id, query, top_k, budget)` e `restore(context_id)`.

Índice por linha do ORIGINAL guardado no Context Store. Pontuação de cada linha candidata:
  3 × (nº de identificadores da consulta presentes na linha, correspondência exata)  +  BM25 (k1 = 1,2, b = 0,75) dos termos da consulta.
Cada linha escolhida vira um trecho com janela de ±`window` linhas (trechos sobrepostos são fundidos); trechos entram por
pontuação até `top_k` trechos e `budget` tokens. A consulta vem só da pergunta pública (nunca de gabarito ou teste).
Regra de disparo (pré-especificada, `needs_recovery`): recupera se algum identificador da pergunta não aparece no contexto comprimido.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Callable

from morsm_ai.context.store import ContextStore

REC_VERSION = "morsm_ai.context.recovery-1.0.0"
_TOK = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")
_ID = re.compile(r"`([^`]+)`|'([^']+)'|\"([^\"]+)\"|\b([A-Za-z]+[-_][A-Za-z0-9_\-.]+|[A-Za-z]*\d+[A-Za-z0-9_\-.]*|[A-Z][A-Z0-9_]{2,})\b")
STOP = set("the a an of to in on for and or is are was were be by with what which who how many much does do did at from that this it as value file line".split())


def identifiers(query: str) -> list[str]:
    """Identificadores da pergunta: trechos entre crases/aspas, tokens com hífen/sublinhado/dígito e constantes MAIÚSCULAS."""
    out = []
    for m in _ID.finditer(query):
        s = next(g for g in m.groups() if g)
        s = s.strip(".,;:?")
        if len(s) >= 2 and s.lower() not in STOP and s not in out:
            out.append(s)
    return out


def needs_recovery(query: str, compressed: str) -> tuple[bool, list[str]]:
    missing = [i for i in identifiers(query) if i not in compressed]
    return bool(missing), missing


def _terms(s: str) -> list[str]:
    return [t.lower() for t in _TOK.findall(s) if t.lower() not in STOP]


def score_lines(lines: list[str], query: str, ids: list[str]) -> list[float]:
    docs = [_terms(ln) for ln in lines]
    N = len(docs)
    avg = sum(map(len, docs)) / max(N, 1) or 1.0
    df = Counter(t for d in docs for t in set(d))
    q = set(_terms(query))
    sc = []
    for ln, d in zip(lines, docs):
        tf = Counter(d)
        bm = sum(math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg)) for t in q if tf[t])
        sc.append(3.0 * sum(i in ln for i in ids) + bm)
    return sc


def unit_span(lines: list[str], i: int, kind: str, window: int, max_lines: int = 40) -> tuple[int, int]:
    """Índice estrutural: expande a linha i até a unidade que a contém (registro JSON, função/classe, fala, bloco de teste);
    sem unidade reconhecível (ou unidade > max_lines), usa ±window linhas."""
    n = len(lines)
    if kind == "json":
        ind = len(lines[i]) - len(lines[i].lstrip())
        a = i
        while a > 0 and not (lines[a].strip() == "{" and len(lines[a]) - len(lines[a].lstrip()) < ind):
            a -= 1
        b = i
        while b < n - 1 and not (lines[b].strip().startswith("}") and len(lines[b]) - len(lines[b].lstrip()) < ind):
            b += 1
        if lines[a].strip() == "{" and b - a + 1 <= max_lines:
            return a, b + 1
    elif kind == "source_code":
        a = i
        while a > 0 and not re.match(r"^(def |class |async def )", lines[a]):
            a -= 1
        b = i + 1
        while b < n and not re.match(r"^(def |class |async def |[A-Z][A-Z0-9_]+\s*=)", lines[b]):
            b += 1
        if re.match(r"^(def |class |async def )", lines[a]) and b - a <= max_lines:
            return a, b
    elif kind == "conversation_history":
        a = i
        while a > 0 and not re.match(r"^(User|Assistant)\s*:", lines[a]):
            a -= 1
        b = i + 1
        while b < n and not re.match(r"^(User|Assistant)\s*:", lines[b]):
            b += 1
        if b - a <= max_lines:
            return a, b
    return max(0, i - window), min(n, i + window + 1)


def retrieve_text(original: str, query: str, top_k: int, budget: int, tok_len: Callable[[str], int], window: int = 2,
                  exclude: set[int] | None = None, ids: list[str] | None = None, kind: str = "") -> dict:
    lines = original.split("\n")
    ids = identifiers(query) if ids is None else ids
    sc = score_lines(lines, query, ids)
    exclude = exclude or set()
    order = sorted((i for i in range(len(lines)) if sc[i] > 0 and i not in exclude), key=lambda i: (-sc[i], i))
    chunks: list[tuple[int, int]] = []
    used = 0
    ranks = []
    for rank, i in enumerate(order):
        a, b = unit_span(lines, i, kind, window)
        if any(a <= cb and ca <= b for ca, cb in chunks):   # sobreposição com trecho já escolhido: funde
            k = next(k for k, (ca, cb) in enumerate(chunks) if a <= cb and ca <= b)
            ca, cb = chunks[k]
            na, nb = min(a, ca), max(b, cb)
            extra = tok_len("\n".join(lines[na:nb])) - tok_len("\n".join(lines[ca:cb]))
            if used + extra > budget:
                continue
            chunks[k] = (na, nb)
            used += extra
            continue
        if len(chunks) >= top_k:
            continue
        c = tok_len("\n".join(lines[a:b])) + 8
        if used + c > budget:
            continue
        chunks.append((a, b))
        ranks.append(rank)
        used += c
    chunks.sort()
    text = "\n".join(f"[L{a + 1}-L{b}]\n" + "\n".join(lines[a:b]) for a, b in chunks)
    return {"version": REC_VERSION, "chunks": chunks, "text": text, "tokens": tok_len(text) if text else 0, "ids": ids, "n_candidates": len(order), "ranks": ranks}


def retrieve(store: ContextStore, context_id: str, query: str, top_k: int, budget: int, tok_len: Callable[[str], int], **kw) -> dict:
    return retrieve_text(store.restore(context_id), query, top_k, budget, tok_len, **kw)


def restore(store: ContextStore, context_id: str) -> str:
    return store.restore(context_id)
