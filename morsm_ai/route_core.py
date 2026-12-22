"""MORSM-AI — núcleo da etapa 06-ROUTE (`morsm_ai.route_core`, v1.0.0). Módulo ADITIVO: não altera
aie_core, cascade_core, runner_v6 nem sandbox_v6.

Conteúdo (tudo determinístico, sem LLM):
- ramos físicos (S0, L0, L_RESTART, SL_CTX0, SL_CTX32, SL_CAP16/32/64, SL_FULL, LL_CTX0, LL_CTX32) e prompts;
- cápsula diagnóstica: inventário de fatos públicos, seleção por prefixo aninhado sob orçamento de tokens
  (bloco isolado E delta do prompt inteiro, em todos os contextos de uso), fallback verdadeiro;
- seletor terminal público (reusa aie_core: nunca escolhe inseguro; troca só se o rank público melhora);
- replay de políticas lógicas (custo lógico só das chamadas usadas pelo caminho);
- métricas familiares, margens IUT, estabilidade por bootstrap de famílias, contrastes com Holm;
- roteadores z_pre, validação cruzada aninhada por família e seleção de candidata/abstenção.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats

from morsm_ai import aie_core as aie

ROUTE_CORE_VERSION = "morsm_ai.route_core-1.0.0"
P_S_B, P_L_B = 1.54, 7.61  # parâmetros nominais (10^9) para o proxy PxT
CAP_S, CAP_L = 128, 192
TEMP, TOP_P = 0.10, 0.80
MODEL_S = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
MODEL_L = "qwen2.5-coder:7b"
DIGEST_L = "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364"

FIRST = ("S0", "L0")
SECOND_SL = ("SL_CTX0", "SL_CTX32", "SL_CAP16", "SL_CAP32", "SL_CAP64", "SL_FULL")
SECOND_LL = ("LL_CTX0", "LL_CTX32")
BRANCHES = ("S0", "L0", "L_RESTART") + SECOND_SL + SECOND_LL
CAPSULE_BUDGET = {"SL_CTX32": 32, "SL_CAP16": 16, "SL_CAP32": 32, "SL_CAP64": 64, "LL_CTX32": 32}
FOOTER = ("Output ONLY one Python code block with a single-return `def solve(xs):` "
          "using only built-in expressions (no imports, loops, or extra prose).")
CAPSULE_PREFIX = "Facts: "
CAPSULE_NONE = "Facts: none available.\n"
DEV_STATES = ("ROUTE_DEV_COMPLETE_NO_FEASIBLE_CANDIDATE", "ROUTE_DEV_COMPLETE_NOMINAL_ONLY_EXPLORATORY",
              "ROUTE_DEV_COMPLETE_CANDIDATE_PROPOSED_CONF_BLOCKED", "ROUTE_DEV_INCOMPLETE_BLOCKED")


# --------------------------------------------------------------------------- prompts e cápsulas
def base_prompt(case_gen: dict[str, Any]) -> str:
    """Enunciado base (idêntico byte a byte ao B0 do 05 / I0 do 03-R.B)."""
    return aie.build_stage1_prompt_b0(case_gen)


def _fv(v):
    return round(v, 4) if isinstance(v, float) else v


def _compact(v) -> str:
    return json.dumps(v, separators=(",", ":"))


def capsule_facts(case_gen: dict[str, Any], pub: dict[str, Any]) -> list[dict[str, str]]:
    """Inventário ordenado de fatos públicos verificáveis, em forma compacta (nunca oculto, nunca solução,
    nunca hint de LLM). Ordem fixa: status, 1º exemplo público falho, contrato (se violado), truncamento (se houve),
    requisito de comprimento geral, 2º e 3º exemplos falhos."""
    tests = case_gen["public"]["tests"]
    pp, pt = int(pub["public_passed"]), int(pub["public_total"])
    facts = [{"fact_id": "F1_status", "tipo": "status", "texto": f"{pp}/{pt} public tests pass."}]
    fails = [i for i in pub.get("fail_indices", []) if 0 <= i < pt]
    need = lambda t: f"Need solve({_compact(t['input'])})=={_compact(_fv(t['expected']))}."  # noqa: E731
    if fails:
        facts.append({"fact_id": "F2_fail1", "tipo": "exemplo_publico", "texto": need(tests[fails[0]])})
    if not (pub["extractable"] and pub["syntax_ok"] and pub["signature_ok"] and pub["supported"] and pub["c0_ok"]):
        facts.append({"fact_id": "F3_contract", "tipo": "contrato", "texto": "Use one return expression; no imports/loops."})
    if pub["truncated"]:
        facts.append({"fact_id": "F4_trunc", "tipo": "truncamento", "texto": "Output truncated; be brief."})
    facts.append({"fact_id": "F5_length", "tipo": "requisito_publico", "texto": "Any len(xs), not only 6."})
    for k, i in enumerate(fails[1:3], start=6):
        facts.append({"fact_id": f"F{k}_fail{k - 4}", "tipo": "exemplo_publico", "texto": need(tests[i])})
    return facts


def render_capsule(fact_texts: list[str]) -> str:
    return CAPSULE_PREFIX + " ".join(fact_texts) + "\n" if fact_texts else CAPSULE_NONE


def retry_prompt(case_gen: dict[str, Any], candidate: str | None, capsule: str | None) -> str:
    """Template comum dos ramos de segunda chamada (exceto L_RESTART e SL_FULL)."""
    s = base_prompt(case_gen) + "\n"
    if candidate is not None:
        s += f"Previous attempt:\n```python\n{candidate}\n```\n"
    if capsule is not None:
        s += capsule
    return s + FOOTER


def select_capsule(facts: list[dict[str, str]], budget: int, tok_len: Callable[[str], int],
                   contexts: list[Callable[[str | None], str]], tok_raw: Callable[[str], int]) -> dict[str, Any]:
    """Maior prefixo de fatos cujo bloco isolado (tokenizador de L, sem template) E cujo delta no prompt inteiro (em TODOS os contextos)
    cabem no orçamento. Prefixos garantem aninhamento 16 ⊆ 32 ⊆ 64. Sem filler; se nada couber,
    marcador verdadeiro de indisponibilidade (registrado)."""
    base_lens = [tok_len(ctx(None)) for ctx in contexts]
    best = None
    for k in range(1, len(facts) + 1):
        cap = render_capsule([f["texto"] for f in facts[:k]])
        alone = tok_raw(cap)
        deltas = [tok_len(ctx(cap)) - b for ctx, b in zip(contexts, base_lens)]
        if alone <= budget and max(deltas) <= budget:
            best = {"capsule": cap, "n_facts": k, "fact_ids": [f["fact_id"] for f in facts[:k]], "tokens_alone": alone,
                    "delta_max": max(deltas), "fallback": False, "cap_active": k < len(facts)}
        else:
            break
    if best is None:
        alone = tok_raw(CAPSULE_NONE)
        deltas = [tok_len(ctx(CAPSULE_NONE)) - b for ctx, b in zip(contexts, base_lens)]
        best = {"capsule": CAPSULE_NONE, "n_facts": 0, "fact_ids": [], "tokens_alone": alone, "delta_max": max(deltas),
                "fallback": True, "cap_active": True}
    best["budget"] = budget
    best["n_facts_available"] = len(facts)
    return best


def build_second_prompts(case_gen: dict[str, Any], pub_S: dict[str, Any] | None, pub_L: dict[str, Any] | None,
                         tok_len: Callable[[str], int], tok_raw: Callable[[str], int]) -> dict[str, dict[str, Any]]:
    """Prompts dos ramos de segunda chamada elegíveis. SL_* só se pub_S.A_pub=1; LL_* só se pub_L.A_pub=1.
    L_RESTART é sempre o enunciado base (mesmos bytes do L0; muda só a semente)."""
    out: dict[str, dict[str, Any]] = {"L_RESTART": {"prompt": base_prompt(case_gen), "capsule": None}}
    if pub_S is not None and int(pub_S["A_pub"]) == 1:
        cand = pub_S["sanitized_code"]
        facts = capsule_facts(case_gen, pub_S)
        ctx_with = lambda c: retry_prompt(case_gen, cand, c)  # noqa: E731
        ctx_wo = lambda c: retry_prompt(case_gen, None, c)  # noqa: E731
        c32 = select_capsule(facts, 32, tok_len, [ctx_with, ctx_wo], tok_raw)  # mesma cápsula em SL_CTX32 e SL_CAP32
        c16 = select_capsule(facts, 16, tok_len, [ctx_wo], tok_raw)
        c64 = select_capsule(facts, 64, tok_len, [ctx_wo], tok_raw)
        out["SL_CTX0"] = {"prompt": retry_prompt(case_gen, cand, None), "capsule": None}
        out["SL_CTX32"] = {"prompt": retry_prompt(case_gen, cand, c32["capsule"]), "capsule": c32}
        out["SL_CAP16"] = {"prompt": retry_prompt(case_gen, None, c16["capsule"]), "capsule": c16}
        out["SL_CAP32"] = {"prompt": retry_prompt(case_gen, None, c32["capsule"]), "capsule": c32}
        out["SL_CAP64"] = {"prompt": retry_prompt(case_gen, None, c64["capsule"]), "capsule": c64}
        out["SL_FULL"] = {"prompt": aie.build_retry_prompt_aie(case_gen, pub_S, "R1_INLINE")["prompt"], "capsule": None}
    if pub_L is not None and int(pub_L["A_pub"]) == 1:
        cand = pub_L["sanitized_code"]
        facts = capsule_facts(case_gen, pub_L)
        ctx_with = lambda c: retry_prompt(case_gen, cand, c)  # noqa: E731
        c32 = select_capsule(facts, 32, tok_len, [ctx_with], tok_raw)
        out["LL_CTX0"] = {"prompt": retry_prompt(case_gen, cand, None), "capsule": None}
        out["LL_CTX32"] = {"prompt": retry_prompt(case_gen, cand, c32["capsule"]), "capsule": c32}
    for b, d in out.items():
        d["prompt_sha256"] = aie.sha256_text(d["prompt"])
    return out


def select_terminal(pub_first: dict[str, Any], pub_second: dict[str, Any] | None) -> dict[str, Any]:
    """Seletor público congelado (05): nunca inseguro; segundo só se rank público estritamente maior."""
    return aie.select_final_candidate_public(pub_first, pub_second)


def rank_int(pub: dict[str, Any]) -> int:
    tup = aie.public_rank_tuple(pub)
    v = 0
    for x, base in zip(tup, (2, 2, 2, 100, 2, 2)):
        v = v * base + int(x)
    return v


# --------------------------------------------------------------------------- replay
def path_outcome(tt: pd.DataFrame, first: str, second: str | None, trigger: str) -> pd.DataFrame:
    """Desfecho ITT por trajetória de um caminho lógico.
    tt: tabela larga com colunas f'{b}__{campo}' (A, rank, sec, Y, C0, trunc, T, gen_s, pub_s, has).
    trigger: 'never' | 'if_fail' | 'always'. Custo lógico só das chamadas usadas."""
    n = len(tt)
    A1 = tt[f"{first}__A"].to_numpy(int)
    if second is None or trigger == "never":
        use2 = np.zeros(n, bool)
    elif trigger == "if_fail":
        use2 = A1 == 1
    elif trigger == "always":
        use2 = np.ones(n, bool)
    else:
        raise ValueError(trigger)
    if second is not None and use2.any():
        has = tt[f"{second}__has"].to_numpy(bool)
        if not has[use2].all():
            raise RuntimeError(f"COBERTURA: ramo {second} ausente em {int((use2 & ~has).sum())} trajetórias onde o caminho o exige")
    out = pd.DataFrame({"trajectory_id": tt["trajectory_id"], "family_id": tt["family_id"], "use2": use2.astype(int)})
    Y1, C01, tr1 = (tt[f"{first}__{c}"].to_numpy(float) for c in ("Y", "C0", "trunc"))
    if second is not None:
        r1, r2 = tt[f"{first}__rank"].to_numpy(float), tt[f"{second}__rank"].fillna(-1).to_numpy(float)
        sec2 = tt[f"{second}__sec"].fillna(1).to_numpy(bool)
        sel2 = use2 & (~sec2) & (r2 > r1)
        Y2, C02, tr2 = (tt[f"{second}__{c}"].fillna(0).to_numpy(float) for c in ("Y", "C0", "trunc"))
    else:
        sel2 = np.zeros(n, bool)
        Y2 = C02 = tr2 = np.zeros(n)
    out["sel2"] = sel2.astype(int)
    out["Y"] = np.where(sel2, Y2, Y1)
    out["C0"] = np.where(sel2, C02, C01)
    out["trunc"] = np.where(sel2, tr2, tr1)
    is_S = first == "S0"
    T1 = tt[f"{first}__T"].to_numpy(float)
    T2 = np.where(use2, tt[f"{second}__T"].fillna(0).to_numpy(float), 0.0) if second is not None else np.zeros(n)
    out["T_S"] = T1 if is_S else 0.0
    out["T_L"] = T2 + (0.0 if is_S else T1)
    out["T"] = out["T_S"] + out["T_L"]
    out["PxT"] = P_S_B * out["T_S"] + P_L_B * out["T_L"]
    decide = second is not None and trigger == "if_fail"
    lat = tt[f"{first}__gen_s"].to_numpy(float) + (tt[f"{first}__pub_s"].to_numpy(float) if decide else 0.0)
    if second is not None:
        lat = lat + np.where(use2, tt[f"{second}__gen_s"].fillna(0).to_numpy(float) + tt[f"{second}__pub_s"].fillna(0).to_numpy(float)
                             + (0.0 if decide else tt[f"{first}__pub_s"].to_numpy(float)), 0.0)
    out["lat"] = lat
    out["recovered"] = (use2 & (Y1 == 0) & (out["Y"].to_numpy() == 1)).astype(int)
    out["regressed"] = (use2 & (Y1 == 1) & (out["Y"].to_numpy() == 0)).astype(int)
    return out


FIXED_POLICIES: dict[str, tuple[str, str | None, str]] = {
    "P_S": ("S0", None, "never"), "P_L": ("L0", None, "never"),
    "P_LL_ALWAYS": ("L0", "L_RESTART", "always"),
    "P_LL_SEL_FRESH": ("L0", "L_RESTART", "if_fail"), "P_LL_SEL_CTX0": ("L0", "LL_CTX0", "if_fail"), "P_LL_SEL_CTX32": ("L0", "LL_CTX32", "if_fail"),
    "P_SL_SEL_FRESH": ("S0", "L_RESTART", "if_fail"),
    **{f"P_SL_SEL_{b[3:]}": ("S0", b, "if_fail") for b in SECOND_SL},
}


def route_outcome(tt: pd.DataFrame, R: np.ndarray, j_S: str | None, j_L: str | None, overhead_s: float) -> pd.DataFrame:
    """Política com rota prévia R (1 = L). Se S: S0 (+ j_S se A_S=1). Se L: L0 (+ j_L se A_L=1). Sem terceira chamada."""
    oS = path_outcome(tt, "S0", j_S, "if_fail" if j_S else "never")
    oL = path_outcome(tt, "L0", j_L, "if_fail" if j_L else "never")
    R = np.asarray(R, bool)
    out = oS.copy()
    for c in oS.columns:
        if c in ("trajectory_id", "family_id"):
            continue
        out[c] = np.where(R, oL[c].to_numpy(), oS[c].to_numpy())
    out["lat"] = out["lat"] + overhead_s
    out["route_L"] = R.astype(int)
    return out


# --------------------------------------------------------------------------- métricas e inferência familiar
def family_means(o: pd.DataFrame) -> pd.DataFrame:
    return o.groupby("family_id")[["Y", "C0", "T", "PxT", "lat", "trunc", "recovered", "regressed"]].mean()


def policy_summary(o: pd.DataFrame) -> dict[str, float]:
    fm = family_means(o)
    tot_S = float(o["Y"].sum())
    return {"p_alg": float(fm["Y"].mean()), "p_opC0": float(fm["C0"].mean()), "T": float(fm["T"].mean()), "PxT": float(fm["PxT"].mean()),
            "lat": float(fm["lat"].mean()), "trunc_terminal": float(fm["trunc"].mean()),
            "CPS_T": float(o["T"].sum() / tot_S) if tot_S else math.inf, "CPS_F": float(o["PxT"].sum() / tot_S) if tot_S else math.inf,
            "Q10": float(np.quantile(fm["Y"], 0.10, method="linear")), "frac_fam_lt_065": float((fm["Y"] < 0.65).mean()),
            "recovered": int(o["recovered"].sum()), "regressed": int(o["regressed"].sum()), "G": int(len(fm))}


def margins(fm_pi: pd.DataFrame, fm_S: pd.DataFrame, fm_L: pd.DataFrame) -> dict[str, np.ndarray]:
    """Vetores familiares das 4 componentes (positivo = passa)."""
    return {"Q_abs": fm_pi["Y"].to_numpy() - 0.65, "Q_gain": fm_pi["Y"].to_numpy() - fm_S["Y"].to_numpy() - 0.10,
            "Q_NI": fm_pi["Y"].to_numpy() - fm_L["Y"].to_numpy() + 0.05, "Q_save_nom": 0.8 * fm_L["PxT"].to_numpy() - fm_pi["PxT"].to_numpy()}


def margins_point(m: dict[str, np.ndarray]) -> dict[str, bool]:
    return {k: bool(v.mean() > 1e-12) for k, v in m.items()}


def boot_joint_fraction(m: dict[str, np.ndarray], B: int, seed: int) -> float:
    G = len(next(iter(m.values())))
    idx = np.random.default_rng(seed).integers(0, G, (B, G))
    ok = np.ones(B, bool)
    for v in m.values():
        ok &= v[idx].mean(axis=1) > 1e-12
    return float(ok.mean())


def lcb_triage(v: np.ndarray, alpha: float = 0.05) -> float:
    G = len(v)
    return float(v.mean() - stats.t.ppf(1 - alpha, G - 1) * v.std(ddof=1) / math.sqrt(G))


def holm(pvals: dict[str, float]) -> dict[str, float]:
    keys = sorted(pvals, key=lambda k: (pvals[k], k))
    m, prev, out = len(keys), 0.0, {}
    for i, k in enumerate(keys):
        prev = min(1.0, max(prev, (m - i) * pvals[k]))
        out[k] = prev
    return out


def paired_contrast(a: pd.DataFrame, b: pd.DataFrame, mask: np.ndarray | None, col: str = "Y") -> dict[str, Any]:
    """Diferença pareada por família (média das trajetórias elegíveis em cada família); t e IC 95 %."""
    d = pd.DataFrame({"family_id": a["family_id"], "d": a[col].to_numpy(float) - b[col].to_numpy(float)})
    if mask is not None:
        d = d[np.asarray(mask, bool)]
    fam = d.groupby("family_id")["d"].mean()
    G = len(fam)
    if G < 2:
        return {"G": G, "estimate": float("nan"), "se": float("nan"), "ci95": [float("nan")] * 2, "p": 1.0, "estimable": False}
    v = fam.to_numpy()
    se = v.std(ddof=1) / math.sqrt(G)
    t = stats.t.ppf(0.975, G - 1)
    p = float(stats.ttest_1samp(v, 0.0).pvalue) if se > 0 else 1.0
    return {"G": G, "estimate": float(v.mean()), "se": float(se), "ci95": [float(v.mean() - t * se), float(v.mean() + t * se)], "p": p,
            "estimable": True, "n_traj": int(len(d))}


RTE2_CONTRASTS = (("SL_CTX0", "L_RESTART"), ("SL_CTX32", "SL_CTX0"), ("SL_CAP32", "SL_CTX32"),
                  ("SL_CAP32", "SL_CAP16"), ("SL_CAP64", "SL_CAP32"), ("SL_CAP32", "SL_FULL"))
RTE3_CONTRASTS = (("P_LL_ALWAYS", "P_L"), ("P_LL_SEL_CTX32", "P_LL_SEL_CTX0"), ("P_SL_SEL_FRESH", "P_L"),
                  ("P_SL_SEL_FRESH", "P_LL_SEL_FRESH"), ("P_SL_SEL_CTX32", "P_LL_SEL_CTX32"))


def rte2_contrasts(tt: pd.DataFrame) -> list[dict[str, Any]]:
    """Qualidade terminal sob o mesmo estado S (A_S = 1), mesma seleção pública; Holm sobre os 6."""
    mask = tt["S0__A"].to_numpy(int) == 1
    res = []
    for a, b in RTE2_CONTRASTS:
        oa, ob = path_outcome(tt, "S0", a, "if_fail"), path_outcome(tt, "S0", b, "if_fail")
        r = paired_contrast(oa, ob, mask)
        rT = paired_contrast(oa, ob, mask, col="T")
        res.append({"contraste": f"{a} − {b}", **r, "dT_estimate": rT["estimate"], "dT_ci95": rT["ci95"]})
    ph = holm({r["contraste"]: (r["p"] if r["estimable"] else 1.0) for r in res})
    for r in res:
        r["p_holm"] = ph[r["contraste"]]
    return res


def rte3_contrasts(outs: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    res = []
    for a, b in RTE3_CONTRASTS:
        r = paired_contrast(outs[a], outs[b], None)
        res.append({"contraste": f"{a} − {b}", **r})
    ph = holm({r["contraste"]: (r["p"] if r["estimable"] else 1.0) for r in res})
    for r in res:
        r["p_holm"] = ph[r["contraste"]]
    return res


# --------------------------------------------------------------------------- roteadores e validação cruzada aninhada
@dataclass(frozen=True)
class RouterSpec:
    model: str      # "const" | "logit_C0.1" | "logit_C1" | "logit_C10"
    lam: float
    j_S: str | None  # None = rota direta; senão ramo SL_CAP16/32/64
    j_L: str | None  # None = STOP; "LL_CTX32"

    @property
    def id(self) -> str:
        kind = "DIRECT" if self.j_S is None and self.j_L is None else "HYBRID"
        return f"P_ROUTE_{kind}[{self.model},lam={self.lam},jS={self.j_S or '-'},jL={self.j_L or 'STOP'}]"

    @property
    def complexity(self) -> tuple[int, int]:
        return (0 if (self.j_S is None and self.j_L is None) else 1, 0 if self.model == "const" else 1)


ROUTER_MODELS = ("const", "logit_C0.1", "logit_C1", "logit_C10")
LAMBDAS = (0.25, 0.5, 1.0, 2.0)


def router_menu() -> list[RouterSpec]:
    menu = [RouterSpec(m, l, None, None) for m in ROUTER_MODELS for l in LAMBDAS]
    menu += [RouterSpec(m, l, j, jl) for m in ROUTER_MODELS for l in LAMBDAS for j in ("SL_CAP16", "SL_CAP32", "SL_CAP64") for jl in (None, "LL_CTX32")]
    return menu


def _fit_predict_p(model: str, Ztr: np.ndarray, ytr: np.ndarray, Zte: np.ndarray, clip: float = 0.01) -> np.ndarray:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    if model == "const" or len(np.unique(ytr)) < 2:
        return np.full(len(Zte), float(np.clip(ytr.mean(), clip, 1 - clip)))
    C = float(model.split("_C")[1])
    sc = StandardScaler().fit(Ztr)
    keep = sc.scale_ > 0
    lr = LogisticRegression(C=C, max_iter=5000).fit(sc.transform(Ztr)[:, keep], ytr)
    return np.clip(lr.predict_proba(sc.transform(Zte)[:, keep])[:, 1], clip, 1 - clip)


_FIT_CACHE: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}


def router_decision(spec: RouterSpec, Z: np.ndarray, tt: pd.DataFrame, train: np.ndarray, test: np.ndarray) -> dict[str, np.ndarray]:
    """Treina p_S, p_L (y = S_alg oculto de S0/L0) e custos constantes só no treino; decide R no teste.
    Cache exato por (modelo, dados, partição): λ, j_S e j_L não alteram o ajuste."""
    yS, yL = tt["S0__Y"].to_numpy(float), tt["L0__Y"].to_numpy(float)
    key = (spec.model, hash(Z.tobytes()), hash(yS.tobytes()), hash(yL.tobytes()), hash(np.asarray(train).tobytes()), hash(np.asarray(test).tobytes()))
    if key not in _FIT_CACHE:
        _FIT_CACHE[key] = (_fit_predict_p(spec.model, Z[train], yS[train], Z[test]), _fit_predict_p(spec.model, Z[train], yL[train], Z[test]))
    pS, pL = _FIT_CACHE[key]
    FS, FL = P_S_B * tt["S0__T"].to_numpy(float), P_L_B * tt["L0__T"].to_numpy(float)
    c = (FL[train].mean() - FS[train].mean()) / FL[train].mean()
    score = (pL - pS) - spec.lam * c
    return {"R": score > 0, "pS": pS, "pL": pL, "score": score}


def grouped_folds(families: pd.Series, archetype: pd.Series, k: int, seed: int) -> np.ndarray:
    """Folds por família, balanceados por arquétipo (round-robin após embaralhamento congelado)."""
    fam = pd.DataFrame({"f": families, "a": archetype}).drop_duplicates("f").sort_values("f")
    rng = np.random.default_rng(seed)
    assign = {}
    offset = 0
    for a, g in fam.groupby("a", sort=True):
        fs = list(g["f"])
        rng.shuffle(fs)
        for i, f in enumerate(fs):
            assign[f] = (i + offset) % k
        offset += len(fs)
    return families.map(assign).to_numpy()


def evaluate_spec_oof(spec: RouterSpec, Z: np.ndarray, tt: pd.DataFrame, folds: np.ndarray, rows: np.ndarray, overhead_s: float) -> pd.DataFrame:
    """Desfecho OOF da política (treino em folds ≠ k dentro de `rows`, teste no fold k)."""
    R = np.zeros(len(tt), bool)
    for k in np.unique(folds[rows]):
        te = rows & (folds == k)
        tr = rows & (folds != k)
        R[te] = router_decision(spec, Z, tt, tr, te)["R"]
    o = route_outcome(tt, R, spec.j_S, spec.j_L, overhead_s)
    return o[rows].reset_index(drop=True)


def viability(o: pd.DataFrame, oS: pd.DataFrame, oL: pd.DataFrame, B: int, seed: int) -> dict[str, Any]:
    fp, fS, fL = family_means(o), family_means(oS), family_means(oL)
    m = margins(fp, fS, fL)
    mp = margins_point(m)
    s, sL = policy_summary(o), policy_summary(oL)
    boot = boot_joint_fraction(m, B, seed)
    nominal = all(mp.values()) and boot >= 0.70 and s["trunc_terminal"] <= 0.12
    global_ok = nominal and s["T"] <= sL["T"] + 1e-12 and s["lat"] <= sL["lat"] + 1e-12
    return {**s, **{f"pt_{k}": v for k, v in mp.items()}, **{f"m_{k}": float(v.mean()) for k, v in m.items()},
            "boot_joint": boot, "nominal_ok": nominal, "global_ok": global_ok}


def choose(cands: list[tuple[RouterSpec, dict[str, Any]]]) -> tuple[RouterSpec | None, str]:
    """Regra congelada: global antes de nominal; min CPS_F; desempate direta<híbrida, const<logit, menor T,
    menor latência, ID lexicográfico (tolerância 1e-12)."""
    for level in ("global_ok", "nominal_ok"):
        ok = [(s, v) for s, v in cands if v[level]]
        if ok:
            ok.sort(key=lambda sv: (round(sv[1]["CPS_F"], 12), sv[0].complexity, round(sv[1]["T"], 12), round(sv[1]["lat"], 12), sv[0].id))
            return ok[0][0], level
    return None, "none"


def terminal_state(level: str) -> str:
    return {"global_ok": DEV_STATES[2], "nominal_ok": DEV_STATES[1], "none": DEV_STATES[0]}[level]


def dev_label_guard(state: str) -> str:
    """Nenhum estado de DEV pode usar rótulo CONF."""
    if "CONF_COMPLETE" in state or state.startswith("CONF") or state not in DEV_STATES:
        raise ValueError(f"estado DEV inválido: {state}")
    return state


def calibration(y: np.ndarray, p: np.ndarray, y_train_mean: float) -> dict[str, float]:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    p = np.clip(p, 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    b0 = float(np.mean((np.clip(y_train_mean, 1e-6, 1 - 1e-6) - y) ** 2))
    lg = np.log(p / (1 - p)).reshape(-1, 1)
    slope = float(LogisticRegression(C=np.inf, max_iter=5000).fit(lg, y).coef_[0, 0]) if len(np.unique(y)) == 2 else float("nan")
    return {"brier": brier, "brier_const": b0, "BSS": 1 - brier / b0 if b0 > 0 else float("nan"),
            "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "bias": float(np.mean(p - y)), "cox_slope": slope,
            "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan")}
