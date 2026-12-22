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


for c in MD.list_models():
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
