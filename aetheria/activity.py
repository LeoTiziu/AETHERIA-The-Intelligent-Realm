"""O que aconteceu em cada PEDIDO e em cada CONVERSA do Claude Code (lido ao vivo dos transcripts locais; nada é gravado).

Por pedido: chamadas ao modelo, ferramentas, tokens novos/cache/saída, contexto na última chamada, retrabalho e otimização automática.
Retrabalho (mesmas regras do 16CRH): reler arquivo que não mudou, repetir comando com a mesma saída sem edição no meio, repetir algo que já falhou.
Um transcript só é relido quando muda.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from . import auto
from . import horizon as HZ

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
_cache: dict[Path, tuple] = {}


def _preview(text: str) -> str:
    from morsm_ai.telemetry.redact import redact
    first = re.sub(r"</?pasted_content[^>]*>", "", redact(text[:2000])[0])
    return " ".join(first.split())[:110]


def parse(path: Path) -> dict:
    st = path.stat()
    key = (st.st_mtime_ns, st.st_size)
    if path in _cache and _cache[path][0] == key:
        return _cache[path][1]
    prompts, cur, calls, tools = [], None, {}, {}
    last_read, last_bash, failed, edited, seq = {}, {}, set(), {}, 0
    floor = model = None
    with open(path, "rb") as f:
        for raw in f:
            try:
                o = json.loads(raw)
            except ValueError:
                continue
            if o.get("isSidechain"):
                continue
            m = o.get("message") or {}
            if o.get("type") == "user":
                req = HZ.request_text(o)
                if req:
                    if cur is not None and not cur["calls"] and not cur["tools"] and cur["text"] == _preview(req):
                        prompts.pop()          # pedido reenviado antes de qualquer resposta: é o mesmo
                    cur = {"ts_utc": o.get("timestamp"), "text": _preview(req), "calls": 0, "tools": 0, "fresh": 0, "cache_read": 0, "output": 0, "context": None,
                           "rework": {"reread": 0, "rerun": 0, "retry_failed": 0}, "rework_tokens": 0}
                    prompts.append(cur)
                    continue
                for b in m.get("content") if isinstance(m.get("content"), list) else []:
                    if not (isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in tools):
                        continue
                    name, inp, k, owner = tools[b["tool_use_id"]]
                    body = json.dumps(b.get("content"), sort_keys=True)
                    sha, kind = hashlib.sha256(body.encode()).digest(), None
                    if k in failed:
                        kind = "retry_failed"
                    if b.get("is_error"):
                        failed.add(k)
                    if name == "Read":
                        fp, prev = inp.get("file_path"), last_read.get(k)
                        if prev and prev[0] == sha and edited.get(fp, 0) <= prev[1]:
                            kind = "reread"
                        last_read[k] = (sha, seq)
                    elif name in ("Bash", "PowerShell"):
                        prev = last_bash.get(k)
                        if prev and prev[0] == sha and prev[1] == seq:
                            kind = kind or "rerun"
                        last_bash[k] = (sha, seq)
                    if kind and owner:
                        owner["rework"][kind] += 1
                        owner["rework_tokens"] += len(body) // 4
            elif o.get("type") == "assistant":
                u, mid = m.get("usage"), m.get("id")
                if cur is not None and isinstance(u, dict) and mid:
                    v = {k: int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
                    act = v["input_tokens"] + v["cache_creation_input_tokens"] + v["cache_read_input_tokens"]
                    if mid not in calls and act:      # mensagens sintéticas (avisos do programa) não são chamadas
                        calls[mid] = v["output_tokens"]
                        cur["calls"] += 1
                        cur["fresh"] += v["input_tokens"] + v["cache_creation_input_tokens"]
                        cur["cache_read"] += v["cache_read_input_tokens"]
                        cur["output"] += v["output_tokens"]
                        cur["context"], model = act, m.get("model")
                        floor = act if floor is None else floor
                    elif mid in calls and v["output_tokens"] > calls[mid]:      # o mesmo id reaparece com a saída final
                        cur["output"] += v["output_tokens"] - calls[mid]
                        calls[mid] = v["output_tokens"]
                for b in m.get("content") if isinstance(m.get("content"), list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        inp = b.get("input") or {}
                        tools[b.get("id")] = (b.get("name"), inp, (b.get("name"), json.dumps(inp, sort_keys=True, default=str)), cur)
                        if cur is not None:
                            cur["tools"] += 1
                        if b.get("name") in EDIT_TOOLS:
                            seq += 1
                            edited[inp.get("file_path")] = seq
    out = {"prompts": prompts, "floor": floor, "model": model}
    _cache[path] = (key, out)
    return out


def _recent(max_age_h: float) -> list[tuple[float, Path]]:
    cut = time.time() - max_age_h * 3600
    out = [(p.stat().st_mtime, p) for p in HZ.PROJECTS.glob("*/*.jsonl") if "AppData-Local" not in p.parent.name]     # sessões em pastas temporárias são testes
    return sorted((x for x in out if x[0] >= cut), key=lambda x: -x[0])


def _with_auto(session: str, prompts: list[dict], ev: list[dict]) -> list[dict]:
    mine = [e for e in ev if e["session"] == session]
    out = []
    for i, p in enumerate(prompts):
        end = prompts[i + 1]["ts_utc"] if i + 1 < len(prompts) else "9"
        out.append({**p, "session": session, "auto": auto.totals([e for e in mine if (p["ts_utc"] or "")[:19] <= e["ts_utc"][:19] < end[:19]]), "rework_events": sum(p["rework"].values())})
    return out


def last_prompt(path: Path) -> dict | None:
    d = parse(path)
    if not d["prompts"]:
        return None
    return {**_with_auto(path.stem[:8], d["prompts"], auto.events())[-1], "zone": HZ.zone((d["prompts"][-1]["context"] or 0) - (d["floor"] or 0))}


def overview(n_prompts: int = 40, max_age_h: float = 48) -> dict:
    """Pedidos mais recentes e conversas abertas ou mexidas nas últimas horas (Claude Code pelo transcript; Codex e Antigravity pela coleta)."""
    ev, prompts, sessions = auto.events(), [], []
    for mt, p in _recent(max_age_h):
        d = parse(p)
        ps = _with_auto(p.stem[:8], d["prompts"], ev)
        prompts += [{**x, "agent": "claude-code", "model": d["model"]} for x in ps]
        used = [x for x in ps if x["calls"]]
        if used:
            ctx = used[-1]["context"]
            sessions.append({"agent": "claude-code", "session": p.stem[:8], "title": ps[0]["text"], "model": d["model"], "requests": len(ps), "calls": sum(x["calls"] for x in ps),
                             "context": ctx, "zone": HZ.zone(ctx - (d["floor"] or 0)), "rework_events": sum(x["rework_events"] for x in ps), "rework_tokens": sum(x["rework_tokens"] for x in ps),
                             "auto_saved": sum(x["auto"]["tokens_saved"] for x in ps), "last_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(mt))})
    from . import agent_usage as AU
    cut, other = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - max_age_h * 3600)), {}
    for r in AU.load():
        if r.get("agent", "claude-code") != "claude-code" and (r.get("ts_utc") or "") >= cut:
            other.setdefault((r["agent"], r.get("session")), []).append(r)
    for (agent, sid), rs in other.items():
        rs.sort(key=lambda r: r["ts_utc"])
        sessions.append({"agent": agent, "session": (sid or "?")[:8], "title": None, "model": rs[-1].get("model"), "requests": None, "calls": len(rs), "context": AU._ctx(rs[-1]) or None,
                         "zone": None, "rework_events": None, "rework_tokens": None, "auto_saved": None, "last_utc": rs[-1]["ts_utc"]})
    prompts.sort(key=lambda x: x["ts_utc"] or "", reverse=True)
    sessions.sort(key=lambda x: x["last_utc"], reverse=True)
    return {"prompts": prompts[:n_prompts], "sessions": sessions, "window_h": max_age_h}
