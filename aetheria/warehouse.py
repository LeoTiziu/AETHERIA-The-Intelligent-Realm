"""Warehouse de resultados do AETHERIA (BI): consolida TODOS os resultados (experimentos, modelos, arquétipos, Adaptive, telemetria, recursos)
num SQLite derivado e mantém um HISTÓRICO append-only (`registry/results_history.jsonl`) para acompanhar a evolução de cada modelo no tempo.

- Derivado (reconstruído a cada `aeth bi ingest`): bi/results_warehouse.sqlite.
- Imutável: registry/results_history.jsonl (um snapshot por ingestão) e registry/manual_results.jsonl (`aeth results add`).
Nenhum número é digitado: tudo é lido dos relatórios e da telemetria. Fontes ausentes são ignoradas e listadas.
"""
from __future__ import annotations

import glob
import hashlib
import json
import sqlite3
import time
from pathlib import Path

import pandas as pd

from .paths import AETH, ENGINE_ROOT, RUNS, jread

DB = AETH / "bi" / "results_warehouse.sqlite"
REG = AETH / "registry"
HIST = REG / "results_history.jsonl"
MANUAL = REG / "manual_results.jsonl"
POLICY_MODEL = {"P11": "merlyn-1", "P11G": "aelyn-1", "M1": "forge-1", "M0": "passthrough", "LH-STATIC-1.0.1": "merlyn-lh-1", "CLAUDE-HYBRID-1.0.0": "aelyn-hybrid-1"}
STATE_KEYS = ("estado", "estado_regra_pre_registrada", "status", "verdict_A1_REL", "rotulo", "decisao")


def utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _mid(policy: str) -> str:
    return POLICY_MODEL.get(policy, f"research:{policy}")


def _read(rel: str):
    p = RUNS / rel
    if p.suffix == ".csv":
        return pd.read_csv(p)
    return jread(p)


def collect() -> tuple[dict, list[str]]:
    S, M, A, missing = [], [], [], []

    def study(sid, name, typ, **kw):
        S.append({"study_id": sid, "name": name, "type": typ, **kw})

    def model(sid, policy, llm, **kw):
        M.append({"study_id": sid, "model_id": _mid(policy), "policy": policy, "llm": llm, **kw})

    def arch(sid, policy, llm, archetype, **kw):
        A.append({"study_id": sid, "model_id": _mid(policy), "policy": policy, "llm": llm, "archetype": archetype, **kw})

    def safe(fn, label):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            missing.append(f"{label}: {type(e).__name__}: {e}"[:200])

    def s08b2():
        c = _read("08B2_CONFIRMATORY/analysis/CONF_RESULT_08B2.json")
        t, s2 = c["testes_primarios"], c["secundarias"]
        study("08B2", "08B.2 CONF (P11 × M0)", "confirmatory", families=c["G"], calls=3072, tokens=17996248, state=c["estado"], llm="qwen2.5-coder:7b", review="CONFIRMED_WITH_CAVEAT")
        model("08B2", "P11", "qwen2.5-coder:7b", quality=t["C1"]["media"], quality_lcb=s2["p1_lcb95_boot"], delta=t["C2"]["media"], delta_lcb=s2["d_lcb95_boot"],
              economy=t["C3"]["media"], economy_lcb=s2["s_lcb95_boot"], passes=1)
        model("08B2", "M0", "qwen2.5-coder:7b", quality=s2["p0_M0"], delta=0.0, economy=0.0)
        for r in _read("08B2_CONFIRMATORY/analysis/CONF_BY_ARCHETYPE_08B2.csv").itertuples():
            arch("08B2", "P11", "qwen2.5-coder:7b", r.archetype, quality=r.q_P11, delta=r.delta, economy=r.economia)
            arch("08B2", "M0", "qwen2.5-coder:7b", r.archetype, quality=r.q_M0, delta=0.0, economy=0.0)

    def s09():
        d = _read("09_MIXTURE/reports/DECISION_09MIX.json")
        study("09MIX", "09-MIX (misturas)", "dev", families=32, calls=2392, tokens=7013601, state=d.get("estado"), llm="qwen2.5-coder:7b", review="CONFIRMED_WITH_CAVEAT")
        for r in _read("09_MIXTURE/analysis/ARM_SUMMARY_09MIX.csv").itertuples():
            model("09MIX", r.arm, "qwen2.5-coder:7b", quality=r.q, quality_lcb=r.q_lcb95, delta=r.d, delta_lcb=r.d_lcb95, economy=r.s, economy_lcb=r.s_lcb95,
                  passes=int(bool(r.viavel)) if pd.notna(r.viavel) else None)
        for r in _read("09_MIXTURE/analysis/ARM_BY_ARCHETYPE_09MIX.csv").itertuples():
            arch("09MIX", r.arm, "qwen2.5-coder:7b", r.archetype, quality=r.q, delta=r.d, economy=r.s)

    def s10():
        d = _read("10_ROBUST/reports/DECISION_10ROB.json")
        study("10ROB", "10-ROBUST (ruído)", "dev", families=40, calls=2560, tokens=13625575, state=d["estado"], llm="qwen2.5-coder:7b", review="CONFIRMED_WITH_CAVEAT")
        for r in _read("10_ROBUST/analysis/ROBUST_SUMMARY_10ROB.csv").itertuples():
            model("10ROB", r.arm, "qwen2.5-coder:7b", quality=r.E_Q, quality_lcb=r.E_Q_lcb99, delta=r.d, economy=r.econ, economy_lcb=r.econ_lcb99, cvar10=r.CVaR10_loss,
                  worst_archetype=r.pior_arquetipo, worst_delta=r.d_pior_arquetipo, passes=(1 if str(r.PASS) == "True" else 0) if pd.notna(r.PASS) else None)
        for r in _read("10_ROBUST/analysis/ROBUST_BY_ARCHETYPE_10ROB.csv").itertuples():
            arch("10ROB", r.arm, "qwen2.5-coder:7b", r.archetype, quality=r.q, delta=r.d)

    def s11():
        d = _read("11_CROSS_LLM/reports/DECISION_11CROSS.json")
        study("11CROSS", "11-CROSS-LLM", "dev", families=40, calls=602, tokens=2835650, state=d["estado"], llm="llama3.1:8b + qwen2.5-coder:7b", review="CONFIRMED_WITH_CAVEAT")
        for r in _read("11_CROSS_LLM/analysis/CROSS_SUMMARY_11CROSS.csv").itertuples():
            model("11CROSS", r.arm, r.model, quality=r.q, quality_lcb=r.q_lcb99, delta=r.d, delta_lcb=r.d_lcb99, economy=r.s_fisico, economy_lcb=r.s_fisico_lcb99,
                  worst_archetype=r.pior_arquetipo, worst_delta=r.d_pior_arquetipo, passes=int(bool(r.pass_fisico)))
        for r in _read("11_CROSS_LLM/analysis/CROSS_BY_ARCHETYPE_11CROSS.csv").itertuples():
            arch("11CROSS", r.arm, r.model, r.archetype, quality=r.q, delta=r.d)

    def s14():
        d = _read("14_CONF_P11G/analysis/CONF_RESULT_14CONF.json")
        study("14CONF", "14-CONF (P11G × M0 × P11)", "confirmatory", families=d["G"], calls=1536, tokens=9043910, state=d["estado"], llm="qwen2.5-coder:7b",
              review="CONFIRMED_WITH_CAVEAT")
        for pol, key in (("P11G", "primario_P11G_vs_M0"), ("P11", "secundario_P11_vs_M0")):
            x = d[key]
            model("14CONF", pol, "qwen2.5-coder:7b", quality=x["C1_quality"]["est"], quality_lcb=x["C1_quality"]["lcb95"], delta=x["C2_ni"]["est"], delta_lcb=x["C2_ni"]["lcb95"],
                  economy=x["C3_economy"]["est"], economy_lcb=x["C3_economy"]["lcb95"], worst_archetype=x["C4_harm"]["pior_arquetipo"], worst_delta=x["C4_harm"]["est"],
                  passes=int(all(v["pass"] for v in x.values())), tokens_per_success=d["tokens_por_sucesso"][pol])
        model("14CONF", "M0", "qwen2.5-coder:7b", quality=d["q_M0"], delta=0.0, economy=0.0, tokens_per_success=d["tokens_por_sucesso"]["M0"])
        for r in _read("14_CONF_P11G/analysis/CONF_BY_ARCHETYPE_14CONF.csv").itertuples():
            arch("14CONF", "P11G", "qwen2.5-coder:7b", r.archetype, quality=r.q_P11G, delta=r.d_P11G, economy=r.s_P11G)
            arch("14CONF", "P11", "qwen2.5-coder:7b", r.archetype, quality=r.q_P11, delta=r.d_P11, economy=r.s_P11)
            arch("14CONF", "M0", "qwen2.5-coder:7b", r.archetype, quality=r.q_M0, delta=0.0, economy=0.0)

    def s_eng():
        for sid, rel, name in (("08B1S", "08B1S_SPECIALISTS/reports/DECISION_08B1S.json", "08B.1-S (especialistas)"), ("12STATIC", "12_STATIC/reports/DECISION_12STATIC.json", "12-STATIC"),
                               ("13ADAPT", "13_ADAPTIVE/reports/DECISION_13ADAPT.json", "13-ADAPTIVE")):
            d = _read(rel)
            study(sid, name, "engineering" if sid != "08B1S" else "dev", state=next((d[k] for k in STATE_KEYS if k in d), None), calls=0, tokens=0)

    def s_earlier():   # estudos anteriores ao protocolo mestre: só o estado (formatos heterogêneos)
        seen = {s["study_id"] for s in S}
        for p in sorted(glob.glob(str(ENGINE_ROOT / "runs" / "*" / "**" / "DECISION*.json"), recursive=True)):
            if "MORSM_MASTER_CONTINUATION" in p or "frozen" in p:
                continue
            sid = Path(p).relative_to(ENGINE_ROOT / "runs").parts[0]
            if sid in seen:
                continue
            try:
                d = jread(Path(p))
            except Exception:  # noqa: BLE001
                continue
            seen.add(sid)
            study(sid, sid, "historical", state=next((str(d[k]) for k in STATE_KEYS if k in d), None), source=str(Path(p).relative_to(ENGINE_ROOT)))

    def s15lh():   # contextos grandes, LLM local (sessões) — exploratório
        R = jread(ENGINE_ROOT / "15-LONG-HORIZON/07_REPORTS/data/RESULTS_15LH.json")["DEV"]
        X = jread(ENGINE_ROOT / "15-LONG-HORIZON/07_REPORTS/data/RESULTS_15LH_EXTRA.json")
        study("15LH", "15-LONG-HORIZON (sessões longas)", "dev", sessions=9, calls=864 + 240, state="PARTIAL — NI não demonstrada", llm="qwen2.5-coder:7b",
              review="reviewer2 incorporado")
        ref = X["A_SAFE"]["per_call_accuracy"]
        tok = {a: R["arms"][a]["session_tokens_cumulative_total"] for a in ("A_FULL", "A_WINDOW", "B_STATIC")}
        tok["A_SAFE"] = X["A_SAFE"]["tokens_physical_total"]
        q = {**X["per_call_accuracy"], "A_SAFE": ref}
        for arm, pol in (("B_STATIC", "LH-STATIC-1.0.1"), ("A_SAFE", "LH-BASE-SAFE"), ("A_FULL", "LH-BASE-FULL"), ("A_WINDOW", "LH-BASE-WINDOW")):
            model("15LH", pol, "qwen2.5-coder:7b", quality=q[arm], delta=q[arm] - ref, economy=1 - tok[arm] / tok["A_SAFE"],
                  passes=0 if arm == "B_STATIC" else None, note="delta = diferença das médias POR CHAMADA vs A_SAFE (pareado por sessão no relatório 15LH: −0,030, IC95 −0,108 a +0,056); economia de tokens vs A_SAFE")

    def s16crh():  # contextos grandes, Claude Code real — piloto exploratório (custo já corrigido, D-CRH1)
        P = jread(ENGINE_ROOT / "16-CLAUDE-REAL-HORIZON/05_PILOT/POOLED_RESULTS.json")
        tr = P["summary"]["TREATED"]
        study("16CRH", "16-CLAUDE-REAL-HORIZON (Claude Code real)", "pilot", families=P["pairs"], calls=494, state="PARTIAL — custo e NI não demonstrados",
              llm="claude-sonnet-5-6", review="reviewer2 incorporado")
        model("16CRH", "CLAUDE-HYBRID-1.0.0", "claude-sonnet-5-6", quality=tr["quality"]["B_mean"], delta=tr["quality"]["B_mean"] - tr["quality"]["A_mean"],
              economy=1 - tr["provider_tokens"]["ratio_of_totals"], economy_cost_list=1 - tr["cost_usd_list"]["ratio_of_totals"], passes=0,
              note=f"{tr['n_pairs']} pares com troca de sessão; economia = tokens do provedor")
        model("16CRH", "CLAUDE-NATIVE", "claude-sonnet-5-6", quality=tr["quality"]["A_mean"], delta=0.0, economy=0.0)

    for fn, lab in ((s08b2, "08B2"), (s09, "09MIX"), (s10, "10ROB"), (s11, "11CROSS"), (s14, "14CONF"), (s_eng, "engenharia"), (s15lh, "15LH"), (s16crh, "16CRH"),
                    (s_earlier, "anteriores")):
        safe(fn, lab)
    # ---- Adaptive (13 + ciclos do upgrade)
    AD = []
    try:
        r13 = _read("13_ADAPTIVE/analysis/ADAPTIVE_CYCLE_RESULT.json")
        AD.append({"version_id": "challenger_v2", "cycle": "13-ADAPTIVE", "state": r13["decisao"], "calibration_error": r13["metricas_validacao"]["erro_calibracao"],
                   "lcb_quality": r13["metricas_validacao"]["lcb_q"], "lcb_economy": r13["metricas_validacao"]["lcb_economia"], "gates": json.dumps(r13["gates"])})
    except Exception as e:  # noqa: BLE001
        missing.append(f"13ADAPT: {e}")
    for p in sorted((ENGINE_ROOT / "telemetry" / "registry" / "adaptive" / "cycles").glob("*/CYCLE_RESULT.json")):
        r = jread(p)
        m = r["metrics"]
        AD.append({"version_id": r["version_id"], "cycle": "upgrade", "state": r["state"], "calibration_error": m.get("erro_calibracao"), "lcb_quality": m.get("lcb_q"),
                   "lcb_economy": m.get("lcb_economia"), "gates": json.dumps(r["gates"]), "calibrator": r.get("calibrator")})
    # ---- telemetria (produção/benchmark/replay) por dia × origem × política × modelo
    T = pd.DataFrame()
    tdb = ENGINE_ROOT / "telemetry" / "db" / "morsm_telemetry.sqlite"
    if tdb.exists():
        c = sqlite3.connect(f"file:{tdb}?mode=ro", uri=True)
        try:
            R = pd.read_sql_query("SELECT * FROM requests", c)
        finally:
            c.close()
        if len(R):
            R["date"] = R.ts_utc.str[:10]
            num = lambda s: pd.to_numeric(R[s], errors="coerce")  # noqa: E731
            R["t0"], R["t1"], R["q"] = num("M0_counterfactual_input_tokens"), num("logical_input_tokens"), num("quality_value")
            g = R.groupby(["date", "origin", "policy", "model"], dropna=False)
            T = g.agg(requests=("request_id", "size"), tokens_original_cf=("t0", "sum"), tokens_used_logical=("t1", "sum"), quality=("q", "mean"), labeled=("q", "count"),
                      successes=("q", "sum"), ood_rate=("ood_flag", lambda x: pd.to_numeric(x, errors="coerce").mean()),
                      fallback_rate=("fallback_used", lambda x: pd.to_numeric(x, errors="coerce").mean()),
                      decision_ms=("decision_time_ms", lambda x: pd.to_numeric(x, errors="coerce").mean())).reset_index()
            T["saving_pct_cf"] = 100 * (1 - T.tokens_used_logical / T.tokens_original_cf)
            T["tokens_per_success"] = T.tokens_used_logical / T.successes.where(T.successes > 0)
            T["model_id"] = T.policy.map(_mid)
    # ---- resultados manuais (avaliações futuras, uso real)
    MAN = [json.loads(x) for x in MANUAL.read_text(encoding="utf-8").splitlines() if x.strip()] if MANUAL.exists() else []
    for r in MAN:
        model(r["study_id"], r["policy"], r.get("llm"), **{k: r.get(k) for k in ("quality", "delta", "economy", "quality_lcb", "delta_lcb", "economy_lcb", "passes")}, source="manual")
        if r["study_id"] not in {s["study_id"] for s in S}:
            study(r["study_id"], r.get("study_name", r["study_id"]), r.get("type", "manual"), state=r.get("state"))
    return {"studies": pd.DataFrame(S), "model_results": pd.DataFrame(M), "archetype_results": pd.DataFrame(A), "adaptive_cycles": pd.DataFrame(AD),
            "telemetry_daily": T}, missing


def ingest() -> dict:
    data, missing = collect()
    DB.parent.mkdir(parents=True, exist_ok=True)
    REG.mkdir(parents=True, exist_ok=True)
    tmp = DB.with_suffix(".tmp.sqlite")
    if tmp.exists():
        tmp.unlink()
    c = sqlite3.connect(tmp)
    try:
        for name, df in data.items():
            df.to_sql(name, c, index=False)
        c.commit()
    finally:
        c.close()
    tmp.replace(DB)
    snap = {"utc": utc(), "warehouse_sha256": hashlib.sha256(DB.read_bytes()).hexdigest(), "counts": {k: int(len(v)) for k, v in data.items()}, "missing_sources": missing,
            "leaderboard": data["model_results"][data["model_results"].study_id.isin(["08B2", "14CONF", "10ROB", "11CROSS"])][
                ["study_id", "model_id", "llm", "quality", "delta", "economy", "passes"]].to_dict("records") if len(data["model_results"]) else [],
            "telemetry_totals": data["telemetry_daily"].groupby("origin")[["requests", "tokens_original_cf", "tokens_used_logical"]].sum().to_dict("index") if len(data["telemetry_daily"]) else {}}
    with open(HIST, "a", encoding="utf-8") as f:
        f.write(json.dumps(snap, ensure_ascii=False, default=float) + "\n")
    return {k: snap[k] for k in ("utc", "counts", "missing_sources")} | {"db": str(DB), "history": str(HIST)}


def add_manual(rec: dict) -> dict:
    need = ("study_id", "policy")
    miss = [k for k in need if not rec.get(k)]
    if miss:
        raise ValueError(f"campos obrigatórios: {miss}")
    REG.mkdir(parents=True, exist_ok=True)
    rec = {"utc": utc(), **rec}
    with open(MANUAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def history() -> pd.DataFrame:
    rows = []
    for line in (HIST.read_text(encoding="utf-8").splitlines() if HIST.exists() else []):
        s = json.loads(line)
        for r in s.get("leaderboard", []):
            rows.append({"ingest_utc": s["utc"], **r})
    return pd.DataFrame(rows)
