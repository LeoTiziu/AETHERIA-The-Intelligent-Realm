"""Hook do Claude Code (Stop e SessionEnd): conta os tokens da resposta recém-concluída. Rápido, só biblioteca padrão e NUNCA bloqueia nem falha
(sempre sai com 0 e não imprime nada). Entrada: JSON do hook no stdin (session_id, transcript_path). Saída: nenhuma. Erros vão para telemetry/raw/hook_errors.jsonl."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    try:
        ev = json.loads(sys.stdin.read() or "{}")
        tp = ev.get("transcript_path")
        if not tp or not Path(tp).exists():
            return 0
        from aetheria import agent_usage as AU
        AU.ingest(tp)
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
