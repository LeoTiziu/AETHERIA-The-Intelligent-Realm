"""Detector de tipo de conteúdo (heurístico, determinístico; não depende de extensão de arquivo)."""
from __future__ import annotations

import json
import re

TYPES = ("source_code", "log", "stack_trace", "test_output", "json", "tabular", "git_diff", "documentation", "conversation_history", "tool_output", "mixed")
_LOG = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}|\[\d{2}:\d{2}:\d{2}\])?.*\b(INFO|DEBUG|WARN|WARNING|ERROR|FATAL|TRACE)\b")
_BLOCK = re.compile(r"^=== (.+?) ===$", re.M)


def _scores(text: str) -> dict[str, float]:
    lines = [ln for ln in text.splitlines() if ln.strip()] or [""]
    n = len(lines)
    frac = lambda pat: sum(bool(re.search(pat, ln)) for ln in lines) / n  # noqa: E731
    s = {
        "git_diff": frac(r"^(diff --git|@@ |\+\+\+ |--- |[+-](?![+-]))") * (2 if "diff --git" in text or "\n@@ " in text else 0.5),
        "test_output": frac(r"(PASSED|FAILED|ERROR|::test_|^=+ .*(passed|failed))") * (2 if re.search(r"(passed|failed) in \d", text) else 1),
        "stack_trace": frac(r'^(Traceback|\s+File ".*", line \d+|\w+(Error|Exception):)'),
        "log": sum(bool(_LOG.match(ln)) for ln in lines) / n,
        "source_code": frac(r"^\s*(def |class |import |from \w+ import|return |if __name__|@\w+)") * 1.5,
        "documentation": frac(r"^(#{1,6} |\s*[-*] |\d+\. |REQ-\d+)") + 0.3 * frac(r"\b(MUST|SHALL|SHOULD)\b"),
        "conversation_history": frac(r"^(User|Assistant|user|assistant|USER|ASSISTANT)\s*:") * 2,
        "tabular": frac(r"^[^,\t]+([,\t][^,\t]*){3,}$") * (1.5 if len({ln.count(",") for ln in lines[:50]}) <= 2 else 0.3),
    }
    try:
        json.loads(text)
        s["json"] = 3.0
    except Exception:  # noqa: BLE001
        s["json"] = frac(r'^\s*("[\w\-]+"\s*:|[{}\[\]],?$)')
    return s


def detect(text: str) -> dict:
    """{'type': str, 'scores': {...}, 'blocks': [(name, type)]} — 'mixed' quando há blocos `=== nome ===` de tipos distintos."""
    blocks = split_blocks(text)
    if len(blocks) > 1:
        kinds = [(name, detect(body)["type"]) for name, body in blocks]
        if len({k for _, k in kinds}) > 1:
            return {"type": "mixed", "scores": {}, "blocks": kinds}
    s = _scores(text)
    best = max(s, key=lambda k: (s[k], k))
    if s[best] < 0.15:
        best = "tool_output"
    if best == "stack_trace" and s["test_output"] > 0.05:
        best = "test_output"
    return {"type": best, "scores": {k: round(v, 4) for k, v in s.items()}, "blocks": []}


def split_blocks(text: str) -> list[tuple[str, str]]:
    """Divide por cabeçalhos `=== nome ===` (convenção de contexto misto). Sem cabeçalho: um bloco."""
    idx = [m for m in _BLOCK.finditer(text)]
    if not idx:
        return [("all", text)]
    out = []
    for i, m in enumerate(idx):
        end = idx[i + 1].start() if i + 1 < len(idx) else len(text)
        out.append((m.group(1), text[m.end():end].strip("\n")))
    return out
