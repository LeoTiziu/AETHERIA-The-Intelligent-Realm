"""Otimização AUTOMÁTICA no Claude Code (hook PostToolUse): toda saída de ferramenta passa por aqui antes de o modelo ler.

Só transformações que não perdem informação (a compressão com perdas da P11 fica fora: em saídas reais ela descarta a linha perguntada):
1. `l0`  — compressão sem perdas do motor (`morsm_ai.context.lossless`), conferida por reconstrução, mais remoção de códigos de cor ANSI;
2. `dup` — o MESMO comando devolveu a MESMA saída já mostrada nesta conversa: vira um aviso curto. A memória do que já foi mostrado é
           por conversa (e por subagente) e zera quando a conversa é compactada, porque aí o texto original deixou o contexto.
Read/Edit/Write ficam intactos: o Claude precisa do texto exato do arquivo para editar. Grava só números (tokens ≈ caracteres/4).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .horizon import utc
from .paths import ENGINE_ROOT

RAW = ENGINE_ROOT / "telemetry" / "raw"
STATE = ENGINE_ROOT / "telemetry" / "registry" / "auto_state"
EXACT_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "NotebookRead"}
MIN_TOKENS = 100          # abaixo disso não há o que ganhar
MIN_GAIN = 20
MAX_DUP_CHARS = 25_000    # saídas maiores o próprio Claude Code grava em arquivo: o modelo pode não ter visto o texto inteiro
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def _map_text(resp, fn):
    """Aplica `fn` aos campos de texto da resposta, preservando o formato que cada ferramenta exige."""
    if isinstance(resp, str):
        return fn(resp)
    if isinstance(resp, list):
        return [{**b, "text": fn(b["text"])} if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str) else b for b in resp]
    if isinstance(resp, dict):
        for k in ("stdout", "content", "result"):
            if isinstance(resp.get(k), str):
                return {**resp, k: fn(resp[k])}
        if isinstance(resp.get("content"), list):
            return {**resp, "content": _map_text(resp["content"], fn)}
    return resp


def _text(resp) -> str:
    parts: list[str] = []
    _map_text(resp, lambda s: parts.append(s) or s)
    return "\n".join(parts)


def _l0(s: str) -> str:
    from morsm_ai.context import lossless
    clean = ANSI.sub("", s)
    comp, meta = lossless.compress(clean)
    return comp if lossless.verify(clean, comp, meta) and len(comp) < len(s) else s


def _state_file(session: str, agent: str | None) -> Path:
    return STATE / (hashlib.sha256((session + "|" + (agent or "")).encode()).hexdigest()[:24] + ".json")


def forget(session: str) -> None:
    """A conversa foi compactada: o que já tinha sido mostrado saiu do contexto."""
    _state_file(session, None).unlink(missing_ok=True)


def optimize_output(ev: dict):
    """Evento PostToolUse → nova saída (mesmo formato) ou None quando nada muda. Sempre registra a verificação."""
    tool, resp = ev.get("tool_name") or "", ev.get("tool_response")
    if tool in EXACT_TOOLS or tool.startswith("mcp__aetheria__"):
        return None
    text = _text(resp)
    before = len(text) // 4
    if before < MIN_TOKENS:
        return None
    session, how, new = ev.get("session_id") or "", "none", None
    sf = _state_file(session, ev.get("agent_id"))
    try:
        seen = json.loads(sf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    h = hashlib.sha256(json.dumps([tool, ev.get("tool_input"), text], sort_keys=True, default=str).encode("utf-8", "ignore")).hexdigest()[:32]
    if h in seen and len(text) <= MAX_DUP_CHARS:
        note = f"[AETHERIA: same command, same output as already shown above in this conversation ({seen[h]} UTC). Nothing changed.]"
        done = []
        new, how = _map_text(resp, lambda s: "" if done else (done.append(1) or note)), "dup"
    else:
        new = _map_text(resp, _l0)
        if before - len(_text(new)) // 4 >= MIN_GAIN:
            how = "l0"
        else:
            new = None
        seen[h] = utc()[11:19]
        STATE.mkdir(parents=True, exist_ok=True)
        sf.write_text(json.dumps(seen), encoding="utf-8")
    ts = utc()
    RAW.mkdir(parents=True, exist_ok=True)
    with open(RAW / f"auto_{ts[:10].replace('-', '')}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts_utc": ts, "session": session[:8], "tool": tool.split("__")[0] if tool.startswith("mcp__") else tool, "how": how,
                            "before": before, "after": before if new is None else len(_text(new)) // 4}) + "\n")
    return new


def events() -> list[dict]:
    out = []
    for p in sorted(RAW.glob("auto_*.jsonl")):
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


def totals(rows: list[dict]) -> dict:
    b, a = sum(r["before"] for r in rows), sum(r["after"] for r in rows)
    return {"checked": len(rows), "optimized": sum(r["how"] != "none" for r in rows), "repeated": sum(r["how"] == "dup" for r in rows), "tokens_before": b,
            "tokens_saved": b - a, "saving_pct": round(100 * (b - a) / b, 1) if b else None}


def summary() -> dict:
    from .live import day_start_utc
    ev, start = events(), day_start_utc()
    return {"today": totals([r for r in ev if r["ts_utc"] >= start]), "all_time": totals(ev), "note": "tokens estimados (caracteres/4); sem perda de informação"}
