"""Hook do Claude Code: a parte AUTOMÁTICA do AETHERIA. Só biblioteca padrão, sem rede, e NUNCA bloqueia nem falha (sempre sai com 0).

- PostToolUse  : otimiza a saída da ferramenta sem perder informação (aetheria.auto) antes de o modelo ler;
- Stop         : conta os tokens da resposta e mostra o recibo do pedido (chamadas, tokens, contexto, economia, retrabalho);
- SessionEnd   : conta os tokens; se foi um /clear numa conversa grande, guarda o handoff dela;
- SessionStart : depois de compactar, devolve os pedidos do usuário na íntegra (o resumo pode perdê-los); depois de /clear, diz onde está o handoff.

Entrada: JSON do evento no stdin. Erros vão para telemetry/raw/hook_errors.jsonl."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
ICON = {"FULL": "🟢", "PREPARE": "🟡", "SELECTIVE": "🟠", "PRESSURE": "🔴"}
CLEAR_TTL_S = 600
MAX_REINJECT_CHARS = 9000          # contexto adicional de hook é limitado a 10 mil caracteres


def receipt(p: dict) -> str:
    from aetheria.agent_usage import fmt_k
    a = p["auto"]
    s = f"AETHERIA · este pedido: {p['calls']} chamadas · {fmt_k(p['fresh'])} tokens novos · {fmt_k(p['cache_read'])} relidos do cache · {fmt_k(p['output'])} de saída"
    s += f" · contexto {fmt_k(p['context'])} {ICON[p['zone']]}"
    s += f" · automático: −{fmt_k(a['tokens_saved'])} em {a['optimized']} de {a['checked']} saídas" if a["checked"] else ""
    return s + (f" · retrabalho: {p['rework_events']} ({fmt_k(p['rework_tokens'])} tokens)" if p["rework_events"] else " · sem retrabalho")


def requests_text(path: str) -> str:
    """Pedidos do usuário na íntegra, dos mais novos para os mais antigos até o limite, devolvidos em ordem cronológica."""
    from aetheria import horizon as HZ
    out, left = [], MAX_REINJECT_CHARS
    reqs = list(enumerate(HZ.user_requests(Path(path)), 1))
    for i, t in reversed(reqs):
        t = t if len(t) <= 3000 else t[:3000] + f" [… cut; full text in {path}]"
        if len(t) + 20 > left:
            out.append(f"[requests 1–{i} omitted for size; full text in {path}]")
            break
        out.append(f"### Request {i}\n{t}")
        left -= len(t) + 20
    return "[AETHERIA] The conversation was just compacted. The user's requests, verbatim (instructions and constraints still apply):\n\n" + "\n\n".join(reversed(out))


def handle(ev: dict) -> dict | None:
    name, tp = ev.get("hook_event_name"), ev.get("transcript_path")
    if name == "PostToolUse":
        from aetheria import auto
        new = auto.optimize_output(ev)
        return None if new is None else {"hookSpecificOutput": {"hookEventName": name, "updatedToolOutput": new}}
    if name == "SessionStart":
        from aetheria import auto
        marker = auto.STATE.parent / "auto_last_clear.json"
        if ev.get("source") == "compact":
            auto.forget(ev.get("session_id") or "")
            text = requests_text(tp) if tp and Path(tp).exists() else None
        elif ev.get("source") == "clear" and marker.exists():
            m = json.loads(marker.read_text(encoding="utf-8"))
            text = (f"[AETHERIA] The conversation cleared a moment ago was large ({m['context_tokens']} tokens). A handoff with every user request verbatim, repository state and relevant files was "
                    f"saved at {m['file']}. Read it only if the user wants to continue that work.") if m["cwd"] == ev.get("cwd") and time.time() - m["t"] < CLEAR_TTL_S else None
        else:
            text = None
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}} if text else None
    if not tp or not Path(tp).exists():
        return None
    from aetheria import agent_usage as AU
    AU.ingest(tp)
    if name == "Stop":
        from aetheria import activity
        p = activity.last_prompt(Path(tp))
        return {"systemMessage": receipt(p)} if p and p["calls"] else None
    if name == "SessionEnd" and ev.get("reason") == "clear":
        from aetheria import auto
        from aetheria import horizon as HZ
        st = HZ.status(transcript_path=tp)
        if st.get("zone") in ("SELECTIVE", "PRESSURE"):
            r = HZ.handoff(transcript_path=tp, repo=ev.get("cwd"))
            marker = auto.STATE.parent / "auto_last_clear.json"
            marker.write_text(json.dumps({"t": time.time(), "cwd": ev.get("cwd"), "file": r["saved_to"], "context_tokens": st["active_context_tokens"]}), encoding="utf-8")
    return None


def main() -> int:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        out = handle(ev)
        if out:
            sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
    except Exception as e:  # noqa: BLE001
        try:
            from aetheria import agent_usage as AU
            AU.RAW.mkdir(parents=True, exist_ok=True)
            with open(AU.RAW / "hook_errors.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "error": f"{type(e).__name__}: {e}"[:300]}) + "\n")
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
