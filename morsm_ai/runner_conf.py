"""MORSM-AI — Motor Funcional Idempotente de Execução, Avaliação Isolada e Análise Pré-Registrada
para `03-RSM.CONF` + `03-RSM.INFO` (`morsm_ai.runner_conf`).

Garantias:
- Execução física da união deduplicada uma única vez (`PHYSICAL_ATTEMPT_PLAN.csv`) com persistência
  append-only JSONL, checkpoint atômico e retomada idempotente sem duplicação.
- Verificação incremental de tetos (`max_attempts`, `max_tokens`, `max_hours`) pausando ANTES de extrapolar.
- Avaliação estritamente isolada (`corpus_conf_evaluation_SEALED.json`) via `03R-eval-1.0.0` + sandbox.
- Análise pré-registrada IUT (desigualdade estrita `> limiar`, igualdade no nulo, Fieller linearizado),
  INFO (`I3 − I2` média igual nos 2 pontos + Holm secundários) e Q2 (predições congeladas, Static separado).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats

LOC = Path(__file__).resolve().parents[1]
U_DIR = LOC / "runs" / "03RSM_UNION_v1"
for p in (LOC, U_DIR / "code"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import step03r_eval as ev3
import step03rb_v2 as s3b
import rsm_models as rm
from morsm_ai import sandbox as sbx


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def load_jsonl_map(p: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if not p.exists():
        return out
    with p.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            rec = json.loads(s)
            out[rec["attempt_id"]] = rec
    return out


def run_union_campaign(
    plan_csv: Path,
    corpus_gen_json: Path,
    corpus_dev_json: Path | None,
    out_dir: Path,
    generate_fn: Callable[[str, float, float, int, int], dict[str, Any]],
    max_attempts: int,
    max_tokens: int,
    max_hours: float,
    stages_filter: set[str] | None = None,
    resume: bool = True,
) -> dict[str, Any]:
    """Executa o plano físico de forma idempotente (append-only JSONL + checkpoint atômico).
    `generate_fn(prompt_text, temp, top_p, cap, seed) -> {'response': str, 'T_in': int, 'T_out': int, 'truncated': bool, 'gen_seconds': float}`
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_p = out_dir / "raw" / "conf_attempts.jsonl"
    raw_p.parent.mkdir(parents=True, exist_ok=True)
    ckpt_p = out_dir / "checkpoint.json"

    df_plan = pd.read_csv(plan_csv).sort_values("run_order").reset_index(drop=True)
    if stages_filter:
        df_plan = df_plan[df_plan["stage"].isin(stages_filter)].reset_index(drop=True)

    # Carregar SOMENTE arquivos de geração (zero testes ocultos!)
    case_map: dict[str, dict[str, Any]] = {}
    g_raw = json.loads(corpus_gen_json.read_text(encoding="utf-8"))
    for c in (g_raw["cases"] if isinstance(g_raw, dict) and "cases" in g_raw else g_raw):
        case_map[c["case_id"]] = c
    if corpus_dev_json and corpus_dev_json.exists():
        d_raw = json.loads(corpus_dev_json.read_text(encoding="utf-8"))
        d_list = d_raw["generation"] if isinstance(d_raw, dict) and "generation" in d_raw else (d_raw["cases"] if isinstance(d_raw, dict) and "cases" in d_raw else d_raw)
        for c in d_list:
            case_map[c["case_id"]] = c

    done_map = load_jsonl_map(raw_p) if resume else {}
    cum_attempts = len(done_map)
    cum_tokens = sum(int(r.get("T_total", 0)) for r in done_map.values())
    cum_gen_s = sum(float(r.get("gen_seconds", 0.0)) for r in done_map.values())

    paused_reason = None
    newly_run = 0
    with raw_p.open("a", encoding="utf-8") as fh:
        for row in df_plan.itertuples():
            aid = str(row.attempt_id)
            if aid in done_map:
                continue  # Retomada idempotente sem duplicação!
            # Verificar tetos ANTES de disparar a tentativa
            if cum_attempts + 1 > max_attempts:
                paused_reason = f"CEILING_MAX_ATTEMPTS ({cum_attempts}/{max_attempts})"
                break
            if cum_tokens + int(row.T_total_worst_case) > max_tokens:
                paused_reason = f"CEILING_MAX_TOKENS ({cum_tokens} + {int(row.T_total_worst_case)} > {max_tokens})"
                break
            if (cum_gen_s / 3600.0) >= max_hours:
                paused_reason = f"CEILING_MAX_HOURS ({cum_gen_s/3600.0:.3f} >= {max_hours})"
                break

            case = case_map[str(row.case_id)]
            prompt_text = s3b.build_prompt_03rb_v2(case, str(row.I))["prompt"]
            gen = generate_fn(prompt_text, float(row.temp), float(row.top_p), int(row.cap), int(row.seed_gen))

            t_in = int(gen.get("T_in", int(row.T_in_exact)))
            t_out = int(gen.get("T_out", 0))
            t_tot = t_in + t_out
            gs = float(gen.get("gen_seconds", 0.0))
            rec = {
                "attempt_id": aid, "utc": utc(), "run_order": int(row.run_order),
                "stage": str(row.stage), "family_id": str(row.family_id), "case_id": str(row.case_id),
                "archetype": str(row.archetype), "archetype_stratum": str(row.archetype_stratum),
                "difficulty": str(row.difficulty), "config_id": str(row.config_id), "role": str(row.role),
                "I": str(row.I), "temp": float(row.temp), "top_p": float(row.top_p), "cap": int(row.cap),
                "replica_slot": int(row.replica_slot), "seed_gen": int(row.seed_gen),
                "prompt_sha256": str(row.prompt_sha256),
                "T_in": t_in, "T_out": t_out, "T_total": t_tot,
                "truncated": bool(gen.get("truncated", False)),
                "gen_seconds": round(gs, 4),
                "infra_status": str(gen.get("infra_status", "OK")),
                "response": str(gen.get("response", "")),
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_map[aid] = rec
            cum_attempts += 1
            cum_tokens += t_tot
            cum_gen_s += gs
            newly_run += 1

            if newly_run % 50 == 0:
                atomic_write_json(ckpt_p, {
                    "utc": utc(), "completed_attempts": cum_attempts, "planned_in_scope": len(df_plan),
                    "cum_tokens": cum_tokens, "cum_gen_hours": round(cum_gen_s / 3600.0, 4), "paused_reason": paused_reason,
                })

    summary = {
        "utc": utc(), "status": "PAUSED_CEILING" if paused_reason else "COMPLETED",
        "paused_reason": paused_reason, "newly_run": newly_run,
        "completed_attempts": cum_attempts, "planned_in_scope": len(df_plan),
        "cum_tokens": cum_tokens, "cum_gen_hours": round(cum_gen_s / 3600.0, 4),
        "raw_jsonl": str(raw_p),
    }
    atomic_write_json(ckpt_p, summary)
    return summary


def evaluate_union_isolated(
    raw_jsonl: Path,
    corpus_sealed_json: Path,
    out_eval_jsonl: Path,
    use_subprocess_sandbox: bool = True,
) -> dict[str, Any]:
    """Avaliação estritamente isolada lendo `corpus_conf_evaluation_SEALED.json` apenas no avaliador."""
    sealed_raw = json.loads(corpus_sealed_json.read_text(encoding="utf-8"))
    eval_cases = {c["case_id"]: c for c in (sealed_raw["cases"] if isinstance(sealed_raw, dict) and "cases" in sealed_raw else sealed_raw)}

    raw_recs = load_jsonl_map(raw_jsonl)
    out_eval_jsonl.parent.mkdir(parents=True, exist_ok=True)
    n_eval = 0
    n_sec = 0
    with out_eval_jsonl.open("w", encoding="utf-8") as fh:
        for aid, rec in raw_recs.items():
            cid = rec["case_id"]
            if cid not in eval_cases:
                continue  # Exclui smoke DEV se avaliando apenas CONF_TEST selado
            ce = eval_cases[cid]
            trunc = bool(rec["truncated"])
            ex = ev3.extract_03r_v1(rec["response"], eos=not trunc)
            e_ext = int(bool(ex["extractable"]))
            code = ex["code"] if e_ext else ""
            pt = len(ce["public"]["tests"])
            ht = len(ce["confirmation_tests"])
            base_h = int(ce["confirmation_base_passed"])

            if not e_ext:
                ev_row = {
                    **{k: rec[k] for k in ("attempt_id", "stage", "family_id", "case_id", "archetype", "archetype_stratum", "difficulty", "config_id", "role", "I", "temp", "top_p", "cap", "replica_slot", "seed_gen", "T_in", "T_out", "T_total", "truncated", "gen_seconds")},
                    "E_extraivel": 0, "syntax_ok": False, "security_violation": False,
                    "C_estrutura_C0": 0, "C_estrutura_C1": 0,
                    "S_algoritmico_ITT": 0, "S_operacional_C0_ITT": 0, "S_operacional_C1_ITT": 0,
                    "Q_public": 0.0, "Q_hidden": 0.0, "Q_partial": 0.0,
                    "reg_conf_base": base_h, "reg_conf_any": False,
                    "R_reg_at_risk": (0.0 if base_h > 0 else None),
                    "timeout_killed": False, "observed_escape": False,
                    "failure_reason": "ND_truncamento" if trunc else "formato_nao_extraivel",
                }
            else:
                if use_subprocess_sandbox:
                    pub_r = sbx.run_in_isolated_subprocess(code, ce["public"]["tests"])
                    hid_r = sbx.run_in_isolated_subprocess(code, ce["confirmation_tests"])
                else:
                    pub_r = ev3.run_safe_ast_tests(code, ce["public"]["tests"])
                    hid_r = ev3.run_safe_ast_tests(code, ce["confirmation_tests"])
                syn = bool(pub_r["syntax_ok"])
                sec = bool(pub_r["security_violation"] or hid_r["security_violation"])
                sup = bool(pub_r["supported"] and hid_r["supported"])
                det = syn and (not sec) and sup and bool(pub_r["signature_ok"])
                if sec:
                    n_sec += 1
                c0 = int(bool(pub_r["c0_ok"])) if det else 0
                c1 = int(bool(pub_r["c1_ok"])) if det else 0
                pp = int(pub_r["tests_passed"] or 0) if det else 0
                hp = int(hid_r["tests_passed"] or 0) if det else 0
                s_alg = int(det and pp == pt and hp == ht)
                s_op0 = int(s_alg == 1 and c0 == 1)
                s_op1 = int(s_alg == 1 and c1 == 1)
                qp = pp / pt if pt > 0 else 0.0
                qh = hp / ht if ht > 0 else 0.0
                reg_any = bool(det and base_h > 0 and hp < base_h)
                ev_row = {
                    **{k: rec[k] for k in ("attempt_id", "stage", "family_id", "case_id", "archetype", "archetype_stratum", "difficulty", "config_id", "role", "I", "temp", "top_p", "cap", "replica_slot", "seed_gen", "T_in", "T_out", "T_total", "truncated", "gen_seconds")},
                    "E_extraivel": 1, "syntax_ok": syn, "security_violation": sec,
                    "C_estrutura_C0": c0, "C_estrutura_C1": c1,
                    "S_algoritmico_ITT": s_alg, "S_operacional_C0_ITT": s_op0, "S_operacional_C1_ITT": s_op1,
                    "Q_public": round(qp, 5), "Q_hidden": round(qh, 5), "Q_partial": round(0.35 * qp + 0.65 * qh, 5),
                    "reg_conf_base": base_h, "reg_conf_any": reg_any,
                    "R_reg_at_risk": (float(int(reg_any)) if base_h > 0 else None),
                    "timeout_killed": bool(pub_r.get("timeout_killed", False) or hid_r.get("timeout_killed", False)),
                    "observed_escape": (True if (pub_r.get("observed_escape") is True or hid_r.get("observed_escape") is True) else (None if (pub_r.get("observed_escape") is None or hid_r.get("observed_escape") is None) else False)),
                    "failure_reason": "none" if s_alg else ("invalida_seguranca" if sec else ("invalida_sintaxe" if not syn else ("falha_testes_ocultos_apenas" if pp == pt else "falha_testes_publicos"))),
                }
            fh.write(json.dumps(ev_row, ensure_ascii=False) + "\n")
            n_eval += 1
    return {"utc": utc(), "n_evaluated": n_eval, "n_security_blocks": n_sec, "eval_jsonl": str(out_eval_jsonl)}


def analyze_focal_iut(
    df_eval: pd.DataFrame, alpha_comp: float = 0.030,
    p_min: float = 0.65, delta_ni: float = 0.05, eps_save: float = 0.10,
    p_trunc_max: float = 0.12,
) -> dict[str, Any]:
    """Análise confirmatória pré-registrada Q1 — IUT no ponto focal (0.10, 0.80, 128), I0 vs I1.
    Rejeita H0 SOMENTE se TODOS os 3 LCBs superarem ESTRITAMENTE (`>`) os limiares (igualdade no nulo!).
    """
    foc = df_eval[(np.isclose(df_eval["temp"], 0.10)) & (np.isclose(df_eval["top_p"], 0.80)) & (df_eval["cap"] == 128)]
    f0 = foc[foc["I"] == "I0"].groupby("family_id").agg(p0=("S_algoritmico_ITT", "mean"), t0=("T_total", "mean"), tr0=("truncated", "mean"), sec0=("security_violation", "sum"))
    f1 = foc[foc["I"] == "I1"].groupby("family_id").agg(p1=("S_algoritmico_ITT", "mean"), t1=("T_total", "mean"))
    m = f0.join(f1, how="inner")
    G = len(m)
    assert G >= 2, "Famílias pareadas insuficientes para IUT"
    df_t = G - 1
    t_cal = float(stats.t.ppf(1.0 - alpha_comp, df=df_t))
    t_975 = float(stats.t.ppf(0.975, df=df_t))

    a_g = m["p0"].to_numpy(dtype=float)
    d_g = (m["p0"] - m["p1"]).to_numpy(dtype=float)
    e_g = ((1.0 - eps_save) * m["t1"] - m["t0"]).to_numpy(dtype=float)

    def _comp(x: np.ndarray, thr: float) -> dict[str, Any]:
        mu = float(np.mean(x))
        se = float(np.std(x, ddof=1) / math.sqrt(G))
        lcb = mu - t_cal * se
        t_stat = (mu - thr) / max(se, 1e-12)
        pval = float(1.0 - stats.t.cdf(t_stat, df=df_t))
        return {
            "estimate": round(mu, 6), "se": round(se, 6),
            "LCB_cal": round(lcb, 6), "threshold": thr,
            "strict_pass": bool(lcb > thr + 1e-12),
            "p_one_sided": round(pval, 6),
            "CI95_lo": round(mu - t_975 * se, 6), "CI95_hi": round(mu + t_975 * se, 6),
        }

    ca = _comp(a_g, p_min)
    cb = _comp(d_g, -delta_ni)
    cc = _comp(e_g, 0.0)
    iut_pass = ca["strict_pass"] and cb["strict_pass"] and cc["strict_pass"]
    foc_i0 = foc[foc["I"] == "I0"]
    p_trunc_foc = float(foc_i0["truncated"].mean())
    sec_blocks_foc = int(foc_i0["security_violation"].sum())
    obs_escapes = int((foc_i0["observed_escape"] == True).sum()) if "observed_escape" in foc_i0.columns else 0
    r_reg_at_risk_foc = float(foc_i0["R_reg_at_risk"].dropna().mean()) if ("R_reg_at_risk" in foc_i0.columns and foc_i0["R_reg_at_risk"].notna().any()) else None
    p_op_c0_foc = float(foc_i0["S_operacional_C0_ITT"].mean()) if "S_operacional_C0_ITT" in foc_i0.columns else None
    constraints_ok = (p_trunc_foc <= p_trunc_max) and (obs_escapes == 0)

    rel_save_hat = 1.0 - (float(m["t0"].mean()) / max(float(m["t1"].mean()), 1e-9))
    verdict = "POLITICA_FOCAL_CONFIRMADA_NO_ESCOPO" if (iut_pass and constraints_ok) else "POLITICA_FOCAL_NAO_CONFIRMADA"
    return {
        "G_families": G, "alpha_comp": alpha_comp,
        "component_a_p0": ca, "component_b_NI": cb, "component_c_save_linear": cc,
        "rel_save_ratio_hat": round(rel_save_hat, 5),
        "p_IUT_max": round(max(ca["p_one_sided"], cb["p_one_sided"], cc["p_one_sided"]), 6),
        "iut_pass": iut_pass,
        "p_trunc_focal": round(p_trunc_foc, 5), "security_blocks_focal": sec_blocks_foc,
        "observed_escapes_focal": obs_escapes,
        "R_reg_at_risk_focal": round(r_reg_at_risk_foc, 5) if r_reg_at_risk_foc is not None else None,
        "p_op_C0_focal": round(p_op_c0_foc, 5) if p_op_c0_foc is not None else None,
        "constraints_ok": constraints_ok,
        "verdict_policy": verdict,
        "static_status_note": "Aprovação da política focal fixa NÃO promove MORSM_AI_STATIC automaticamente (avaliado separadamente em Q2).",
    }


def analyze_info_bridge(df_eval: pd.DataFrame, alpha_info: float = 0.05, q1_passed: bool | None = None) -> dict[str, Any]:
    """Análise pré-registrada Q3 — INFO (I3 - I2 média igual sobre 2 pontos: focal + âncora) + secundários Holm."""
    m_pt1 = (np.isclose(df_eval["temp"], 0.10)) & (np.isclose(df_eval["top_p"], 0.80)) & (df_eval["cap"] == 128)
    m_pt2 = (np.isclose(df_eval["temp"], 0.30)) & (np.isclose(df_eval["top_p"], 1.00)) & (df_eval["cap"] == 192)
    sub = df_eval[m_pt1 | m_pt2].copy()
    sub["pt"] = np.where(m_pt1[m_pt1 | m_pt2], "focal", "ancora")

    # Média igual por ponto dentro de cada (family_id, I)
    by_fpi = sub.groupby(["family_id", "pt", "I"])[["S_algoritmico_ITT", "T_total"]].mean().reset_index()
    by_fi = by_fpi.groupby(["family_id", "I"])[["S_algoritmico_ITT", "T_total"]].mean().unstack("I")
    G = len(by_fi)
    df_t = G - 1
    t95_1s = float(stats.t.ppf(1.0 - alpha_info, df=df_t))
    t975 = float(stats.t.ppf(0.975, df=df_t))

    def _pair(a: str, b: str) -> dict[str, Any]:
        dp = (by_fi[("S_algoritmico_ITT", a)] - by_fi[("S_algoritmico_ITT", b)]).to_numpy(dtype=float)
        dt = (by_fi[("T_total", a)] - by_fi[("T_total", b)]).to_numpy(dtype=float)
        mp, sep = float(dp.mean()), float(dp.std(ddof=1) / math.sqrt(G))
        mt, set_ = float(dt.mean()), float(dt.std(ddof=1) / math.sqrt(G))
        t_st = mp / max(sep, 1e-12)
        p_1s = float(1.0 - stats.t.cdf(t_st, df=df_t))
        p_2s = float(2.0 * (1.0 - stats.t.cdf(abs(t_st), df=df_t)))
        return {
            "contrast": f"{a} - {b}", "G": G,
            "delta_p": round(mp, 5), "se_p": round(sep, 5),
            "LCB95_1s_p": round(mp - t95_1s * sep, 5),
            "CI95_lo_p": round(mp - t975 * sep, 5), "CI95_hi_p": round(mp + t975 * sep, 5),
            "p_one_sided_gt0": round(p_1s, 6), "p_two_sided": round(p_2s, 6),
            "delta_T": round(mt, 2), "se_T": round(set_, 2),
        }

    prim = _pair("I3", "I2")
    prim["strict_pass_one_sided"] = bool(prim["LCB95_1s_p"] > 1e-12)
    if q1_passed is True:
        info_status = "CONFIRMATORY_NOVELTY_SUPERIOR" if prim["strict_pass_one_sided"] else "CONFIRMATORY_INCONCLUSIVO"
    elif q1_passed is False:
        info_status = "EXPLORATORY_ONLY_Q1_NOT_CONFIRMED"
    else:
        info_status = "UNCONDITIONED_STANDALONE"
    secs = [_pair("I2", "I1"), _pair("I1", "I0"), _pair("I3", "I1")]
    # Ajuste de Holm (1979) nos 3 secundários (p_two_sided)
    order = np.argsort([s["p_two_sided"] for s in secs])
    running_max = 0.0
    for rank, idx in enumerate(order):
        adj = min(1.0, (len(secs) - rank) * secs[idx]["p_two_sided"])
        running_max = max(running_max, adj)
        secs[idx]["p_holm_two_sided"] = round(running_max, 6)

    return {"G_families": G, "q1_passed_gate": q1_passed, "info_verdict": info_status, "primary_I3_minus_I2": prim, "secondary_holm": secs}
