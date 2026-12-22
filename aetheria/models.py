"""MODEL — catálogo de modelos do AETHERIA. Cada modelo é uma política congelada do motor MORSM-AI.
Os números de evidência são LIDOS dos relatórios dos experimentos (nunca digitados aqui) e vêm com escopo e tipo (confirmatório ou DEV)."""
from __future__ import annotations

from functools import lru_cache

from .paths import RUNS, jread

SCOPE = "famílias sintéticas de 8 arquétipos; qwen2.5-coder:7b Q4_K_M local (llama3.1:8b em DEV); prompt D1; sem validação em tráfego real"

CATALOG = {
    "merlyn-1": {"policy": "P11", "status": "champion", "realm": "MERLYN — The Intelligence", "summary": "A inteligência: escolhe, por requisição, a compressão estrutural com recovery mais barata que o preditor considera segura; "
                        "OOD → compressão sem perdas; inviável → contexto completo."},
    "aelyn-1": {"policy": "P11G", "status": "robust_challenger", "realm": "AELYN — The Guardian", "summary": "A guardiã: merlyn-1 com fallback ao contexto completo para diffs (git_diff) e contextos mistos; "
                         "mais segura nesses tipos, menos econômica."},
    "forge-1": {"policy": "M1", "status": "baseline", "realm": "FORGE — The Engineer", "summary": "O engenheiro: só compressão sem perdas (L0). Determinístico e sem risco de perda de informação; economia pequena."},
    "passthrough": {"policy": "M0", "status": "baseline", "realm": "The Archives (referência)", "summary": "Contexto completo, sem compressão (referência)."},
}
# nomes do reino, nomes técnicos anteriores (compatibilidade) e atalhos
ALIASES = {"auto": None, "merlyn": "merlyn-1", "aelyn": "aelyn-1", "forge": "forge-1",
           "aetheria-trim-1": "merlyn-1", "aetheria-guard-1": "aelyn-1", "aetheria-lossless-0": "forge-1", "aetheria-passthrough": "passthrough",
           "trim": "merlyn-1", "guard": "aelyn-1", "lossless": "forge-1"}


def _row(rows, key, val):
    return next((r for r in rows if r.get(key) == val), None)


@lru_cache(maxsize=1)
def evidence() -> dict:
    ev = {k: [] for k in CATALOG}
    try:
        c = jread(RUNS / "08B2_CONFIRMATORY/analysis/CONF_RESULT_08B2.json")
        t = c["testes_primarios"]
        ev["merlyn-1"].append({"study": "08B.2-CONF", "type": "confirmatory", "families": c["G"], "quality": t["C1"]["media"], "delta_vs_passthrough": t["C2"]["media"],
                                      "economy": t["C3"]["media"], "verdict": c["estado"]})
    except Exception:  # noqa: BLE001
        pass
    try:
        d = jread(RUNS / "14_CONF_P11G/analysis/CONF_RESULT_14CONF.json")
        for mid, key in (("aelyn-1", "primario_P11G_vs_M0"), ("merlyn-1", "secundario_P11_vs_M0")):
            x = d[key]
            ev[mid].append({"study": "14-CONF", "type": "confirmatory", "families": d["G"], "quality": x["C1_quality"]["est"], "quality_lcb95": x["C1_quality"]["lcb95"],
                            "delta_vs_passthrough": x["C2_ni"]["est"], "delta_lcb95": x["C2_ni"]["lcb95"], "economy": x["C3_economy"]["est"], "economy_lcb95": x["C3_economy"]["lcb95"],
                            "worst_archetype": f"{x['C4_harm']['pior_arquetipo']} {x['C4_harm']['est']:+.3f}",
                            "verdict": (d["estado"] if mid == "aelyn-1" else ("passa C1–C4 (secundário)" if all(v["pass"] for v in x.values()) else "falha C1–C4"))})
        ev["passthrough"].append({"study": "14-CONF", "type": "confirmatory", "families": d["G"], "quality": d["q_M0"], "economy": 0.0})
    except Exception:  # noqa: BLE001
        pass
    try:
        rows = jread(RUNS / "10_ROBUST/analysis/ROBUST_RESULT_10ROB.json")["resumo"]
        for mid, arm in (("merlyn-1", "P11"), ("aelyn-1", "P11G"), ("forge-1", "M1")):
            r = _row(rows, "arm", arm)
            if r:
                ev[mid].append({"study": "10-ROBUST (ruído de contexto)", "type": "dev", "families": 40, "quality": r["E_Q"], "delta_vs_passthrough": r["d"], "economy": r["econ"],
                                "economy_lcb99": r["econ_lcb99"], "verdict": "PASS R1–R4" if r.get("PASS") in (True, "True") else "falha R1–R4"})
    except Exception:  # noqa: BLE001
        pass
    try:
        rows = jread(RUNS / "11_CROSS_LLM/analysis/CROSS_RESULT_11CROSS.json")["resumo"]
        for mid, arm in (("merlyn-1", "P11"), ("aelyn-1", "P11G")):
            r = _row([x for x in rows if x["model"] == "llama3.1:8b"], "arm", arm)
            if r:
                ev[mid].append({"study": "11-CROSS (llama3.1:8b)", "type": "dev", "families": 40, "quality": r["q"], "delta_vs_passthrough": r["d"], "delta_lcb99": r["d_lcb99"],
                                "economy_physical": r["s_fisico"]})
    except Exception:  # noqa: BLE001
        pass
    return ev


def resolve(model: str | None, default_policy: str) -> tuple[str, str]:
    """Retorna (model_id, policy). 'auto'/None = política padrão do Static ativo."""
    if model in (None, "", "auto"):
        mid = next((k for k, v in CATALOG.items() if v["policy"] == default_policy), "merlyn-1")
        return mid, default_policy
    mid = ALIASES.get(model, model)
    if mid not in CATALOG:
        raise KeyError(f"modelo desconhecido: {model}; use um de {list(CATALOG)}")
    return mid, CATALOG[mid]["policy"]


def card(mid: str) -> dict:
    m = CATALOG[mid]
    return {"id": mid, "object": "model", "owned_by": "aetheria-local", **m, "scope": SCOPE, "evidence": evidence().get(mid, []),
            "notes": ["economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real",
                      "nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana"]}


def list_models() -> list[dict]:
    return [card(k) for k in CATALOG]
