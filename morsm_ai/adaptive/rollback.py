"""Rollback do Static (ponteiro ACTIVE.json, com verificação de hashes do alvo) e do registro Adaptive (dry-run por padrão)."""
from __future__ import annotations


def static_rollback(versions, to: str, reason: str, dry_run: bool = True, emit=None) -> dict:
    res = versions.switch(to, reason, dry_run=dry_run, kind="rollback")
    if emit:
        emit("rollback_event", "system", {"origin": "replay"}, {"from": res["from"], "to": to, "dry_run": dry_run, "ok": res["ok"]})
        if res["ok"] and not dry_run:
            emit("version_changed", "system", {"origin": "replay"}, {"from": res["from"], "to": to, "reason": reason})
    return res
