"""Armazenamento local da telemetria.

- JSONL diário (raw/events_YYYYMMDD.jsonl) = trilha imutável, append-only (fonte de verdade);
- SQLite (db/morsm_telemetry.sqlite) = visão operacional, reconstruível a partir do JSONL (`rebuild_db`);
- Parquet/CSV (parquet/) = exportação para análise.
Falha de telemetria NUNCA derruba a chamada principal: erros vão para raw/telemetry_errors.jsonl.
"""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import redact as RD
from . import schema as S

REQ_COLS = ["request_id", "ts_utc", "run_id", "origin", "project_hash", "session_hash", "provider", "model", "static_version", "adaptive_version", "policy", "kind", "size_bucket",
            "archetype", "family_id", "case_id", "confirmatory", "train_eligible", "selected_action", "selection_reason", "fallback_used", "fallback_type", "ood_flag", "ood_zone",
            "mahalanobis", "ood_threshold", "p_selected", "n_feasible", "recovery_enabled", "recovery_tokens_logical", "context_tokens_original_logical", "context_delivered_logical",
            "logical_input_tokens", "M0_counterfactual_input_tokens", "M0_counterfactual_total_tokens_est", "tokens_saved_absolute_cf", "tokens_saved_relative_cf",
            "context_reduction_absolute", "context_reduction_relative", "decision_time_ms", "feature_time_ms", "ood_time_ms", "prediction_time_ms", "compression_time_ms",
            "total_pipeline_ms", "llm_status", "provider_input_tokens", "provider_output_tokens", "provider_total_tokens", "physical_input_tokens", "physical_output_tokens",
            "physical_total_tokens", "logical_output_tokens", "logical_total_tokens", "llm_prefill_ms", "llm_generation_ms", "llm_total_ms", "tokens_per_second",
            "quality_value", "quality_source", "label_reliable", "shadow_challenger", "shadow_action", "shadow_agrees", "prompt_sha256"]
CAND_COLS = ["request_id", "action_id", "predicted_quality", "predicted_uncertainty", "predicted_delta_vs_M0", "quality_lcb", "delta_lcb", "predicted_tokens",
             "exact_logical_tokens", "feasible_quality", "feasible_noninferiority", "feasible_cost", "rejection_reason", "selected"]
MAP = {  # evento → campos do payload que vão para a tabela requests
    "request_received": ["context_tokens_original_logical", "case_id", "family_id", "archetype", "confirmatory", "train_eligible"],
    "routing_completed": ["kind", "size_bucket"],
    "ood_scored": {"mahalanobis_distance": "mahalanobis", "threshold": "ood_threshold", "ood_flag": "ood_flag", "ood_zone": "ood_zone", "ood_time_ms": "ood_time_ms"},
    "features_extracted": ["feature_time_ms"],
    "candidate_actions_evaluated": ["n_feasible", "prediction_time_ms", "compression_time_ms"],
    "action_selected": ["selected_action", "selection_reason", "fallback_used", "fallback_type", "recovery_enabled", "recovery_tokens_logical", "logical_input_tokens",
                        "M0_counterfactual_input_tokens", "M0_counterfactual_total_tokens_est", "tokens_saved_absolute_cf", "tokens_saved_relative_cf", "context_reduction_absolute",
                        "context_reduction_relative", "decision_time_ms", "p_selected", "prompt_sha256", "total_pipeline_ms"],
    "compression_completed": {"T_context_delivered": "context_delivered_logical"},
    "llm_completed": {"status": "llm_status", **{k: k for k in ("provider_input_tokens", "provider_output_tokens", "provider_total_tokens", "physical_input_tokens", "physical_output_tokens",
                                                                 "physical_total_tokens", "logical_output_tokens", "logical_total_tokens", "llm_prefill_ms", "llm_generation_ms", "llm_total_ms",
                                                                 "tokens_per_second")}},
    "quality_observed": ["quality_value", "quality_source", "label_reliable"],
    "shadow_decision": {"challenger": "shadow_challenger", "action": "shadow_action", "agrees_with_champion": "shadow_agrees"},
}


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class TelemetryStore:
    def __init__(self, root: str | Path, cfg: dict | None = None, strict: bool = False):
        self.root = Path(root)
        self.cfg = cfg or {}
        self.strict = strict
        for d in ("raw", "db", "parquet", "reports", "snapshots", "registry"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "db" / "morsm_telemetry.sqlite"
        self._lock = threading.Lock()
        self._salt = self._load_salt()
        self.enabled = self.cfg.get("enabled", True)
        try:
            self._init_db()
        except Exception as e:  # noqa: BLE001
            self._err("init_db", e)

    # ------------------------------------------------------------ pseudônimos
    def _load_salt(self) -> bytes:
        p = self.root / "registry" / "local_salt.key"
        if not p.exists():
            p.write_text(secrets.token_hex(32), encoding="utf-8")
        return bytes.fromhex(p.read_text(encoding="utf-8").strip())

    def pseudo(self, value: str | None) -> str | None:
        if value is None:
            return None
        return hmac.new(self._salt, str(value).encode(), hashlib.sha256).hexdigest()

    # ------------------------------------------------------------ banco
    def _conn(self):
        c = sqlite3.connect(self.db_path, timeout=1.0)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @contextlib.contextmanager
    def _tx(self):
        c = self._conn()
        try:
            yield c
            c.commit()
        finally:
            c.close()

    def _init_db(self):
        with self._tx() as c:
            c.execute("CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, event_type TEXT, request_id TEXT, run_id TEXT, ts_utc TEXT, origin TEXT, "
                      "static_version TEXT, policy TEXT, model TEXT, payload_json TEXT, envelope_json TEXT)")
            c.execute(f"CREATE TABLE IF NOT EXISTS requests ({', '.join(c_ + (' TEXT PRIMARY KEY' if c_ == 'request_id' else '') for c_ in REQ_COLS)})")
            c.execute(f"CREATE TABLE IF NOT EXISTS candidates ({', '.join(CAND_COLS)}, PRIMARY KEY (request_id, action_id))")
            c.execute("CREATE TABLE IF NOT EXISTS features (request_id TEXT PRIMARY KEY, feature_schema_version TEXT, features_json TEXT)")
            c.execute("CREATE INDEX IF NOT EXISTS ix_events_req ON events(request_id)")
            c.execute("CREATE INDEX IF NOT EXISTS ix_req_ts ON requests(ts_utc)")

    def _err(self, where: str, e: Exception, extra: dict | None = None):
        try:
            with open(self.root / "raw" / "telemetry_errors.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts_utc": utc(), "where": where, "error": f"{type(e).__name__}: {e}"[:500], **(extra or {})}, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001
            pass
        if self.strict:
            raise e

    # ------------------------------------------------------------ eventos
    def envelope(self, event_type: str, request_id: str, ctx: dict, payload: dict) -> dict:
        ev = {"schema_version": S.SCHEMA_VERSION, "event_id": str(uuid.uuid4()), "event_type": event_type, "request_id": request_id, "run_id": ctx.get("run_id"),
              "ts_utc": utc(), "origin": ctx.get("origin", "synthetic"), "session_hash": ctx.get("session_hash"), "project_hash": ctx.get("project_hash"),
              "provider": ctx.get("provider", "none"), "model": ctx.get("model"), "model_digest": ctx.get("model_digest"), "runtime": ctx.get("runtime"),
              "tokenizer": ctx.get("tokenizer"), "policy": ctx.get("policy"), "static_version": ctx.get("static_version"), "adaptive_version": ctx.get("adaptive_version"),
              "feature_schema_version": ctx.get("feature_schema_version"), "predictor_version": ctx.get("predictor_version"), "ood_version": ctx.get("ood_version"),
              "hardware_profile": ctx.get("hardware_profile"), "payload": payload}
        if self.cfg.get("redact_secrets", True):
            ev["payload"] = RD.scrub(ev["payload"])
        return ev

    def emit(self, event_type: str, request_id: str, ctx: dict, payload: dict) -> dict | None:
        """Grava um evento (JSONL → SQLite). Nunca levanta exceção fora do modo estrito."""
        if not self.enabled:
            return None
        try:
            ev = self.envelope(event_type, request_id, ctx, payload)
            errs = S.validate(ev)
            if errs:
                raise ValueError(f"evento inválido: {errs}")
            line = json.dumps(ev, ensure_ascii=False, default=_json_default)
            with self._lock:
                with open(self.root / "raw" / f"events_{ev['ts_utc'][:10].replace('-', '')}.jsonl", "a", encoding="utf-8") as f:
                    f.write(line + "\n")
        except Exception as e:  # noqa: BLE001
            self._err(f"emit:{event_type}", e, {"request_id": request_id})
            return None
        try:
            with self._lock, self._tx() as c:
                self._project(c, ev)
        except Exception as e:  # noqa: BLE001  (ex.: DB locked) — o JSONL já tem o evento; `rebuild_db` recupera
            self._err(f"sqlite:{event_type}", e, {"event_id": ev["event_id"], "pending_rebuild": True})
        return ev

    def _project(self, c, ev: dict) -> None:
        p = ev["payload"]
        c.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?)", (ev["event_id"], ev["event_type"], ev["request_id"], ev["run_id"], ev["ts_utc"], ev["origin"],
                                                                                 ev["static_version"], ev["policy"], ev["model"], json.dumps(p, ensure_ascii=False, default=_json_default),
                                                                                 json.dumps({k: v for k, v in ev.items() if k != "payload"}, default=_json_default)))
        if ev["request_id"] == "system":
            return
        if ev["event_type"] == "request_received":
            c.execute("INSERT OR IGNORE INTO requests (request_id, ts_utc, run_id, origin, project_hash, session_hash, provider, model, static_version, adaptive_version, policy) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (ev["request_id"], ev["ts_utc"], ev["run_id"], ev["origin"], ev["project_hash"], ev["session_hash"], ev["provider"], ev["model"],
                                                         ev["static_version"], ev["adaptive_version"], ev["policy"]))
        m = MAP.get(ev["event_type"])
        if m:
            pairs = {k: k for k in m} if isinstance(m, list) else m
            vals = {col: _sql(p.get(k)) for k, col in pairs.items() if k in p}
            if vals:
                c.execute(f"UPDATE requests SET {', '.join(f'{k}=?' for k in vals)} WHERE request_id=?", (*vals.values(), ev["request_id"]))
        if ev["event_type"] == "candidate_actions_evaluated":
            for cd in p.get("candidates", []):
                c.execute(f"INSERT OR REPLACE INTO candidates VALUES ({','.join('?' * len(CAND_COLS))})", tuple([ev["request_id"]] + [_sql(cd.get(k)) for k in CAND_COLS[1:]]))
        if ev["event_type"] == "features_extracted":
            c.execute("INSERT OR REPLACE INTO features VALUES (?,?,?)", (ev["request_id"], p.get("feature_schema_version"), json.dumps(p.get("features"), default=_json_default)))
        if ev["event_type"] == "user_feedback" and p.get("quality_value") is not None:
            c.execute("UPDATE requests SET quality_value=?, quality_source='user_feedback', label_reliable=0 WHERE request_id=? AND quality_value IS NULL",
                      (p["quality_value"], ev["request_id"]))

    # ------------------------------------------------------------ manutenção
    def rebuild_db(self) -> dict:
        """Reconstrói o SQLite a partir do JSONL (linhas malformadas são contadas e ignoradas, nunca editadas)."""
        tmp = self.db_path.with_suffix(".rebuild.sqlite")
        if tmp.exists():
            tmp.unlink()
        old, self.db_path = self.db_path, tmp
        self._init_db()
        n = bad = 0
        with self._tx() as c:
            for f in sorted((self.root / "raw").glob("events_*.jsonl")):
                for line in f.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    try:
                        ev = json.loads(line)
                        if S.validate(ev):
                            raise ValueError("inválido")
                        self._project(c, ev)
                        n += 1
                    except Exception:  # noqa: BLE001
                        bad += 1
        self.db_path = old
        for suf in ("", "-wal", "-shm"):
            q = Path(str(old) + suf)
            if q.exists():
                q.unlink()
        tmp.replace(old)
        return {"eventos": n, "linhas_malformadas_ignoradas": bad}

    def query(self, sql: str, params=()):
        import pandas as pd
        with self._tx() as c:
            return pd.read_sql_query(sql, c, params=params)

    def export(self, fmt: str = "parquet") -> dict:
        out = {}
        for t in ("requests", "candidates", "events", "features"):
            df = self.query(f"SELECT * FROM {t}")
            p = self.root / "parquet" / f"{t}.parquet"
            if fmt == "parquet":
                try:
                    df.to_parquet(p, index=False)
                    out[t] = str(p)
                    continue
                except Exception as e:  # noqa: BLE001  pyarrow ausente → CSV
                    self._err("export_parquet", e)
            p = p.with_suffix(".csv")
            df.to_csv(p, index=False)
            out[t] = str(p)
        return out

    def status(self) -> dict:
        raw = sorted((self.root / "raw").glob("events_*.jsonl"))
        n_lines = sum(sum(1 for _ in open(f, encoding="utf-8")) for f in raw)
        try:
            r = self.query("SELECT origin, COUNT(*) n FROM requests GROUP BY origin")
            by = dict(zip(r.origin, r.n.astype(int)))
            ne = int(self.query("SELECT COUNT(*) n FROM events").n.iloc[0])
        except Exception as e:  # noqa: BLE001
            by, ne = {"erro": str(e)}, None
        errs = self.root / "raw" / "telemetry_errors.jsonl"
        return {"root": str(self.root), "db": str(self.db_path), "jsonl_files": len(raw), "jsonl_events": n_lines, "sqlite_events": ne, "requests_by_origin": by,
                "errors_logged": sum(1 for _ in open(errs, encoding="utf-8")) if errs.exists() else 0}


def _sql(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=_json_default)
    if hasattr(v, "item"):
        return v.item()
    return v


def _json_default(o):
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)


def open_store(cfg: dict | None = None, strict: bool = False) -> TelemetryStore:
    from morsm_ai.ops import config as C
    cfg = cfg or C.load()
    t = {**cfg.get("telemetry", {}), **{"redact_secrets": cfg.get("privacy", {}).get("redact_secrets", True)}}
    return TelemetryStore(t["root_path"], t, strict=strict or os.environ.get("MORSM_TELEMETRY_STRICT") == "1")
