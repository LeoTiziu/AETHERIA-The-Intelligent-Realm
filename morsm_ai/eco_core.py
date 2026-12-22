"""MORSM-AI — núcleo da etapa 07-ECO (`morsm_ai.eco_core`, v1.0.0). Módulo ADITIVO: não altera
route_core, aie_core, cascade_core, runner_v6 nem sandbox_v6.

Conteúdo (determinístico, sem LLM):
- renderizadores dos braços do fatorial 2^3 (A serialização, B diretiva de concisão, C teto de saída) e do
  controle de redundância E_RED; E000 é byte a byte o prompt L0 do 06 (route_core.base_prompt);
- inventário de proposições públicas e verificação de compressão sem perda de requisitos;
- chamada única ao 7B local com o mesmo payload do 05/06 (só num_predict varia) e telemetria completa;
- métricas familiares, margens IUT de triagem, efeitos fatoriais, Holm, bootstrap estratificado por arquétipo,
  CPS, Pareto, regra de candidatura congelada, seleção OOF por família e logit com erro-padrão de cluster.
"""
from __future__ import annotations

import itertools
import json
import math
import re
import time
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats

from morsm_ai import route_core as rc

ECO_CORE_VERSION = "morsm_ai.eco_core-1.0.0"
MODEL_L, DIGEST_L = rc.MODEL_L, rc.DIGEST_L
TEMP, TOP_P = rc.TEMP, rc.TOP_P
SYSTEM_MSG = "You are Qwen, created by Alibaba Cloud. You are a helpful assistant."
NUM_CTX = 2048
CAP0 = rc.CAP_L          # 192, teto histórico do L0
CAP1 = 64                # teto reduzido; regra offline em e3 (>= 95 % das saídas suficientes cabem)
CONTRACT_C0 = "Return only the corrected Python function `def solve(xs):` with a single `return` statement."
B1_TEXT = " No explanation."
A1_CONTRACT = "Output only the Python `def solve(xs):`, one `return`."

FACTORS = ("A", "B", "C")
ARMS_FACTORIAL: dict[str, tuple[int, int, int]] = {
    "E000": (0, 0, 0), "E100": (1, 0, 0), "E010": (0, 1, 0), "E001": (0, 0, 1),
    "E110": (1, 1, 0), "E101": (1, 0, 1), "E011": (0, 1, 1), "E111": (1, 1, 1)}
ARM_RED = "E_RED"
ARMS = tuple(ARMS_FACTORIAL) + (ARM_RED,)
BASELINE = "E000"
CANDIDATES = tuple(a for a in ARMS_FACTORIAL if a != BASELINE)   # menu fechado: 7 braços; E_RED nunca é candidato
EFFECTS = ("A", "B", "C", "AB", "AC", "BC", "ABC")
DEV_STATES = ("ECO_DEV_GLOBAL_CANDIDATE_EXPERIMENTAL", "ECO_DEV_CANDIDATE_SELECTION_UNSTABLE", "ECO_DEV_INFORMACIONAL_ONLY",
              "ECO_DEV_COMPLETE_NO_FEASIBLE_CANDIDATE", "ECO_DEV_PARTIAL_NO_PROMOTION")
P_MIN, DELTA_NI, SAVE = 0.65, 0.05, 0.20
TRUNC_MAX, STAB_MIN, TOL = 0.12, 0.70, 1e-12

# --------------------------------------------------------------------------- compressão do requisito
NUM_WORDS = (("twice", "2×"), ("three times", "3×"), ("four times", "4×"), ("five times", "5×"), ("six times", "6×"))


def req_body(requirement: str) -> str:
    """'Return X.' -> 'X' (o corpus 07 sempre usa essa forma; qualquer outra é erro de corpus)."""
    if not (requirement.startswith("Return ") and requirement.endswith(".")):
        raise ValueError(f"requisito fora do padrão: {requirement!r}")
    return requirement[len("Return "):-1]


def compress_body(body: str) -> str:
    """Regras fechadas e reversíveis por normalização: palavras numéricas multiplicativas -> dígito com ×;
    remoção do artigo 'the'. Nenhuma outra alteração (operadores, operandos, vírgulas e ordem intactos)."""
    s = body
    for w, d in NUM_WORDS:
        s = re.sub(r"\b" + w + r"\b", d, s)
    s = re.sub(r"\bthe\s+", "", s)
    return s


def normalize_body(s: str) -> str:
    """Forma canônica para provar que A0 e A1 diferem só pelas regras de compress_body."""
    s = s.lower()
    for w, d in NUM_WORDS:
        s = s.replace(d.lower(), w)
    s = re.sub(r"\bthe\b", " ", s)
    return " ".join(s.split())


# --------------------------------------------------------------------------- renderizadores
def render_A0(case: dict[str, Any], b: int) -> str:
    """A0: enunciado original do L0 (idêntico a route_core.base_prompt quando b=0)."""
    contract = CONTRACT_C0 + (B1_TEXT if b else "")
    return f"Task: {case['requirement']}\n{contract}\nInitial buggy implementation:\n{case['initial']}"


def render_A1(case: dict[str, Any], b: int, red: str = "") -> str:
    """A1: invólucro compacto, mesmo requisito (compressão por regra), mesmo código inicial byte a byte."""
    head = f"Fix to return {compress_body(req_body(case['requirement']))}. {A1_CONTRACT}" + (B1_TEXT if b else "")
    if red:
        head += " " + red
    return f"{head}\n{case['initial']}"


def red_fragments(case: dict[str, Any]) -> list[tuple[str, str]]:
    """Fragmentos de redundância: só reformulam fatos JÁ presentes em A1 (requisito, assinatura, linguagem,
    retorno único, saída só a função, tarefa de correção). Ordem fixa."""
    body_c = compress_body(req_body(case["requirement"]))
    return [("R_goal", f"Goal: return {body_c}."), ("R_sig", "Signature: `def solve(xs):`."), ("R_lang", "Language: Python."),
            ("R_ret", "Exactly one `return`."), ("R_only", "Output: function only."), ("R_fix", "Task: fix the code.")]


def match_red(case: dict[str, Any], tok_len: Callable[[str], int], tol: int = 3) -> dict[str, Any]:
    """Subconjunto (ordem preservada) de fragmentos que leva o T_in integral de E_RED mais perto do E000.
    Desempate: menor |Δ|, menos fragmentos, menor tupla de índices. Contagem do prompt inteiro (não soma de partes)."""
    target = tok_len(render_A0(case, 0))
    frags = red_fragments(case)
    best = None
    for k in range(1, len(frags) + 1):
        for idx in itertools.combinations(range(len(frags)), k):
            txt = " ".join(frags[i][1] for i in idx)
            d = tok_len(render_A1(case, 0, txt)) - target
            key = (abs(d), k, idx)
            if best is None or key < best[0]:
                best = (key, idx, txt, d)
    (_, k, _), idx, txt, d = best
    return {"fragment_ids": [frags[i][0] for i in idx], "red_text": txt, "delta_tokens": int(d), "within_tol": abs(d) <= tol,
            "T_in_target_E000": int(target)}


def render(case: dict[str, Any], arm: str, red_text: str | None = None) -> tuple[str, int]:
    """(prompt, cap) do braço. E_RED exige red_text congelado (de match_red)."""
    if arm == ARM_RED:
        if not red_text:
            raise ValueError("E_RED exige red_text congelado")
        return render_A1(case, 0, red_text), CAP0
    a, b, c = ARMS_FACTORIAL[arm]
    prompt = render_A1(case, b) if a else render_A0(case, b)
    return prompt, (CAP1 if c else CAP0)


# --------------------------------------------------------------------------- inventário de proposições
ALLOWED_WRAPPER_WORDS = set("""task return only the corrected python function def solve xs with a single statement initial buggy implementation
fix to output one no explanation goal signature language exactly code function""".split())


def inventory(prompt: str, case: dict[str, Any], arm: str) -> dict[str, Any]:
    """Proposições públicas exigidas em TODOS os braços. Retorna verificação por proposição e o vocabulário extra.
    Limite: equivalência semântica de linguagem natural não é provada por máquina; aqui se prova que as
    diferenças estão restritas às regras declaradas."""
    a = ARMS_FACTORIAL[arm][0] if arm != ARM_RED else 1
    b = ARMS_FACTORIAL[arm][1] if arm != ARM_RED else 0
    body0 = req_body(case["requirement"])
    chk = {
        "P1_reparo": ("corrected" in prompt and "buggy" in prompt) if not a else prompt.startswith("Fix to return "),
        "P2_requisito": (f"Task: {case['requirement']}\n" in prompt) if not a else
        normalize_body(prompt.split("\n", 1)[0][len("Fix to return "):].split(". ", 1)[0]) == normalize_body(body0),
        "P3_somente_funcao": "only" in prompt,
        "P4_python": "Python" in prompt,
        "P5_assinatura": "`def solve(xs):`" in prompt,
        "P6_retorno_unico": ("single `return` statement" in prompt) if not a else ("one `return`" in prompt),
        "P7_codigo_inicial_verbatim": prompt.endswith("\n" + case["initial"]),
        "P8_concisao": (B1_TEXT.strip() in prompt) == bool(b),
    }
    head = prompt[: len(prompt) - len(case["initial"])]
    words = set(re.findall(r"[a-z]+", head.lower()))
    req_words = set(re.findall(r"[a-z]+", body0.lower()))
    extra = sorted(words - ALLOWED_WRAPPER_WORDS - req_words)
    return {"checks": chk, "all_ok": all(chk.values()), "extra_words": extra}


# --------------------------------------------------------------------------- chamada ao 7B (perfil do 05/06)
def ollama_payload(prompt: str, cap: int, seed: int, keep_alive: str = "15m") -> dict[str, Any]:
    return {"model": MODEL_L, "messages": [{"role": "system", "content": SYSTEM_MSG}, {"role": "user", "content": prompt}],
            "stream": False, "keep_alive": keep_alive,
            "options": {"temperature": float(TEMP), "top_p": float(TOP_P), "top_k": 0, "repeat_penalty": 1.0, "num_predict": int(cap),
                        "num_ctx": NUM_CTX, "seed": int(seed)}}


def generate(prompt: str, cap: int, seed: int, post: Callable[[str, dict, float], dict] | None = None) -> dict[str, Any]:
    """Uma chamada /api/chat. Telemetria: wall monotônico, durações do runtime, contadores de tokens."""
    from morsm_ai import cascade_core as cc
    post = post or (lambda ep, pl, to: cc.ollama_post(ep, pl, timeout_s=to))
    t0 = time.monotonic()
    data = post("/api/chat", ollama_payload(prompt, cap, seed), 180.0)
    wall = time.monotonic() - t0
    t_out = int(data.get("eval_count", 0))
    done = str(data.get("done_reason", ""))
    trunc = done == "length" or (t_out >= int(cap) and done != "stop")
    ns = lambda k: float(data.get(k, 0) or 0) / 1e9  # noqa: E731
    return {"response": data.get("message", {}).get("content", ""), "T_in_runtime": int(data.get("prompt_eval_count", 0)), "T_out": t_out,
            "truncated": bool(trunc), "finish_reason": done, "wall_s": round(wall, 6), "total_duration_s": round(ns("total_duration"), 6),
            "load_duration_s": round(ns("load_duration"), 6), "prompt_eval_duration_s": round(ns("prompt_eval_duration"), 6),
            "eval_duration_s": round(ns("eval_duration"), 6), "infra_status": "OK"}


# --------------------------------------------------------------------------- estatística familiar
def t_summary(v: np.ndarray) -> dict[str, Any]:
    """Média de vetor familiar, IC 95 % bilateral t, LCB 95 % unilateral (triagem), p bilateral contra 0."""
    v = np.asarray(v, float)
    G = len(v)
    m = float(v.mean()) if G else float("nan")
    if G < 2:
        return {"G": G, "mean": m, "sd": float("nan"), "se": float("nan"), "df": G - 1, "ci95": [float("nan")] * 2, "lcb95": float("nan"),
                "p": float("nan"), "degenerate": True}
    sd = float(v.std(ddof=1))
    se = sd / math.sqrt(G)
    if se == 0:
        return {"G": G, "mean": m, "sd": 0.0, "se": 0.0, "df": G - 1, "ci95": [m, m], "lcb95": m, "p": float("nan"), "degenerate": True}
    t2, t1 = stats.t.ppf(0.975, G - 1), stats.t.ppf(0.95, G - 1)
    p = float(2 * stats.t.sf(abs(m / se), G - 1))
    return {"G": G, "mean": m, "sd": sd, "se": se, "df": G - 1, "ci95": [m - t2 * se, m + t2 * se], "lcb95": m - t1 * se, "p": p, "degenerate": False}


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """Holm com família fixa; p não estimável entra como 1 (conservador)."""
    return rc.holm({k: (1.0 if (v is None or not np.isfinite(v)) else float(v)) for k, v in pvals.items()})


def p_display(p: float) -> str:
    if p is None or not np.isfinite(p):
        return "ND"
    return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def family_arm_table(long: pd.DataFrame) -> pd.DataFrame:
    """Médias por família × braço (pesos iguais dentro da família)."""
    cols = ["Y", "C0", "C1", "trunc", "T_in", "T_out", "T", "lat"]
    return long.groupby(["family_id", "arm"])[cols].mean().reset_index()


def wide(fam: pd.DataFrame, col: str) -> pd.DataFrame:
    return fam.pivot(index="family_id", columns="arm", values=col).sort_index()


def arm_summary(long: pd.DataFrame, arm: str) -> dict[str, Any]:
    g = long[long.arm == arm]
    fm = g.groupby("family_id")[["Y", "C0", "C1", "trunc", "T_in", "T_out", "T", "lat"]].mean()
    p, T = float(fm["Y"].mean()), float(fm["T"].mean())
    q = np.quantile(fm["Y"], [0.10, 0.25, 0.5, 0.75], method="linear")
    return {"arm": arm, "G": int(len(fm)), "n": int(len(g)), "p_alg": p, "p_opC0": float(fm["C0"].mean()), "p_opC1": float(fm["C1"].mean()),
            "T_in": float(fm["T_in"].mean()), "T_out": float(fm["T_out"].mean()), "T": T, "lat": float(fm["lat"].mean()),
            "trunc": float(fm["trunc"].mean()), "CPS_T": (T / p) if p > 0 else math.inf, "succ_per_1000": 1000 * p / T if T > 0 else float("nan"),
            "Q10": float(q[0]), "Q25": float(q[1]), "mediana": float(q[2]), "IQR": float(q[3] - q[1]), "sd_fam": float(fm["Y"].std(ddof=1)),
            "pior_familia": float(fm["Y"].min()), "frac_fam_lt_065": float((fm["Y"] < P_MIN).mean()),
            "lat_p50": float(np.quantile(g["lat"], 0.5)), "lat_p90": float(np.quantile(g["lat"], 0.9)), "lat_p95": float(np.quantile(g["lat"], 0.95))}


def margin_vectors(fam: pd.DataFrame, arm: str, c1_distinct: bool) -> dict[str, np.ndarray]:
    """Componentes familiares (positivo = passa): m_abs, m_NI, m_T e guardas de conformidade."""
    P, T, C0, C1 = wide(fam, "Y"), wide(fam, "T"), wide(fam, "C0"), wide(fam, "C1")
    out = {"m_abs": (P[arm] - P_MIN).to_numpy(), "m_NI": (P[arm] - P[BASELINE] + DELTA_NI).to_numpy(),
           "m_T": ((1 - SAVE) * T[BASELINE] - T[arm]).to_numpy(), "g_C0": (C0[arm] - C0[BASELINE] + DELTA_NI).to_numpy()}
    if c1_distinct:
        out["g_C1"] = (C1[arm] - C1[BASELINE] + DELTA_NI).to_numpy()
    return out


def stratified_boot_index(strata: np.ndarray, B: int, seed: int) -> np.ndarray:
    """Índices (B × G) reamostrando famílias inteiras dentro de cada arquétipo (preserva a mistura de arquétipos)."""
    rng = np.random.default_rng(seed)
    strata = np.asarray(strata)
    groups = [np.where(strata == s)[0] for s in sorted(set(strata.tolist()))]
    return np.concatenate([g[rng.integers(0, len(g), (B, len(g)))] for g in groups], axis=1)


def joint_stability(m: dict[str, np.ndarray], idx: np.ndarray) -> float:
    ok = np.ones(idx.shape[0], bool)
    for v in m.values():
        ok &= v[idx].mean(axis=1) > TOL
    return float(ok.mean())


def factorial_signs(arm: str) -> dict[str, int]:
    a, b, c = (2 * x - 1 for x in ARMS_FACTORIAL[arm])
    return {"A": a, "B": b, "C": c, "AB": a * b, "AC": a * c, "BC": b * c, "ABC": a * b * c}


def factorial_effects(W: pd.DataFrame) -> dict[str, np.ndarray]:
    """Efeito por família = (1/4) Σ_8 sinal × resposta (= média nível 1 − média nível 0 = 2 × coeficiente codificado)."""
    eff = {e: np.zeros(len(W)) for e in EFFECTS}
    for arm in ARMS_FACTORIAL:
        s = factorial_signs(arm)
        for e in EFFECTS:
            eff[e] = eff[e] + s[e] * W[arm].to_numpy(float)
    return {e: v / 4.0 for e, v in eff.items()}


def pareto_mask(points: np.ndarray, senses: list[int]) -> np.ndarray:
    """Não dominados (senses: +1 maximizar, −1 minimizar). Igualdade em todas as dimensões não domina."""
    A = points * np.asarray(senses, float)
    n = len(A)
    dom = np.zeros(n, bool)
    for i in range(n):
        for j in range(n):
            if i != j and (A[j] >= A[i] - TOL).all() and (A[j] > A[i] + TOL).any():
                dom[i] = True
                break
    return ~dom


def n_active(arm: str) -> int:
    return sum(ARMS_FACTORIAL[arm]) if arm in ARMS_FACTORIAL else 99


def evaluate_candidates(long: pd.DataFrame, families: list[str] | None, strata_map: dict[str, str], B: int, seed: int,
                        c1_distinct: bool, tech_ok: dict[str, bool]) -> pd.DataFrame:
    """Regra congelada (seção 9.5) aplicada às famílias dadas. Uma linha por candidato."""
    lg = long if families is None else long[long.family_id.isin(families)]
    fam = family_arm_table(lg)
    fams = sorted(fam.family_id.unique())
    idx = stratified_boot_index(np.array([strata_map[f] for f in fams]), B, seed)
    base = arm_summary(lg, BASELINE)
    rows = []
    for arm in CANDIDATES:
        s = arm_summary(lg, arm)
        m = margin_vectors(fam, arm, c1_distinct)
        pt = {k: bool(v.mean() > TOL) for k, v in m.items()}
        stab = joint_stability(m, idx)
        t_ok = bool(tech_ok.get(arm, False)) and s["trunc"] <= TRUNC_MAX + TOL
        info = t_ok and all(pt.values()) and stab >= STAB_MIN
        glob = info and s["lat"] <= base["lat"] + TOL
        rows.append({**s, **{f"pt_{k}": v for k, v in pt.items()}, **{f"mean_{k}": float(v.mean()) for k, v in m.items()},
                     **{f"lcb95_{k}": t_summary(v)["lcb95"] for k, v in m.items()}, "stab_joint": stab, "tech_ok": t_ok,
                     "info_ok": info, "global_ok": glob, "economia_rel_T": 1 - s["T"] / base["T"], "n_ativos": n_active(arm)})
    return pd.DataFrame(rows)


def choose(cands: pd.DataFrame) -> tuple[str | None, str]:
    """Global antes de INFO_ONLY; min CPS_T; desempate menor T, maior p, maior Q10, menos fatores ativos, ID (tol 1e-12)."""
    for level in ("global_ok", "info_ok"):
        ok = cands[cands[level]]
        if len(ok):
            key = ok.apply(lambda r: (round(r.CPS_T, 12), round(r["T"], 12), -round(r.p_alg, 12), -round(r.Q10, 12), r.n_ativos, r.arm), axis=1)
            return ok.loc[key.sort_values().index[0], "arm"], ("global" if level == "global_ok" else "info")
    return None, "none"


def terminal_state(level: str, oof_ok: bool | None, partial: bool = False) -> str:
    if partial:
        return DEV_STATES[4]
    if level == "global":
        return DEV_STATES[0] if oof_ok else DEV_STATES[1]
    if level == "info":
        return DEV_STATES[2]
    return DEV_STATES[3]


def dev_label_guard(state: str) -> str:
    if state not in DEV_STATES or "CONF" in state:
        raise ValueError(f"estado DEV inválido: {state}")
    return state


def oof_selection(long: pd.DataFrame, strata_map: dict[str, str], folds: dict[str, int], B: int, seed: int, c1_distinct: bool,
                  tech_ok: dict[str, bool]) -> dict[str, Any]:
    """Processo de seleção: regra aplicada só às famílias de treino de cada fold; braço escolhido (ou E000 de fallback)
    aplicado às famílias retidas usando os desfechos já coletados (sem chamadas novas)."""
    rows, parts = [], []
    for k in sorted(set(folds.values())):
        te = sorted(f for f, v in folds.items() if v == k)
        tr = sorted(f for f, v in folds.items() if v != k)
        c = evaluate_candidates(long, tr, strata_map, B, seed + 1 + k, c1_distinct, tech_ok)
        arm, lv = choose(c)
        used = arm if lv == "global" else BASELINE
        rows.append({"fold": k, "familias_teste": ",".join(te), "escolha": arm, "nivel": lv, "aplicado": used})
        g = long[(long.family_id.isin(te)) & (long.arm == used)].copy()
        g["arm"] = "OOF_PROCESS"
        b = long[(long.family_id.isin(te)) & (long.arm == BASELINE)]
        parts += [g, b]
    comp = pd.concat(parts, ignore_index=True)
    fam = family_arm_table(comp)
    m = margin_vectors(fam, "OOF_PROCESS", False)
    s = arm_summary(comp, "OOF_PROCESS")
    pt = {k: bool(v.mean() > TOL) for k, v in m.items()}
    return {"folds": rows, "summary": s, "margins_point": pt, "margins_mean": {k: float(v.mean()) for k, v in m.items()},
            "oof_ok": all(pt[k] for k in ("m_abs", "m_NI", "m_T")), "n_fallback": sum(r["aplicado"] == BASELINE for r in rows)}


def cluster_logit(df: pd.DataFrame, y: str, xcols: list[str], cluster: str) -> pd.DataFrame:
    """Logit sem penalidade (IRLS) com erro-padrão sanduíche por cluster (equivale a GEE de independência) e
    correção de pequena amostra G/(G−1). Secundário/explicativo; separação reportada."""
    X = np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in xcols])
    yv = df[y].to_numpy(float)
    beta = np.zeros(X.shape[1])
    converged = False
    for _ in range(100):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1 / (1 + np.exp(-eta))
        W = mu * (1 - mu)
        H = X.T @ (X * W[:, None])
        try:
            step = np.linalg.solve(H, X.T @ (yv - mu))
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-10:
            converged = True
            break
    eta = np.clip(X @ beta, -30, 30)
    mu = 1 / (1 + np.exp(-eta))
    H = X.T @ (X * (mu * (1 - mu))[:, None])
    Hinv = np.linalg.pinv(H)
    meat = np.zeros_like(H)
    cl = df[cluster].to_numpy()
    G = len(np.unique(cl))
    for g in np.unique(cl):
        s = X[cl == g].T @ (yv[cl == g] - mu[cl == g])
        meat += np.outer(s, s)
    V = Hinv @ meat @ Hinv * G / (G - 1)
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    tcrit = stats.t.ppf(0.975, G - 1)
    names = ["intercepto"] + xcols
    return pd.DataFrame({"termo": names, "coef": beta, "se_cluster": se, "ci95_lo": beta - tcrit * se, "ci95_hi": beta + tcrit * se,
                         "p": 2 * stats.t.sf(np.abs(beta / np.where(se > 0, se, np.nan)), G - 1), "G": G, "convergiu": converged,
                         "separacao_suspeita": bool(np.any(np.abs(beta) > 15))})


def physical_key(split: str, case_id: str, replica: int, prompt: str, cap: int, seed: int) -> str:
    """Identidade física exata (perfil fixo): mesma chave = mesma chamada. Sem dedup entre casos/sementes."""
    import hashlib
    payload = json.dumps(ollama_payload(prompt, cap, seed), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"{split}|{case_id}|{replica}|{DIGEST_L}|{payload}".encode("utf-8")).hexdigest()
