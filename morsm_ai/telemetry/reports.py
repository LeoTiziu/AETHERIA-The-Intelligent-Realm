"""Relatórios automáticos (diário/semanal/mensal) em Markdown a partir da telemetria local, separados por origem."""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import aggregate as AG


def _fmt(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.4f}".replace(",", " ")
    return str(v)


def write(store, period: str = "daily", adaptive_state: dict | None = None, static_version: str | None = None) -> Path:
    R = store.query("SELECT * FROM requests")
    ev = store.query("SELECT event_type, COUNT(*) n FROM events GROUP BY event_type")
    lines = [f"# Relatório {period} da telemetria MORSM-AI", "", f"- Gerado (UTC): {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
             f"- Static ativo: {static_version}", f"- Adaptive: {json.dumps({k: (adaptive_state or {}).get(k) for k in ('mode', 'champion', 'cycle_state', 'last_challenger')}, ensure_ascii=False)}",
             "- Origens nunca misturadas: cada bloco abaixo é de uma origem.", "- `_cf` = contrafactual (M0 renderizado, sem segunda chamada ao LLM); custo = null sem tabela de preços.", ""]
    for org, g in (R.groupby("origin") if len(R) else []):
        lines += [f"## Origem `{org}`", "", "| Período | Requisições | Economia cf (%) | Qualidade | Tokens/sucesso | OOD | Fallback | Recovery | Decisão (ms) |", "|---|---|---|---|---|---|---|---|---|"]
        for r in AG.by_period(g, period).itertuples():
            lines.append(f"| {r.period} | {r.total_requests} | {_fmt(r.token_saving_pct_cf)} | {_fmt(r.mean_quality)} | {_fmt(r.tokens_per_success_logical)} | "
                         f"{_fmt(r.ood_rate)} | {_fmt(r.fallback_rate)} | {_fmt(r.recovery_rate)} | {_fmt(r.mean_decision_ms)} |")
        ind = AG.indicators(g)
        ci = AG.grouped_ci(g, "quality_value")
        lines += ["", f"- Distribuição de ações: {json.dumps({k: round(v, 3) for k, v in ind.get('action_distribution', {}).items()})}",
                  f"- Qualidade média {_fmt(ind.get('mean_quality'))} (IC95 bootstrap por família: {ci})", f"- Erro de calibração: {_fmt(ind.get('calibration_error'))}", ""]
    lines += ["## Eventos", "", "| Tipo | n |", "|---|---|"] + [f"| {r.event_type} | {r.n} |" for r in ev.itertuples()]
    p = store.root / "reports" / f"REPORT_{period.upper()}_{time.strftime('%Y%m%d', time.gmtime())}.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
