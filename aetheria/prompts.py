"""PROMPT — skill e instruções para agentes. `install` só escreve onde o usuário mandar (nunca altera ~/.claude sozinho)."""
from __future__ import annotations

import shutil
from pathlib import Path

from .paths import AETH

PROMPTS = AETH / "prompts"
FILES = {"skill": "SKILL.md", "agents": "AGENTS.md", "format": "PROMPT_FORMAT.md"}
CONTEXT_OPEN, CONTEXT_CLOSE = "Context:\n<<<\n", "\n>>>\n"


def show(name: str) -> str:
    return (PROMPTS / FILES[name]).read_text(encoding="utf-8")


def install(target: str, dest: str | Path) -> Path:
    """target: claude (skill → <dest>/aetheria/SKILL.md) | codex (AGENTS.md → <dest>/AGENTS.md, sem sobrescrever)."""
    dest = Path(dest)
    if target == "claude":
        out = dest / "aetheria" / "SKILL.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROMPTS / FILES["skill"], out)
        return out
    if target == "codex":
        out = dest / "AGENTS.md"
        if out.exists():
            out = dest / "AGENTS.aetheria.md"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROMPTS / FILES["agents"], out)
        return out
    raise ValueError("target: claude | codex")


def context_view(user_message: str) -> str | None:
    """Extrai o contexto entregue do envelope validado (para integrações; uso fora do formato validado não é coberto pela evidência)."""
    if not user_message.startswith(CONTEXT_OPEN):
        return None
    rest = user_message[len(CONTEXT_OPEN):]
    i = rest.find(CONTEXT_CLOSE)
    return rest[:i] if i >= 0 else None
