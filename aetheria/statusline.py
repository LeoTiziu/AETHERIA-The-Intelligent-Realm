"""Status line do Claude Code: mostra ao vivo a economia do AETHERIA (lê só a telemetria local; nunca chama LLM nem rede).
Configurado em ~/.claude/settings.json → statusLine.command. Recebe o JSON da sessão no stdin; usa só `transcript_path` para mostrar o
contexto ativo e a zona do B_HYBRID (aelyn-hybrid-1). Lê apenas o começo e o fim do transcript; nunca falha."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    sess = {}
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        sess = json.loads(raw) if raw.strip() else {}
    except Exception:  # noqa: BLE001
        sess = {}
    try:
        try:
            from aetheria import agent_usage as AU
            AU.collect_all(min_interval=15)   # Codex/Antigravity: incremental e limitado a 1 varredura por 15 s
        except Exception:  # noqa: BLE001
            pass
        from aetheria.live import line
        out = line()
        try:
            if sess.get("transcript_path"):
                from aetheria.horizon import status
                st = status(transcript_path=sess["transcript_path"])
                if st.get("ok"):
                    icon = {"FULL": "🟢", "PREPARE": "🟡", "SELECTIVE": "🟠", "PRESSURE": "🔴"}[st["zone"]]
                    out += f" · ctx {st['active_context_tokens'] / 1000:.0f}k {icon} {st['zone']}" + (" → aeth handoff" if st["zone"] in ("SELECTIVE", "PRESSURE") else "")
        except Exception:  # noqa: BLE001  zona é opcional; a linha principal nunca some
            pass
    except Exception as e:  # noqa: BLE001  status line nunca pode quebrar o Claude Code
        out = f"🧙 AETHERIA · telemetria indisponível ({type(e).__name__})"
    sys.stdout.reconfigure(encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
