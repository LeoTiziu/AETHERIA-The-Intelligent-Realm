"""Status line do Claude Code: mostra ao vivo a economia do AETHERIA (lê só a telemetria local; nunca chama LLM nem rede).
Configurado em ~/.claude/settings.json → statusLine.command. Recebe o JSON da sessão no stdin (ignorado) e imprime uma linha."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    try:
        sys.stdin.read() if not sys.stdin.isatty() else None
    except Exception:  # noqa: BLE001
        pass
    try:
        try:
            from aetheria import agent_usage as AU
            AU.collect_all(min_interval=15)   # Codex/Antigravity: incremental e limitado a 1 varredura por 15 s
        except Exception:  # noqa: BLE001
            pass
        from aetheria.live import line
        out = line()
    except Exception as e:  # noqa: BLE001  status line nunca pode quebrar o Claude Code
        out = f"🧙 AETHERIA · telemetria indisponível ({type(e).__name__})"
    sys.stdout.reconfigure(encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
