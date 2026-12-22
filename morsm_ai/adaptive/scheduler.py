"""Agendamento do ciclo Adaptive: decide SE um ciclo é devido (rótulos novos confiáveis e elegíveis desde o último ciclo, ou drift).
Não há daemon: o ciclo é disparado por `morsm adaptive train-challenger` (manual ou pelo Agendador de Tarefas do Windows, se o usuário configurar)."""
from __future__ import annotations


def due(store, state: dict, min_new_labels: int = 200, drift_report: dict | None = None) -> dict:
    last = state.get("last_cycle_utc")
    q = "SELECT COUNT(*) n FROM requests WHERE quality_value IS NOT NULL AND train_eligible = 1 AND label_reliable = 1 AND (confirmatory IS NULL OR confirmatory = 0)"
    n = int(store.query(q + (" AND ts_utc > ?" if last else ""), (last,) if last else ()).n.iloc[0])
    drift = bool(drift_report and drift_report.get("DRIFT"))
    return {"due": n >= min_new_labels or drift, "new_eligible_labels": n, "min_new_labels": min_new_labels, "drift": drift, "last_cycle_utc": last}
