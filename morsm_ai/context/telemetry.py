"""Telemetria permanente local (SQLite, append-only por convenção e por gatilho: UPDATE/DELETE proibidos).

Tabelas: runs, tasks, contexts, compressions, recoveries, predictions, outcomes, resources, policies.
Compatível com o ciclo futuro runtime → telemetria → drift → novo DOE (o Adaptive nunca atualiza política sem validação).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

TEL_SCHEMA = "morsm_ai.telemetry.v1"
TABLES = {
    "runs": "run_id TEXT, utc TEXT, phase TEXT, model TEXT, backend TEXT, digest TEXT, num_ctx INTEGER, freeze_sha256 TEXT, notes TEXT",
    "tasks": "run_id TEXT, task_id TEXT, family_id TEXT, archetype TEXT, difficulty TEXT, size_tier TEXT, split TEXT, question_sha256 TEXT",
    "contexts": "run_id TEXT, context_id TEXT, task_id TEXT, content_type TEXT, bytes INTEGER, tokens INTEGER, sha256 TEXT",
    "compressions": "run_id TEXT, attempt_id TEXT, context_id TEXT, policy TEXT, level TEXT, version TEXT, params TEXT, tokens_original INTEGER, tokens_compressed INTEGER, "
                    "compression_ratio REAL, verified_lossless INTEGER",
    "recoveries": "run_id TEXT, attempt_id TEXT, context_id TEXT, triggered INTEGER, missing_ids TEXT, n_chunks INTEGER, tokens_recovered INTEGER, ranks TEXT, latency_s REAL",
    "predictions": "run_id TEXT, attempt_id TEXT, model_name TEXT, predicted TEXT, notes TEXT",
    "outcomes": "run_id TEXT, attempt_id TEXT, task_id TEXT, policy TEXT, system_level TEXT, seed INTEGER, quality INTEGER, failure_mode TEXT, t_in INTEGER, t_out INTEGER, "
                "t_recovery INTEGER, t_total INTEGER, latency_s REAL, prefill_s REAL, decode_s REAL, truncated INTEGER, prompt_sha256 TEXT",
    "resources": "run_id TEXT, utc TEXT, attempt_id TEXT, gpu_mem TEXT, size_vram INTEGER, size_total INTEGER, load_s REAL, wall_s REAL",
    "policies": "run_id TEXT, policy TEXT, definition TEXT, frozen_sha256 TEXT",
}


class Telemetry:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.path)
        for t, cols in TABLES.items():
            self.con.execute(f"CREATE TABLE IF NOT EXISTS {t} ({cols})")
            for op in ("UPDATE", "DELETE"):
                self.con.execute(f"CREATE TRIGGER IF NOT EXISTS no_{op.lower()}_{t} BEFORE {op} ON {t} BEGIN SELECT RAISE(ABORT, 'telemetria append-only'); END")
        self.con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT, v TEXT)")
        if not self.con.execute("SELECT 1 FROM meta WHERE k='schema'").fetchone():
            self.con.execute("INSERT INTO meta VALUES ('schema', ?)", (TEL_SCHEMA,))
        self.con.commit()

    def add(self, table: str, **row) -> None:
        cols = [c.split()[0] for c in TABLES[table].split(", ")]
        vals = [json.dumps(row[c], ensure_ascii=False) if isinstance(row.get(c), (dict, list)) else row.get(c) for c in cols]
        self.con.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", vals)
        self.con.commit()

    def count(self, table: str) -> int:
        return int(self.con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])

    def close(self) -> None:
        self.con.close()
