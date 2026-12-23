"""Leitura do transcript do Claude Code (~/.claude/projects/<cwd>/<session>.jsonl): chamadas, ferramentas, retrabalho.

Uma mensagem do assistente aparece em várias linhas (um bloco de conteúdo por linha) com o mesmo message.id e o mesmo usage:
deduplicação por id (vale o maior output). Tokens de conteúdo de ferramenta: ESTIMADOS por caracteres/4 (sem tokenizador do Claude).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from morsm_ai.claude_horizon.usage import normalize

PROJECTS = Path.home() / ".claude" / "projects"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def find(session_id: str, root: Path = PROJECTS) -> Path | None:
    hits = sorted(root.glob(f"*/{session_id}.jsonl"))
    return hits[0] if hits else None


def _text(c) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)
    return ""


def parse(path: Path) -> dict:
    calls, order, tool_uses, results, prompts = {}, [], {}, [], []
    compactions = 0
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        if o.get("type") == "system" and o.get("subtype") == "compact_boundary" or o.get("isCompactSummary"):
            compactions += 1
        m = o.get("message") or {}
        if o.get("isSidechain"):
            continue
        if o.get("type") == "assistant" and isinstance(m.get("usage"), dict) and m.get("id"):
            mid = m["id"]
            if mid not in calls:
                order.append(mid)
                calls[mid] = {"msg_id": mid, "ts": o.get("timestamp"), "model": m.get("model"), "tools": [], **normalize(m["usage"])}
            else:
                u = normalize(m["usage"])
                if isinstance(u["output_tokens"], int) and isinstance(calls[mid]["output_tokens"], int):
                    calls[mid]["output_tokens"] = max(calls[mid]["output_tokens"], u["output_tokens"])
            for b in m.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    tool_uses[b.get("id")] = {"name": b.get("name"), "input": b.get("input") or {}, "call": mid, "idx": len(tool_uses)}
                    calls[mid]["tools"].append(b.get("name"))
        elif o.get("type") == "user":
            c = m.get("content")
            if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                for b in c:
                    if isinstance(b, dict) and b.get("type") == "tool_result":
                        t = _text(b.get("content"))
                        results.append({"tool_use_id": b.get("tool_use_id"), "is_error": bool(b.get("is_error")), "chars": len(t),
                                        "sha": hashlib.sha256(t.encode("utf-8", "ignore")).hexdigest()})
            elif (isinstance(c, str) and c.strip()) or isinstance(c, list):
                txt = _text(c)
                if txt.strip():
                    prompts.append(txt)
    cl = [calls[i] for i in order]
    for i, c in enumerate(cl):
        c["call_index"] = i
    return {"calls": cl, "tool_uses": tool_uses, "results": results, "user_prompts": prompts, "compactions": compactions}


def files_read(parsed: dict) -> list[str]:
    seen = []
    for tu in sorted(parsed["tool_uses"].values(), key=lambda x: x["idx"]):
        p = tu["input"].get("file_path")
        if tu["name"] == "Read" and p and p not in seen:
            seen.append(p)
    return seen


def rework(parsed_sessions: list[dict]) -> dict:
    """Retrabalho em uma trajetória (lista de sessões em ordem; o B pode ter várias depois de trocas de sessão).
    - reread_unchanged: Read de arquivo já lido, com o mesmo conteúdo devolvido, sem edição do arquivo no intervalo (na mesma sessão);
    - reread_after_rollover: o mesmo, mas a leitura anterior foi numa sessão ANTERIOR (custo da troca de sessão do B);
    - rerun_same: Bash idêntico com saída idêntica, sem nenhuma edição no intervalo;
    - repeat_failed: mesma ferramenta + mesma entrada que já tinha falhado.
    Tokens = caracteres do resultado / 4 (ESTIMATED_CHARS4)."""
    ev = {"reread_unchanged": 0, "reread_after_rollover": 0, "rerun_same": 0, "repeat_failed": 0}
    tok = dict.fromkeys(ev, 0)
    last_read, last_bash, failed = {}, {}, set()
    edits_seq = 0
    edited_at: dict[str, int] = {}
    total_tools = 0
    for si, ps in enumerate(parsed_sessions):
        res = {r["tool_use_id"]: r for r in ps["results"]}
        for tid, tu in sorted(ps["tool_uses"].items(), key=lambda kv: kv[1]["idx"]):
            total_tools += 1
            r = res.get(tid) or {}
            name, inp = tu["name"], tu["input"]
            key = (name, json.dumps(inp, sort_keys=True, default=str))
            if key in failed:
                ev["repeat_failed"] += 1
                tok["repeat_failed"] += r.get("chars", 0) // 4
            if r.get("is_error"):
                failed.add(key)
            if name in EDIT_TOOLS:
                edits_seq += 1
                edited_at[inp.get("file_path")] = edits_seq
            elif name == "Read" and inp.get("file_path"):
                p = inp["file_path"]
                prev = last_read.get(p)
                if prev and prev["sha"] == r.get("sha") and edited_at.get(p, 0) <= prev["edit_seq"]:
                    k = "reread_unchanged" if prev["session"] == si else "reread_after_rollover"
                    ev[k] += 1
                    tok[k] += r.get("chars", 0) // 4
                last_read[p] = {"sha": r.get("sha"), "edit_seq": edits_seq, "session": si}
            elif name == "Bash":
                c = inp.get("command")
                prev = last_bash.get(c)
                if prev and prev["sha"] == r.get("sha") and prev["edit_seq"] == edits_seq:
                    ev["rerun_same"] += 1
                    tok["rerun_same"] += r.get("chars", 0) // 4
                last_bash[c] = {"sha": r.get("sha"), "edit_seq": edits_seq}
    n = sum(ev.values())
    return {"events": ev, "tokens_estimated_chars4": tok, "rework_events": n, "rework_tokens": sum(tok.values()), "rework_tool_calls": n,
            "total_tool_calls": total_tools, "rework_ratio": n / total_tools if total_tools else None}
