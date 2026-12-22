"""L1 — compressão ESTRUTURAL/EXTRATIVA, agnóstica à pergunta (aplicada no momento de armazenar).

Mantém linhas originais sem reescrevê-las; remove o restante e deixa ponte para recovery:
`[... N lines omitted (L{a}-L{b}), recoverable ...]` (números de linha do texto de entrada, base 1).
Prioridade por tipo (regras fixas, sem acesso a pergunta, gabarito ou fatos):
- log: ERROR/FATAL/CRITICAL 3; WARN 2; marcadores de ciclo de vida (start, deploy, shutdown, version) 2; vizinhos ±1 de nível 3 → 1.
- test_output/stack_trace: FAILED/ERROR, Traceback, frames `File "...", line N`, linhas `XxxError:`, resumo final 3; warnings 1.
- json (pretty-printed): chaves de 1º nível e os 2 primeiros registros 2; linhas com valores de falha (failed, error, critical) 2.
- source_code: imports, constantes MAIÚSCULAS, assinaturas def/class, decoradores, 1ª linha de docstring 3.
- git_diff: cabeçalhos diff/---/+++/@@ e linhas alteradas (+/-) 3.
- documentation: títulos 3; linhas com MUST/SHALL/REQ-/“superseded”/“deprecated” 2.
- conversation_history: as 6 últimas falas 3; falas com palavras de decisão (decid*, final*, let's use/go with, go with, switch*, chang*, we'll use, instead) 2.
- mixed: cada bloco `=== nome ===` com a regra do seu tipo e o mesmo orçamento relativo; o cabeçalho é sempre mantido.
Orçamento: linhas por prioridade (desempate: posição) até `retention × tokens do texto`; saída em ordem original.
"""
from __future__ import annotations

import re
from typing import Callable

from morsm_ai.context import detector

L1_VERSION = "morsm_ai.context.structural-1.0.1"
OMIT = "[... {n} lines omitted (L{a}-L{b}), recoverable ...]"
_DECISION = re.compile(r"\b(decid\w*|final\w*|let's (use|go with)|go with|switch\w*|chang\w*|we'll use|instead)\b", re.I)


def _turn_starts(lines: list[str]) -> list[int]:
    return [i for i, ln in enumerate(lines) if re.match(r"^(User|Assistant)\s*:", ln)]


def priorities(lines: list[str], kind: str) -> list[int]:
    p = [0] * len(lines)
    if kind == "log":
        for i, ln in enumerate(lines):
            if re.search(r"\b(ERROR|FATAL|CRITICAL)\b", ln):
                p[i] = 3
            elif re.search(r"\bWARN(ING)?\b", ln):
                p[i] = 2
            elif re.search(r"\b(start(ed|ing)?|deploy(ed|ment)?|shutdown|version|release)\b", ln, re.I):
                p[i] = 2
        for i in [i for i, v in enumerate(p) if v == 3]:
            for j in (i - 1, i + 1):
                if 0 <= j < len(p) and p[j] == 0:
                    p[j] = 1
    elif kind in ("test_output", "stack_trace"):
        for i, ln in enumerate(lines):
            if re.search(r'(FAILED|\bERROR\b|Traceback|^\s+File ".*", line \d+|^\w*(Error|Exception)\b:?|^E\s+|=+ .*(failed|passed|error))', ln):
                p[i] = 3
            elif re.search(r"(Warning|WARN)", ln):
                p[i] = 1
    elif kind == "json":
        depth, rec = 0, 0
        for i, ln in enumerate(lines):
            s = ln.strip()
            if depth <= 1 and re.match(r'^"[\w\-]+"\s*:', s):
                p[i] = 2
            if depth == 2 and s.startswith("{"):
                rec += 1
            if depth >= 2 and rec <= 2:
                p[i] = max(p[i], 2)
            if re.search(r'"(failed|error|critical|FAILED|ERROR)"', s):
                p[i] = max(p[i], 2)
            depth += s.count("{") + s.count("[") - s.count("}") - s.count("]")
    elif kind == "source_code":
        for i, ln in enumerate(lines):
            if re.match(r"^\s*(import |from \S+ import |@|def |async def |class )", ln) or re.match(r"^[A-Z][A-Z0-9_]+\s*(:[^=]+)?=", ln):
                p[i] = 3
            elif i > 0 and re.match(r'^\s*("""|\'\'\')', ln) and re.match(r"^\s*(def|class|async def) ", lines[i - 1]):
                p[i] = 3
    elif kind == "git_diff":
        for i, ln in enumerate(lines):
            if re.match(r"^(diff --git|--- |\+\+\+ |@@ |[+-])", ln):
                p[i] = 3
    elif kind == "documentation":
        for i, ln in enumerate(lines):
            if re.match(r"^#{1,6} ", ln):
                p[i] = 3
            elif re.search(r"\b(MUST|SHALL|REQ-\d+|superseded|deprecated)\b", ln):
                p[i] = 2
    elif kind == "conversation_history":
        starts = _turn_starts(lines) + [len(lines)]
        turns = list(zip(starts[:-1], starts[1:]))
        for k, (a, b) in enumerate(turns):
            txt = "\n".join(lines[a:b])
            v = 3 if k >= len(turns) - 6 else (2 if _DECISION.search(txt) else 0)
            for i in range(a, b):
                p[i] = v
    else:  # tool_output, tabular e outros: cabeçalho + primeiras linhas
        for i in range(min(5, len(lines))):
            p[i] = 2
    return p


def compress(text: str, retention: float, tok_len: Callable[[str], int], kind: str | None = None) -> tuple[str, dict]:
    """Retorna (texto comprimido, metadados com linhas mantidas). `retention` ∈ (0, 1]."""
    if not 0 < retention <= 1:
        raise ValueError("retention fora de (0, 1]")
    kind = kind or detector.detect(text)["type"]
    if kind == "mixed":
        parts, kept_all, offset = [], [], 0
        lines_all = text.split("\n")
        for i, ln in enumerate(lines_all):
            if re.match(r"^=== .+ ===$", ln):
                kept_all.append(i)
        # processa cada bloco com o seu tipo, preservando números de linha globais
        heads = kept_all + [len(lines_all)]
        out_lines: list[tuple[int, str]] = []
        for h, nxt in zip(heads[:-1], heads[1:]):
            body = lines_all[h + 1:nxt]
            sub_kind = detector.detect("\n".join(body))["type"]
            sub_kind = "tool_output" if sub_kind == "mixed" else sub_kind
            keep = _select(body, sub_kind, retention, tok_len)
            out_lines.append((h, lines_all[h]))
            out_lines += [(h + 1 + j, body[j]) for j in keep]
        if heads[0] > 0:  # texto antes do primeiro cabeçalho
            pre = lines_all[:heads[0]]
            out_lines = [(j, pre[j]) for j in _select(pre, "tool_output", retention, tok_len)] + out_lines
        kept = sorted(i for i, _ in out_lines)
        return _render(lines_all, kept, tok_len), {"version": L1_VERSION, "kind": "mixed", "retention": retention, "kept_lines": kept, "n_lines": len(lines_all)}
    lines = text.split("\n")
    kept = _select(lines, kind, retention, tok_len)
    return _render(lines, kept, tok_len), {"version": L1_VERSION, "kind": kind, "retention": retention, "kept_lines": kept, "n_lines": len(lines)}


def _select(lines: list[str], kind: str, retention: float, tok_len) -> list[int]:
    if not lines:
        return []
    p = priorities(lines, kind)
    budget = retention * max(tok_len("\n".join(lines)), 1)
    order = sorted(range(len(lines)), key=lambda i: (-p[i], i))
    kept, used = [], 0
    for i in order:
        c = tok_len(lines[i]) + 1
        if used + c > budget:
            if p[i] == 0:
                break
            continue
        kept.append(i)
        used += c
    return sorted(kept)


def _render(lines: list[str], kept: list[int], tok_len=None) -> str:
    """Saída em ordem original; cada lacuna vira uma marca de omissão, exceto quando a marca custaria tantos ou mais tokens
    que as linhas omitidas (aí as linhas originais ficam, literalmente)."""
    out = []
    ks = set(kept)
    i = 0
    while i < len(lines):
        if i in ks:
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and j not in ks:
            j += 1
        mark = OMIT.format(n=j - i, a=i + 1, b=j)
        if tok_len is not None and tok_len("\n".join(lines[i:j])) <= tok_len(mark):
            out.extend(lines[i:j])
        else:
            out.append(mark)
        i = j
    return "\n".join(out)
