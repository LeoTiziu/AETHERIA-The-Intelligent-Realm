"""Critical Fact Ledger: fatos que não podem ser esquecidos pela compactação.

Detecção heurística (regex sobre mensagens do usuário) com a incerteza registrada; marcação explícita via `add(..., method="explicit")`.
Os fatos com must_retain ficam fixados no HOT; nunca são descartados sem checkpoint recuperável.
retention_score = fatos disponíveis quando exigidos / fatos exigidos (disponível = valor presente no prompt entregue).
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

CUES = re.compile(r"(?i)\b(decision|decided|constraint|remember|must|never|always|update|requirement|do not|don't)\b")
CATEGORY = [("update", re.compile(r"(?i)\bupdate\b")), ("constraint", re.compile(r"(?i)\b(must|never|always|do not|don't|constraint)\b")),
            ("decision", re.compile(r"(?i)\b(decision|decided)\b"))]


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FactLedger:
    def __init__(self, session_id: str, path: Path | None = None):
        self.session_id = session_id
        self.path = path
        self.facts: list[dict] = []

    def detect(self, text: str, source: str, step: int) -> dict | None:
        """Heurística: mensagem do usuário com marcador de decisão/restrição vira fato crítico. Confiança declarada, não medida."""
        if not CUES.search(text):
            return None
        cat = next((c for c, rx in CATEGORY if rx.search(text)), "other")
        return self.add(text, source, step, category=cat, importance=0.9 if cat in ("decision", "update", "constraint") else 0.6,
                        method="heuristic_regex", uncertainty="heurística de palavras-chave; falso positivo/negativo não medido fora do harness")

    def add(self, text: str, source: str, step: int, category: str = "explicit", importance: float = 1.0, must_retain: bool = True,
            method: str = "explicit", uncertainty: str | None = None) -> dict:
        h = hashlib.sha256(text.encode()).hexdigest()
        for f in self.facts:
            if f["content_hash"] == h:
                f["last_used_step"] = step
                return f
        f = {"fact_id": f"F{len(self.facts) + 1:03d}", "session_id": self.session_id, "content_hash": h, "category": category, "importance": importance,
             "source": source, "created_at": utc(), "created_step": step, "last_used_at": None, "last_used_step": step, "must_retain": must_retain,
             "method": method, "uncertainty": uncertainty, "text": text}
        self.facts.append(f)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({k: v for k, v in f.items() if k != "text"}, ensure_ascii=False) + "\n")   # ledger em disco sem o conteúdo
        return f

    def pinned(self) -> list[dict]:
        return [f for f in self.facts if f["must_retain"]]

    def render(self) -> str:
        if not self.pinned():
            return ""
        lines = [f"- [step {f['created_step']}] {f['text']}" for f in self.pinned()]
        return "CRITICAL FACTS (most recent last; a later update replaces an earlier value):\n" + "\n".join(lines)

    def mark_used(self, step: int) -> None:
        for f in self.pinned():
            f["last_used_step"], f["last_used_at"] = step, utc()


def retention_score(required: list[str], prompt: str) -> tuple[float | None, int, int]:
    """(score, disponíveis, exigidos); exigidos = valores-ouro dos fatos perguntados nesta chamada ou acumulados."""
    if not required:
        return None, 0, 0
    ok = sum(1 for v in required if v in prompt)
    return ok / len(required), ok, len(required)
