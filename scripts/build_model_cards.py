"""Gera models/*.md (model cards) e openapi.json a partir do catálogo e dos relatórios dos experimentos. Nenhum número é digitado."""
import hashlib
import json
import sys
from pathlib import Path

AETH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AETH))
from aetheria import models as MD  # noqa: E402
from aetheria.openapi import spec  # noqa: E402
from aetheria.paths import ENGINE_ROOT  # noqa: E402

P11 = ENGINE_ROOT / "runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib"
(AETH / "models").mkdir(exist_ok=True)


def f(v, nd=3):
    return "—" if v is None else (f"{v:.{nd}f}".replace(".", ",") if isinstance(v, float) else str(v))


LABEL = {"sessions": "sessões", "quality": "qualidade (acerto por chamada)", "quality_full_history": "qualidade do histórico integral (truncado pelo runtime)",
         "quality_safe_window": "qualidade do melhor baseline (histórico integral cortado no teto)", "delta_vs_safe": "Δ vs melhor baseline (pareado por sessão)",
         "delta_vs_safe_ci95": "IC95 do Δ", "economy_tokens_vs_full_physical": "economia de tokens vs histórico integral (físico)",
         "economy_tokens_vs_safe": "economia de tokens vs melhor baseline", "fact_accuracy": "acerto em fatos críticos", "max_session_tokens": "maior sessão (tokens acumulados)",
         "max_context_per_call": "maior contexto numa chamada", "pairs_total": "pares no piloto", "pairs_with_handoff": "pares em que houve troca de sessão",
         "quality_A": "qualidade, Claude Code nativo", "quality_B": "qualidade, com handoff", "pairs_with_quality_difference": "pares com diferença de qualidade",
         "provider_tokens_ratio": "tokens do provedor B/A", "provider_tokens_ratio_range": "faixa por par", "cache_read_ratio": "cache_read B/A",
         "list_cost_ratio": "custo a preço de tabela B/A", "noise_cost_ratio_mean_sd": "ruído do custo B/A em pares sem troca (média, DP)", "verdict": "veredito"}


def fv(v):
    if isinstance(v, list):
        return " a ".join(f(x) for x in v) if len(v) == 2 else str(v)
    return f(v)


for c in MD.list_models():
    if c["kind"] == "session":   # contextos grandes: evidência exploratória com campos próprios
        L = [f"# Model card — `{c['id']}`", "", f"- Tipo: **modelo de sessão (contextos grandes)** · política **{c['policy']}**", f"- Status: **{c['status']}** · Reino: {c['realm']}",
             f"- {c['summary']}", f"- Como usar: {c['use']}", f"- Escopo da evidência: {c['scope']}", "", "## Evidência (exploratória; números lidos dos relatórios)", ""]
        for e in c["evidence"]:
            L += [f"### {e['study']} ({e['type']})", "", "| Medida | Valor |", "|---|---|"]
            L += [f"| {LABEL.get(k, k)} | {(f'média {f(v[0])}; DP {f(v[1])}' if k.endswith('_mean_sd') else fv(v))} |" for k, v in e.items() if k not in ("study", "type")]
            L.append("")
        L += ["## Notas", "", "- Nenhum destes resultados é confirmatório; não inferioridade de qualidade não foi demonstrada.",
              "- Economia de tokens não é economia de custo: no Claude Code quase todo o tráfego é cache_read, o item mais barato."] + [f"- {n}" for n in c["notes"]]
        (AETH / "models" / f"{c['id']}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
        continue
    L = [f"# Model card — `{c['id']}`", "", f"- Política do motor: **{c['policy']}**", f"- Status: **{c['status']}** · Reino: {c.get('realm', '—')}", f"- {c['summary']}",
         f"- Artefato congelado: `runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib` (SHA256 `{hashlib.sha256(P11.read_bytes()).hexdigest()}`)" if c["policy"] in ("P11", "P11G") else "- Sem modelo aprendido (regra fixa).",
         f"- Escopo da evidência: {c['scope']}", "", "## Evidência", "",
         "| Estudo | Tipo | Famílias | Qualidade | Δ vs passthrough | LCB Δ | Economia | LCB economia | Pior arquétipo | Veredito |", "|---|---|---|---|---|---|---|---|---|---|"]
    for e in c["evidence"]:
        L.append(f"| {e['study']} | {e['type']} | {e.get('families', '—')} | {f(e.get('quality'))} | {f(e.get('delta_vs_passthrough'))} | {f(e.get('delta_lcb95', e.get('delta_lcb99')))} | "
                 f"{f(e.get('economy', e.get('economy_physical')))} | {f(e.get('economy_lcb95', e.get('economy_lcb99')))} | {e.get('worst_archetype', '—')} | {e.get('verdict', '—')} |")
    L += ["", "Economia = 1 − tokens(modelo)/tokens(contexto completo), média por família; nos confirmatórios, T = entrada lógica + saída real.",
          "LCB99 nos estudos DEV (Bonferroni); LCB95 nos confirmatórios.", "", "## Notas", ""] + [f"- {n}" for n in c["notes"]]
    (AETH / "models" / f"{c['id']}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
(AETH / "models" / "catalog.json").write_text(json.dumps(MD.list_models(), indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
(AETH / "openapi.json").write_text(json.dumps(spec(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("ok", len(MD.CATALOG))
