"""Resultados AO VIVO do AETHERIA por agente (Claude Code, Codex, Antigravity, CLI, API), lidos da telemetria local (somente leitura, rápido).
O agente de cada requisição vem do run_id (`mcp:<cliente>`, `cli`, `api`). Economia = tokens do contexto completo (contrafactual) − tokens enviados.
Qualidade só de rótulos observados (aetheria_feedback / aeth feedback)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .paths import ENGINE_ROOT

DB = ENGINE_ROOT / "telemetry" / "db" / "morsm_telemetry.sqlite"
CLIENTS = (("claude", "claude-code"), ("codex", "codex"), ("antigravity", "antigravity"), ("gemini", "antigravity"), ("cursor", "cursor"))


def local_day(ts: str | None = None) -> str:
    """Dia no fuso DESTE computador (a telemetria grava em UTC). Sem argumento: hoje. Em UTC o "hoje" viraria às 21 h de Brasília."""
    d = datetime.now(timezone.utc) if ts is None else datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return d.astimezone().strftime("%Y-%m-%d")


def day_start_utc() -> str:
    """Meia-noite local de hoje em UTC, no formato da telemetria (comparável como texto)."""
    d = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def client_name(raw: str | None) -> str:
    r = (raw or "").lower()
    return next((n for k, n in CLIENTS if k in r), r.replace(" ", "-")[:40] or "mcp")


def _agent(run_id: str | None) -> str:
    r = run_id or ""
    if r.startswith("mcp:"):
        return r.split(":", 2)[1]
    if r in ("cli", "api"):
        return r
    return "outro"


def _rows(db: Path, since: str | None):
    if not Path(db).exists():
        return []
    c = sqlite3.connect(db, timeout=3)
    try:
        c.execute("PRAGMA query_only = 1")
        q = ("SELECT run_id, ts_utc, policy, logical_input_tokens, M0_counterfactual_input_tokens, quality_value, decision_time_ms FROM requests "
             "WHERE origin = 'real_world'" + (" AND ts_utc >= ?" if since else ""))
        return c.execute(q, (since,) if since else ()).fetchall()
    finally:
        c.close()


def summary(db: Path = DB, since: str | None = None) -> dict:
    out: dict = {}
    for run_id, ts, pol, t1, t0, qv, ms in _rows(db, since):
        a = out.setdefault(_agent(run_id), {"requests": 0, "tokens_original_cf": 0, "tokens_sent": 0, "labeled": 0, "correct": 0, "decision_ms": 0.0, "last_utc": None})
        a["requests"] += 1
        if t0 is not None and t1 is not None:
            a["tokens_original_cf"] += int(t0)
            a["tokens_sent"] += int(t1)
        if qv is not None:
            a["labeled"] += 1
            a["correct"] += float(qv)
        a["decision_ms"] += float(ms or 0)
        a["last_utc"] = max(a["last_utc"] or "", ts or "")
    for a in out.values():
        a["tokens_saved_cf"] = a["tokens_original_cf"] - a["tokens_sent"]
        a["saving_pct_cf"] = round(100 * a["tokens_saved_cf"] / a["tokens_original_cf"], 1) if a["tokens_original_cf"] else None
        a["quality_observed"] = round(a["correct"] / a["labeled"], 3) if a["labeled"] else None
        a["mean_decision_ms"] = round(a["decision_ms"] / a["requests"], 1) if a["requests"] else None
        del a["decision_ms"], a["correct"]
    return out


def _total(s: dict) -> dict:
    t = {"requests": sum(a["requests"] for a in s.values()), "tokens_original_cf": sum(a["tokens_original_cf"] for a in s.values()),
         "tokens_sent": sum(a["tokens_sent"] for a in s.values())}
    t["tokens_saved_cf"] = t["tokens_original_cf"] - t["tokens_sent"]
    t["saving_pct_cf"] = round(100 * t["tokens_saved_cf"] / t["tokens_original_cf"], 1) if t["tokens_original_cf"] else None
    return t


def report(db: Path = DB) -> dict:
    s_all, s_today = summary(db), summary(db, day_start_utc())
    return {"today_local": local_day(), "today": {"total": _total(s_today), "by_agent": s_today}, "all_time": {"total": _total(s_all), "by_agent": s_all},
            "note": "economia contrafactual (contexto completo renderizado vs enviado), origem real_world; qualidade só de rótulos observados"}


def fmt_k(n: int) -> str:
    return f"{n / 1000:.1f}k" if abs(n) >= 1000 else str(n)


def _claude() -> str:
    try:
        from . import agent_usage as AU
        s = AU.line()
        return f" │ {s}" if s else ""
    except Exception:  # noqa: BLE001
        return ""


def line(agent: str | None = None, db: Path = DB) -> str:
    r = report(db)
    t = r["today"]["by_agent"].get(agent) if agent else r["today"]["total"]
    tot = r["all_time"]["total"]
    if not tot["requests"]:
        return "🧙 AETHERIA · aguardando o primeiro uso" + _claude()
    d = t or {"requests": 0, "tokens_saved_cf": 0, "saving_pct_cf": None}
    pct = f"−{d['saving_pct_cf']:.0f}%" if d.get("saving_pct_cf") is not None else "—"
    base = (f"🧙 AETHERIA · hoje {d['requests']} req · {pct} tokens · {fmt_k(d['tokens_saved_cf'])} salvos"
            f" │ total {fmt_k(tot['tokens_saved_cf'])} salvos ({tot['requests']} req)")
    return base + _claude()
