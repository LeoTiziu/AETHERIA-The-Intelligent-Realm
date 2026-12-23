"""Telemetria de sessão: um evento JSONL por chamada (`session_events.jsonl`), decisões de contexto em `context_actions.jsonl`
e resumo tabular (`session_summary.csv`). Strings passam pela redação de segredos do projeto antes de qualquer gravação."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from morsm_ai.telemetry import redact as RD

REQUIRED_FIELDS = ("run_id", "session_id", "task_id", "call_id", "timestamp", "provider", "model", "model_version", "agent", "task_family", "task_type",
                   "repo_id_anonymized", "repo_size", "files_read", "files_modified", "tool_calls", "tests_run", "tests_passed", "tests_failed",
                   "input_tokens", "output_tokens", "cached_input_tokens", "context_tokens_current", "context_tokens_peak", "session_tokens_cumulative",
                   "latency_ms", "estimated_cost", "context_action", "compression_ratio", "dedup_ratio", "retrieval_count", "retrieval_tokens",
                   "summary_tokens", "checkpoint_count", "retry_count", "error_count", "task_success", "quality_score", "retention_score",
                   "information_efficiency")


class SessionTelemetry:
    def __init__(self, out_dir: Path):
        self.dir = Path(out_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def event(self, row: dict, decisions: list[dict]) -> None:
        missing = [k for k in REQUIRED_FIELDS if k not in row]
        if missing:
            raise KeyError(f"telemetria incompleta: {missing}")
        with open(self.dir / "session_events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(RD.scrub(row), ensure_ascii=False, default=str) + "\n")
        with open(self.dir / "context_actions.jsonl", "a", encoding="utf-8") as f:
            for d in decisions:
                f.write(json.dumps(RD.scrub({"call_id": row["call_id"], "arm": row["arm"], **d}), ensure_ascii=False, default=str) + "\n")

    def summary(self, summaries: list[dict]) -> Path:
        p = self.dir / "session_summary.csv"
        flat = [{**{k: v for k, v in s.items() if k != "stats"}, **{f"stat_{k}": v for k, v in (s.get("stats") or {}).items()}} for s in summaries]
        keys = sorted({k for r in flat for k in r})
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(flat)
        return p


def load_events(p: Path) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]
