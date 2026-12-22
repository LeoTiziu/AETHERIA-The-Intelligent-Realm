"""MORSM-AI — Motor Operacional e Estatístico da Etapa 04-AIE (`morsm_ai.aie_core`, v1.0.0).
Versão ADITIVA (preserva 100% os módulos e manifestos históricos `v1–v14`).

Implementa integralmente:
- Estágio 1 (`B0`: `I0`, `temp=0,10`, `top_p=0,80`, `cap=128`, `top_k=0`, `C_gen=C0`) e extração de estado público observável;
- 5 braços controlados de Estágio 2 (`R0_NODIAG`, `R1_INLINE`, `R2_JSON`, `R3_RED_INLINE`, `R4_NEW_INLINE`, `cap2=192`);
- Seletor determinístico estritamente público (desempate preserva `B0`, nunca seleciona inseguro);
- Replay exato de políticas (`P0`, `P_U(r)`, `P_SEL(r)`, `P_RISK(r, tau)`) com decomposição de transições e custo real;
- Extração de features `z_pre` e `z_post` (zero testes ocultos, zero IDs de família);
- Analisadores pré-registrados: `A1` IUT 4-componentes (igualdade estrita no nulo) e `A2` mecanismos com ajuste Holm (1979).
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

LOC = Path(__file__).resolve().parents[1]
if str(LOC) not in sys.path:
    sys.path.insert(0, str(LOC))

import step03r_eval as ev3
import step03rb_v2 as s3b
from morsm_ai import sandbox_v6 as sbx6

AIE_CORE_VERSION = "morsm_ai.aie_core-1.0.0"
RETRY_ARMS = ("R0_NODIAG", "R1_INLINE", "R2_JSON", "R3_RED_INLINE", "R4_NEW_INLINE")
DIFF_ORD = {"easy": 0.0, "medium": 1.0, "hard": 2.0}


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def build_stage1_prompt_b0(case_gen: dict[str, Any]) -> str:
    """Prompt econômico padrão B0 (I0, C_gen=C0), 100% idêntico byte-a-byte ao braço I0 de `step03rb_v2`."""
    return f"Task: {case_gen['requirement']}\n{s3b.CONTRACT_C0_TEXT}\nInitial buggy implementation:\n{case_gen['initial']}"


def _ast_depth(node: ast.AST) -> int:
    children = list(ast.iter_child_nodes(node))
    return 1 + max((_ast_depth(c) for c in children), default=0)


def extract_z_pre(case_gen: dict[str, Any], t_in_b0: int) -> dict[str, float]:
    """12 features estritamente observáveis ANTES da geração (zero hidden, zero ID de família)."""
    req = str(case_gen.get("requirement", ""))
    init = str(case_gen.get("initial", ""))
    pub_tests = case_gen.get("public", {}).get("tests", [])
    try:
        tree = ast.parse(init)
        n_nodes = sum(1 for _ in ast.walk(tree))
        depth = _ast_depth(tree)
        n_binops = sum(1 for n in ast.walk(tree) if isinstance(n, ast.BinOp))
        n_calls = sum(1 for n in ast.walk(tree) if isinstance(n, ast.Call))
        n_subs = sum(1 for n in ast.walk(tree) if isinstance(n, ast.Subscript))
    except SyntaxError:
        n_nodes = depth = n_binops = n_calls = n_subs = 0

    return {
        "z_T_in_B0": float(t_in_b0),
        "z_req_chars": float(len(req)),
        "z_req_words": float(len(req.split())),
        "z_init_chars": float(len(init)),
        "z_init_lines": float(len(init.splitlines())),
        "z_init_ast_nodes": float(n_nodes),
        "z_init_ast_depth": float(depth),
        "z_init_n_binops": float(n_binops),
        "z_init_n_calls": float(n_calls),
        "z_init_n_subscripts": float(n_subs),
        "z_n_pub_tests": float(len(pub_tests)),
        "z_prior_difficulty_ord": float(DIFF_ORD.get(str(case_gen.get("difficulty", "medium")), 1.0)),
    }


def extract_public_state(
    response_text: str,
    truncated: bool,
    pub_tests: list[dict[str, Any]],
    use_os_container: bool = True,
    container_image: str = sbx6.DEFAULT_CONTAINER_IMAGE,
) -> dict[str, Any]:
    """Avalia a resposta EXCLUSIVAMENTE sobre os testes públicos (zero acesso a ocultos).
    Em produção (`use_os_container=True`), executa obrigatoriamente dentro de `sandbox_v6`."""
    ex = ev3.extract_03r_v1(response_text, eos=not truncated)
    e_ext = bool(ex["extractable"])
    code = ex["code"] if e_ext else ""
    pt = len(pub_tests)

    if not e_ext:
        cat = "FAIL_TRUNCATED" if truncated else "FAIL_UNEXTRACTABLE"
        return {
            "extractable": False, "syntax_ok": False, "security_violation": False, "security_reason": "",
            "signature_ok": False, "supported": False, "c0_ok": False, "c1_ok": False,
            "public_passed": 0, "public_total": pt, "truncated": bool(truncated),
            "pub_failure_cat": cat, "A_pub": 1, "sanitized_code": "<NO_EXTRACTABLE_CODE>",
            "first_fail_idx": 0 if pt > 0 else -1, "first_fail_got": "UNEXTRACTABLE",
            "second_fail_idx": 1 if pt > 1 else -1, "second_fail_got": "UNEXTRACTABLE",
            "diagnostic": cat, "observed_escape": False,
        }

    if use_os_container:
        res = sbx6.run_in_os_container(code, pub_tests, image=container_image)
    else:
        res = ev3.run_safe_ast_tests(code, pub_tests)
        res["observed_escape"] = False

    syn = bool(res["syntax_ok"])
    sec = bool(res["security_violation"])
    sig = bool(res["signature_ok"])
    sup = bool(res["supported"])
    c0 = bool(res["c0_ok"]) if (syn and not sec and sup and sig) else False
    c1 = bool(res["c1_ok"]) if (syn and not sec and sup and sig) else False
    pp = int(res["tests_passed"] or 0) if (syn and not sec and sup and sig) else 0

    if sec:
        cat = "FAIL_SECURITY"
    elif not syn:
        cat = "FAIL_SYNTAX"
    elif not (sig and sup):
        cat = "FAIL_UNSUPPORTED"
    elif truncated:
        cat = "FAIL_TRUNCATED"
    elif pp < pt:
        cat = "FAIL_PUBLIC_TESTS"
    elif not c0:
        cat = "FAIL_C0_CONTRACT"
    else:
        cat = "PASS_ALL_PUB"

    # Trigger público operacional A_pub: 0 somente se aceitação operacional C0 plena nos públicos sem truncamento
    a_pub = 0 if cat == "PASS_ALL_PUB" else 1
    sanitized = "<CANDIDATE_BLOCKED_BY_SECURITY_FILTER>" if sec else code[:600]

    # Identificar falhas individuais nos testes públicos (apenas se seguro/determinado; sem executar código inseguro)
    fail_indices = []
    if syn and not sec and sig and sup and pp < pt:
        # Verificar teste a teste de forma determinística usando o mesmo avaliador seguro (em contêiner se ativo)
        if use_os_container:
            t_jobs = [{"job_id": f"t{i}", "code": code, "tests": [t]} for i, t in enumerate(pub_tests)]
            t_res = sbx6.run_batch_in_os_container(t_jobs, image=container_image)
            for i in range(pt):
                if int(t_res[f"t{i}"]["tests_passed"]) == 0:
                    fail_indices.append(i)
        else:
            for i, t in enumerate(pub_tests):
                tr = ev3.run_safe_ast_tests(code, [t])
                if int(tr["tests_passed"] or 0) == 0:
                    fail_indices.append(i)

    return {
        "extractable": True, "syntax_ok": syn, "security_violation": sec,
        "security_reason": str(res.get("security_reason", "")),
        "signature_ok": sig, "supported": sup, "c0_ok": c0, "c1_ok": c1,
        "public_passed": pp, "public_total": pt, "truncated": bool(truncated),
        "pub_failure_cat": cat, "A_pub": int(a_pub), "sanitized_code": sanitized,
        "fail_indices": fail_indices,
        "first_fail_idx": fail_indices[0] if len(fail_indices) >= 1 else -1,
        "second_fail_idx": fail_indices[1] if len(fail_indices) >= 2 else -1,
        "diagnostic": str(res.get("diagnostic", "")),
        "observed_escape": res.get("observed_escape", False),
    }


def extract_z_post(z_pre: dict[str, float], pub_state: dict[str, Any], b0_t_out: int, b0_gen_s: float) -> dict[str, float]:
    """Combina `z_pre` + 9 features observáveis pós-B0 (zero resultado oculto, zero estágio 2)."""
    pt = max(int(pub_state["public_total"]), 1)
    return {
        **z_pre,
        "z_b0_extractable": float(int(pub_state["extractable"])),
        "z_b0_syntax_ok": float(int(pub_state["syntax_ok"])),
        "z_b0_c0_ok": float(int(pub_state["c0_ok"])),
        "z_b0_c1_ok": float(int(pub_state["c1_ok"])),
        "z_b0_truncated": float(int(pub_state["truncated"])),
        "z_b0_pub_pass_frac": float(pub_state["public_passed"]) / float(pt),
        "z_b0_T_out": float(b0_t_out),
        "z_b0_gen_seconds": float(b0_gen_s),
        "z_b0_A_pub": float(int(pub_state["A_pub"])),
    }


def build_retry_prompt_aie(case_gen: dict[str, Any], pub_state: dict[str, Any], arm: str) -> dict[str, Any]:
    """Constrói deterministicamente o prompt de estágio 2 para um dos 5 braços controlados:
    `R0_NODIAG`, `R1_INLINE`, `R2_JSON`, `R3_RED_INLINE`, `R4_NEW_INLINE`.
    Usa SOMENTE dados públicos observáveis e inventário proposicional auditado do caso (ZERO testes ocultos!).
    """
    assert arm in RETRY_ARMS, f"Braço inválido: {arm}"
    req = case_gen["requirement"]
    init_code = case_gen["initial"]
    cand_code = pub_state["sanitized_code"]
    pub_tests = case_gen["public"]["tests"]
    a_pub = int(pub_state["A_pub"])
    pp, pt = int(pub_state["public_passed"]), int(pub_state["public_total"])
    cat = str(pub_state["pub_failure_cat"])

    # Contexto comum 100% idêntico nos 5 braços
    common_header = (
        f"Task: Fix `solve(xs)` so it satisfies the requirement.\n"
        f"Requirement: {req}\n"
        f"Initial buggy function:\n```python\n{init_code}\n```\n"
        f"Previous attempt:\n```python\n{cand_code}\n```\n"
    )
    common_footer = (
        "Output ONLY one Python code block with a single-return `def solve(xs):` "
        "using only built-in expressions (no imports, loops, or extra prose)."
    )

    # Inventário proposicional estritamente observável (zero hidden!)
    f_ess = case_gen.get("aie_facts_essential") or [
        f"Public tests passed: {pp}/{pt}.",
        f"Status category: {cat}.",
        f"C0 single-return check: {'ok' if pub_state['c0_ok'] else 'failed'}.",
        f"Truncation flag: {'yes' if pub_state['truncated'] else 'no'}.",
    ]
    # Atualizar fato dinâmico de status observável da tentativa B0
    f0_status = f"Attempt1 public status: {cat} ({pp}/{pt} passed, C0={'ok' if pub_state['c0_ok'] else 'fail'})."
    fi = pub_state.get("first_fail_idx", -1)
    _fv = lambda v: round(v, 4) if isinstance(v, float) else v
    if a_pub == 1 and 0 <= fi < pt:
        t_first = pub_tests[fi]
        f1_case = f"Failing public example: xs={t_first['input']} expects {_fv(t_first['expected'])}."
    else:
        t0 = pub_tests[0]
        f1_case = f"Verified public example: xs={t0['input']} expects {_fv(t0['expected'])}."

    ess_4 = [f0_status, f1_case, f_ess[2], f_ess[3]]
    red_3 = list(case_gen["aie_facts_redundant_inline"])  # 3 paráfrases verificadas dos fatos essenciais
    new_3 = list(case_gen["aie_facts_novel_inline"])      # 3 fatos públicos novos verificados (comprimento pareado <=3 tok)

    if arm == "R0_NODIAG":
        diag_block = ""
        n_total, n_unique, r_dup = 0, 0, None
    elif arm == "R1_INLINE":
        if a_pub == 0:
            diag_block = "Public check: " + " ".join(ess_4) + "\n"
        else:
            diag_block = "Diagnostics: " + " ".join(ess_4) + "\n"
        n_total, n_unique, r_dup = 4, 4, 0.0
    elif arm == "R2_JSON":
        # EXATAMENTE os mesmos 4 fatos essenciais em JSON canônico (mesma ordem e semântica)
        obj = {
            "public_status": ess_4[0],
            "public_example": ess_4[1],
            "spec_rule": ess_4[2],
            "contract_rule": ess_4[3],
        }
        diag_block = "Diagnostics JSON:\n" + json.dumps(obj, ensure_ascii=False) + "\n"
        n_total, n_unique, r_dup = 4, 4, 0.0
    elif arm == "R3_RED_INLINE":
        diag_block = "Diagnostics: " + " ".join(ess_4 + red_3) + "\n"
        n_total, n_unique, r_dup = 7, 4, round(3.0 / 7.0, 5)
    else:  # R4_NEW_INLINE
        diag_block = "Diagnostics: " + " ".join(ess_4 + new_3) + "\n"
        n_total, n_unique, r_dup = 7, 7, 0.0

    prompt = common_header + diag_block + common_footer
    return {
        "arm": arm,
        "prompt": prompt,
        "prompt_sha256": sha256_text(prompt),
        "n_facts_total": n_total,
        "n_facts_unique": n_unique,
        "R_dup": r_dup,
        "A_pub_state": a_pub,
    }


def public_rank_tuple(pub_state: dict[str, Any]) -> tuple[int, int, int, int, int, int]:
    """Hierarquia determinística estritamente pública para seleção do candidato terminal."""
    return (
        int(not pub_state["security_violation"]),
        int(pub_state["extractable"]),
        int(pub_state["syntax_ok"] and pub_state["signature_ok"] and pub_state["supported"]),
        int(pub_state["public_passed"]),
        int(pub_state["c0_ok"]),
        int(not pub_state["truncated"]),
    )


def select_final_candidate_public(pub_s1: dict[str, Any], pub_s2: dict[str, Any] | None) -> dict[str, Any]:
    """Regra pública determinística: nunca escolhe inseguro; troca para estágio 2 SOMENTE se
    melhorar estritamente o rank público; empates preservam o candidato inicial B0."""
    if pub_s2 is None:
        return {"selected_stage": 1, "reason": "no_retry_triggered"}
    if pub_s2["security_violation"]:
        return {"selected_stage": 1, "reason": "stage2_blocked_security"}
    r1 = public_rank_tuple(pub_s1)
    r2 = public_rank_tuple(pub_s2)
    if r2 > r1:
        return {"selected_stage": 2, "reason": "stage2_strictly_better_public"}
    return {"selected_stage": 1, "reason": "tie_or_worse_keep_stage1"}


def replay_policy_on_trajectories(
    df_traj: pd.DataFrame,
    policy_type: str,
    retry_arm: str | None = None,
    risk_scores: np.ndarray | None = None,
    tau: float | None = None,
) -> pd.DataFrame:
    """Replay exato (on-policy virtual fiel) de P0, P_U(r), P_SEL(r) ou P_RISK(r, tau) sobre trajetórias observadas.
    `df_traj` contém por trajetória: `family_id, case_id, replica_slot, A_pub, T_B0, S_alg_B0, S_opC0_B0, trunc_B0,
    rank_B0` e para cada braço `r`: `T_r, S_alg_r, S_opC0_r, trunc_r, rank_r, sec_r`.
    """
    out = df_traj[["trajectory_id", "family_id", "case_id", "replica_slot", "A_pub", "T_B0", "S_alg_B0", "S_opC0_B0", "trunc_B0"]].copy()
    if policy_type == "P0":
        out["triggered"] = 0
        out["selected_stage"] = 1
        out["T_policy"] = out["T_B0"]
        out["S_alg_final"] = out["S_alg_B0"]
        out["S_opC0_final"] = out["S_opC0_B0"]
        out["trunc_terminal"] = out["trunc_B0"]
        return out

    assert retry_arm in RETRY_ARMS
    if policy_type == "P_U":
        trig = np.ones(len(df_traj), dtype=int)
    elif policy_type == "P_SEL":
        trig = df_traj["A_pub"].to_numpy(dtype=int)
    elif policy_type == "P_RISK":
        assert risk_scores is not None and tau is not None
        trig = ((df_traj["A_pub"].to_numpy(dtype=int) == 1) | (np.asarray(risk_scores, dtype=float) >= float(tau))).astype(int)
    else:
        raise ValueError(f"Política desconhecida: {policy_type}")

    r_col = f"rank_{retry_arm}"
    sec_col = f"sec_{retry_arm}"
    use_s2 = (trig == 1) & (~df_traj[sec_col].astype(bool)) & (df_traj[r_col] > df_traj["rank_B0"])

    out["triggered"] = trig
    out["selected_stage"] = np.where(use_s2, 2, 1)
    out["T_policy"] = df_traj["T_B0"] + trig * df_traj[f"T_{retry_arm}"]
    out["S_alg_final"] = np.where(use_s2, df_traj[f"S_alg_{retry_arm}"], df_traj["S_alg_B0"])
    out["S_opC0_final"] = np.where(use_s2, df_traj[f"S_opC0_{retry_arm}"], df_traj["S_opC0_B0"])
    out["trunc_terminal"] = np.where(use_s2, df_traj[f"trunc_{retry_arm}"], df_traj["trunc_B0"])
    # Decomposição exata de transição
    out["recovered"] = ((trig == 1) & (out["S_alg_B0"] == 0) & (out["S_alg_final"] == 1)).astype(int)
    out["regressed"] = ((trig == 1) & (out["S_alg_B0"] == 1) & (out["S_alg_final"] == 0)).astype(int)
    return out


def analyze_a1_iut_4comp(
    df_pi: pd.DataFrame,
    df_p0: pd.DataFrame,
    df_pu: pd.DataFrame,
    alpha_comp: float,
    p_min: float = 0.65,
    delta_gain: float = 0.03,
    delta_ni: float = 0.05,
    eps_save: float = 0.10,
    p_trunc_max: float = 0.12,
    observed_escapes: int = 0,
) -> dict[str, Any]:
    """Análise confirmatória pré-registrada A1 — IUT de 4 componentes por família (peso igual 1/G, df=G-1).
    Igualdade pertence a H0: rejeita SOMENTE se TODOS os 4 LCBs superarem estritamente (`> + 1e-12`) os limiares."""
    g_pi = df_pi.groupby("family_id").agg(p_star=("S_alg_final", "mean"), t_star=("T_policy", "mean"), tr=("trunc_terminal", "mean"), c0=("S_opC0_final", "mean"))
    g_p0 = df_p0.groupby("family_id").agg(p0=("S_alg_final", "mean"), t0=("T_policy", "mean"))
    g_pu = df_pu.groupby("family_id").agg(pu=("S_alg_final", "mean"), tu=("T_policy", "mean"))
    m = g_pi.join(g_p0, how="inner").join(g_pu, how="inner")
    G = len(m)
    assert G >= 2
    df_t = G - 1
    t_cal = float(stats.t.ppf(1.0 - alpha_comp, df=df_t))
    t_975 = float(stats.t.ppf(0.975, df=df_t))

    def _comp(vec: np.ndarray, thr: float) -> dict[str, Any]:
        mu = float(np.mean(vec))
        se = float(np.std(vec, ddof=1) / math.sqrt(G))
        lcb = mu - t_cal * se
        tstat = (mu - thr) / max(se, 1e-12)
        p1 = float(1.0 - stats.t.cdf(tstat, df=df_t))
        return {
            "estimate": round(mu, 6), "se": round(se, 6),
            "LCB_cal": round(lcb, 6), "threshold": thr,
            "strict_pass": bool(lcb > thr + 1e-12),
            "p_one_sided_display": "< 1e-16" if p1 < 1e-16 else f"{p1:.6g}",
            "p_one_sided": p1,
            "CI95_lo": round(mu - t_975 * se, 6), "CI95_hi": round(mu + t_975 * se, 6),
        }

    c_abs = _comp(m["p_star"].to_numpy(float), p_min)
    c_gain = _comp((m["p_star"] - m["p0"]).to_numpy(float), delta_gain)
    c_ni = _comp((m["p_star"] - m["pu"]).to_numpy(float), -delta_ni)
    c_save = _comp(((1.0 - eps_save) * m["tu"] - m["t_star"]).to_numpy(float), 0.0)

    iut_pass = c_abs["strict_pass"] and c_gain["strict_pass"] and c_ni["strict_pass"] and c_save["strict_pass"]
    p_trunc_term = float(df_pi["trunc_terminal"].mean())
    constraints_ok = (observed_escapes == 0) and (p_trunc_term <= p_trunc_max)
    rel_save_vs_pu = 1.0 - float(m["t_star"].mean()) / max(float(m["tu"].mean()), 1e-9)

    p_iut_max = max(c_abs["p_one_sided"], c_gain["p_one_sided"], c_ni["p_one_sided"], c_save["p_one_sided"])
    verdict = "AIE_POLICY_CONFIRMED_IN_SCOPE" if (iut_pass and constraints_ok) else "CONF_ANALYSIS_COMPLETE_A1_NOT_CONFIRMED"
    return {
        "G_families": G, "df": df_t, "alpha_comp": alpha_comp,
        "Q_abs_p_star_gt_065": c_abs,
        "Q_gain_star_minus_P0_gt_003": c_gain,
        "Q_NI_star_minus_PU_gt_m005": c_ni,
        "Q_save_vs_PU_ge_10pct": c_save,
        "rel_save_vs_PU_hat": round(rel_save_vs_pu, 5),
        "p_IUT_max": round(p_iut_max, 6),
        "iut_pass": iut_pass,
        "p_trunc_terminal": round(p_trunc_term, 5),
        "observed_escapes": observed_escapes,
        "p_op_C0_mean": round(float(m["c0"].mean()), 5),
        "constraints_ok": constraints_ok,
        "verdict": verdict,
    }


def analyze_a2_mechanisms_holm(df_traj: pd.DataFrame) -> dict[str, Any]:
    """A2 — Contrastes de mecanismo no subconjunto `A_pub = 1` (e versão ITT completa) com Holm (1979)
    sobre a família pré-especificada de 3 contrastes principais: R1−R2, R4−R3, R1−R0."""
    trig = df_traj[df_traj["A_pub"] == 1].copy()
    pairs = [("R1_INLINE", "R2_JSON"), ("R4_NEW_INLINE", "R3_RED_INLINE"), ("R1_INLINE", "R0_NODIAG")]

    def _run_block(sub: pd.DataFrame, scope: str) -> list[dict]:
        rows = []
        for a, b in pairs:
            fg = sub.groupby("family_id").apply(
                lambda g: pd.Series({
                    "dp": float((g[f"S_alg_final_{a}"] - g[f"S_alg_final_{b}"]).mean()),
                    "dt": float((g[f"T_total_{a}"] - g[f"T_total_{b}"]).mean()),
                }),
                include_groups=False,
            )
            G_eff = len(fg)
            if G_eff < 2:
                rows.append({"scope": scope, "contrast": f"{a} - {b}", "G_eff": G_eff, "p_two_sided": 1.0})
                continue
            dp = fg["dp"].to_numpy(float)
            dt = fg["dt"].to_numpy(float)
            mp, sep = float(dp.mean()), float(dp.std(ddof=1) / math.sqrt(G_eff))
            mt, set_ = float(dt.mean()), float(dt.std(ddof=1) / math.sqrt(G_eff))
            t975 = float(stats.t.ppf(0.975, df=G_eff - 1))
            tstat = mp / max(sep, 1e-12)
            p2 = float(2.0 * (1.0 - stats.t.cdf(abs(tstat), df=G_eff - 1)))
            rows.append({
                "scope": scope, "contrast": f"{a} - {b}", "G_eff": G_eff, "n_pairs": len(sub),
                "delta_p": round(mp, 5), "se_p": round(sep, 5),
                "CI95_lo": round(mp - t975 * sep, 5), "CI95_hi": round(mp + t975 * sep, 5),
                "p_two_sided": round(p2, 6), "delta_T": round(mt, 2), "se_T": round(set_, 2),
            })
        # Ajuste Holm (1979) nos 3 contrastes principais
        order = np.argsort([r["p_two_sided"] for r in rows])
        rmax = 0.0
        for rank, idx in enumerate(order):
            adj = min(1.0, (len(rows) - rank) * rows[idx]["p_two_sided"])
            rmax = max(rmax, adj)
            rows[idx]["p_holm_two_sided"] = round(rmax, 6)
        return rows

    return {
        "conditional_A_pub_eq_1": _run_block(trig, "CONDITIONAL_A_PUB_1"),
        "unconditional_ITT_all_trajectories": _run_block(df_traj, "UNCONDITIONAL_ITT"),
    }
