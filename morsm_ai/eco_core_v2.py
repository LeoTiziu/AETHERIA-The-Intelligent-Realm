"""MORSM-AI — núcleo da etapa 07-ECO v2 (`morsm_ai.eco_core_v2`, v2.0.0). Módulo ADITIVO: não altera
eco_core (v1, congelado no FREEZE_ECO_PLAN_v1), route_core, cascade_core, runner_v6 nem sandbox_v6.

Mudanças materiais do v2 em relação ao v1 (justificativas em planning/07ECO_v2/ERRATA_AND_CHANGES_07ECO_v2.md):
- o fator B (diretiva " No explanation.") sai do desenho; entra o fator D (mensagem de sistema compacta);
- o fatorial 2^3 passa a ser A (enunciado) × D (sistema) × C (teto de geração); E_RED e E000 mantêm a definição do v1;
- a mensagem de sistema é explícita em TODOS os braços (nunca omitida: o Modelfile do 7B define SYSTEM padrão,
  que o runtime reinjetaria se a mensagem faltasse);
- a ordem dentro do bloco passa de linhas rotacionadas de um quadrado latino para sequências de Williams
  (18 sequências para 9 braços: balanço de posição e do braço imediatamente anterior).
Reutiliza do v1, sem alteração: compressão do requisito, fragmentos de redundância, estatística familiar, margens,
bootstrap estratificado, Holm, Pareto, regra de candidatura, seleção OOF e logit com EP de cluster.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Callable

import numpy as np
import pandas as pd

from morsm_ai import eco_core as ec

ECO_CORE_V2_VERSION = "morsm_ai.eco_core_v2-2.0.0"
MODEL_L, DIGEST_L, TEMP, TOP_P, NUM_CTX = ec.MODEL_L, ec.DIGEST_L, ec.TEMP, ec.TOP_P, ec.NUM_CTX
CAP0, CAP1 = ec.CAP0, ec.CAP1
SYSTEM_D0 = ec.SYSTEM_MSG                      # "You are Qwen, created by Alibaba Cloud. You are a helpful assistant."
SYSTEM_D1 = "You are a helpful assistant."     # regra de seleção congelada em v2_s0_system_audit.py (só deleção, oração completa)

FACTORS = ("A", "D", "C")
ARMS_FACTORIAL: dict[str, tuple[int, int, int]] = {
    "E000": (0, 0, 0), "E100": (1, 0, 0), "E010": (0, 1, 0), "E001": (0, 0, 1),
    "E110": (1, 1, 0), "E101": (1, 0, 1), "E011": (0, 1, 1), "E111": (1, 1, 1)}
assert tuple(ARMS_FACTORIAL) == tuple(ec.ARMS_FACTORIAL), "IDs dos braços devem coincidir com os do v1 (estatística reutilizada)"
ARM_RED, BASELINE = ec.ARM_RED, ec.BASELINE
ARMS = tuple(ARMS_FACTORIAL) + (ARM_RED,)
CANDIDATES = tuple(a for a in ARMS_FACTORIAL if a != BASELINE)
EFFECTS = ("A", "D", "C", "AD", "AC", "DC", "ADC")
P_MIN, DELTA_NI, SAVE, TRUNC_MAX, STAB_MIN, TOL = ec.P_MIN, ec.DELTA_NI, ec.SAVE, ec.TRUNC_MAX, ec.STAB_MIN, ec.TOL
DEV_STATES = ec.DEV_STATES


# --------------------------------------------------------------------------- renderização
def user_prompt(case: dict[str, Any], a: int, red: str = "") -> str:
    """Mensagem do usuário: A0 = L0 do 06 byte a byte; A1 = invólucro compacto do v1 (sem a diretiva B)."""
    return ec.render_A1(case, 0, red) if a else ec.render_A0(case, 0)


def render(case: dict[str, Any], arm: str, red_text: str | None = None) -> tuple[str, str, int]:
    """(system, user, cap) do braço. E_RED = A1 + fragmentos de redundância, D0, cap 192 (definição do v1)."""
    if arm == ARM_RED:
        if not red_text:
            raise ValueError("E_RED exige red_text congelado")
        return SYSTEM_D0, ec.render_A1(case, 0, red_text), CAP0
    a, d, c = ARMS_FACTORIAL[arm]
    return (SYSTEM_D1 if d else SYSTEM_D0), user_prompt(case, a), (CAP1 if c else CAP0)


def chat_text(system: str, prompt: str) -> str:
    """Texto efetivo do template do Ollama (ramo .Messages, sem ferramentas) para [system, user].
    Verificado contra o apply_chat_template do tokenizador HF com mensagem de sistema explícita."""
    if not system:
        raise ValueError("mensagem de sistema vazia: o runtime reinjetaria o SYSTEM do Modelfile")
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"


def make_tok_len(tok) -> Callable[[str, str], int]:
    """T_in lógico = tokens do template integral com sistema explícito (apply_chat_template, sem dict)."""
    def f(system: str, prompt: str) -> int:
        ids = tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": prompt}], tokenize=True,
                                      add_generation_prompt=True)
        if hasattr(ids, "keys"):
            ids = ids["input_ids"]
        ids = list(ids)
        if not ids or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
            raise ValueError("retorno inválido do tokenizador")
        return len(ids)
    return f


def match_red(case: dict[str, Any], tok_len2: Callable[[str, str], int], tol: int = 3) -> dict[str, Any]:
    """Mesma regra do v1 (subconjunto ordenado de fragmentos que leva o T_in integral de E_RED ao do E000),
    contada com a mensagem de sistema explícita D0 nos dois lados."""
    return ec.match_red(case, lambda s: tok_len2(SYSTEM_D0, s), tol)


# --------------------------------------------------------------------------- inventário
def inventory(system: str, prompt: str, case: dict[str, Any], arm: str) -> dict[str, Any]:
    """Proposições públicas do usuário (P1–P8 do v1, com P8 = ausência da diretiva B em todos os braços) e do sistema."""
    a = ARMS_FACTORIAL[arm][0] if arm != ARM_RED else 1
    d = ARMS_FACTORIAL[arm][1] if arm != ARM_RED else 0
    proxy = ARM_RED if arm == ARM_RED else ("E100" if a else "E000")   # braço do v1 com o mesmo A e B = 0
    inv = ec.inventory(prompt, case, proxy)
    s = system_inventory(system)
    chk = {**inv["checks"], "S_nao_vazia": s["nao_vazia"], "S_papel_assistente": s["papel_assistente"], "S_sem_tarefa": s["sem_informacao_de_tarefa"],
           "S_nivel_correto": system == (SYSTEM_D1 if d else SYSTEM_D0)}
    return {"checks": chk, "all_ok": all(chk.values()), "extra_words": inv["extra_words"]}


def word_subsequence(short: str, long: str) -> bool:
    """True se as palavras de `short` são subsequência ordenada das palavras de `long` (só deleção)."""
    w = iter(re.findall(r"[A-Za-z]+|[.,]", long))
    return all(any(x == y for y in w) for x in re.findall(r"[A-Za-z]+|[.,]", short))


def system_inventory(system: str) -> dict[str, Any]:
    low = system.lower()
    return {"nao_vazia": bool(system.strip()), "papel_assistente": "assistant" in low, "adjetivo_helpful": "helpful" in low,
            "identidade_qwen": "qwen" in low, "origem_alibaba": "alibaba" in low,
            "sem_informacao_de_tarefa": not any(k in low for k in ("python", "solve", "return", "code", "function", "fix")),
            "instrucao_de_seguranca": any(k in low for k in ("safe", "harm", "refuse", "secure", "policy")),
            "so_delecao_de_D0": word_subsequence(system, SYSTEM_D0)}


# --------------------------------------------------------------------------- chamada (perfil do 05/06; só system e num_predict variam)
def ollama_payload(system: str, prompt: str, cap: int, seed: int, keep_alive: str = "15m") -> dict[str, Any]:
    p = ec.ollama_payload(prompt, cap, seed, keep_alive)
    p["messages"][0]["content"] = system
    return p


def generate(system: str, prompt: str, cap: int, seed: int, post: Callable[[str, dict, float], dict] | None = None) -> dict[str, Any]:
    """Uma chamada /api/chat sem estado (sem `context`, sem histórico): mesma telemetria e regra de truncamento do v1."""
    import time
    from morsm_ai import cascade_core as cc
    post = post or (lambda ep, pl, to: cc.ollama_post(ep, pl, timeout_s=to))
    t0 = time.monotonic()
    data = post("/api/chat", ollama_payload(system, prompt, cap, seed), 180.0)
    wall = time.monotonic() - t0
    t_out = int(data.get("eval_count", 0))
    done = str(data.get("done_reason", ""))
    ns = lambda k: float(data.get(k, 0) or 0) / 1e9  # noqa: E731
    return {"response": data.get("message", {}).get("content", ""), "T_in_runtime": int(data.get("prompt_eval_count", 0)), "T_out": t_out,
            "truncated": bool(done == "length" or (t_out >= int(cap) and done != "stop")), "finish_reason": done, "wall_s": round(wall, 6),
            "total_duration_s": round(ns("total_duration"), 6), "load_duration_s": round(ns("load_duration"), 6),
            "prompt_eval_duration_s": round(ns("prompt_eval_duration"), 6), "eval_duration_s": round(ns("eval_duration"), 6), "infra_status": "OK"}


def physical_key(split: str, case_id: str, replica: int, system: str, prompt: str, cap: int, seed: int) -> str:
    payload = json.dumps(ollama_payload(system, prompt, cap, seed), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"07ECOv2|{split}|{case_id}|{replica}|{DIGEST_L}|{payload}".encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- fatorial (nomes A, D, C)
def factorial_signs(arm: str) -> dict[str, int]:
    a, d, c = (2 * x - 1 for x in ARMS_FACTORIAL[arm])
    return {"A": a, "D": d, "C": c, "AD": a * d, "AC": a * c, "DC": d * c, "ADC": a * d * c}


def factorial_effects(W: pd.DataFrame) -> dict[str, np.ndarray]:
    """Efeito por família = (1/4) Σ_8 sinal × resposta (média no nível 1 − média no nível 0)."""
    eff = {e: np.zeros(len(W)) for e in EFFECTS}
    for arm in ARMS_FACTORIAL:
        s = factorial_signs(arm)
        for e in EFFECTS:
            eff[e] = eff[e] + s[e] * W[arm].to_numpy(float)
    return {e: v / 4.0 for e, v in eff.items()}


# --------------------------------------------------------------------------- ordem: sequências de Williams
def williams_sequences(n: int) -> list[list[int]]:
    """Williams (1949): primeira linha 0, 1, n−1, 2, n−2, …; linha i = (linha0 + i) mod n.
    n par: n sequências; n ímpar: as n sequências e suas reversas (2n), balanço de primeira ordem completo."""
    base, lo, hi = [0], 1, n - 1
    while len(base) < n:
        base.append(lo)
        lo += 1
        if len(base) < n:
            base.append(hi)
            hi -= 1
    seqs = [[(x + i) % n for x in base] for i in range(n)]
    if n % 2:
        seqs += [list(reversed(s)) for s in seqs]
    return seqs


def carryover_counts(seqs: list[list[Any]]) -> dict[tuple[Any, Any], int]:
    out: dict[tuple[Any, Any], int] = {}
    for s in seqs:
        for a, b in zip(s[:-1], s[1:]):
            out[(a, b)] = out.get((a, b), 0) + 1
    return out


def position_counts(seqs: list[list[Any]]) -> dict[tuple[Any, int], int]:
    out: dict[tuple[Any, int], int] = {}
    for s in seqs:
        for p, a in enumerate(s):
            out[(a, p)] = out.get((a, p), 0) + 1
    return out


def balance_report(seqs: list[list[Any]], arms: tuple[str, ...]) -> dict[str, Any]:
    pos, car = position_counts(seqs), carryover_counts(seqs)
    n = len(arms)
    pv = np.array([pos.get((a, p), 0) for a in arms for p in range(n)])
    pairs = [(a, b) for a in arms for b in arms if a != b]
    cv = np.array([car.get(pr, 0) for pr in pairs])
    first = np.array([sum(s[0] == a for s in seqs) for a in arms])
    return {"n_blocos": len(seqs), "pos_min": int(pv.min()), "pos_max": int(pv.max()), "pares_direcionais_possiveis": len(pairs),
            "pares_cobertos": int((cv > 0).sum()), "par_min": int(cv.min()), "par_max": int(cv.max()), "auto_transicoes": int(sum(car.get((a, a), 0) for a in arms)),
            "primeira_posicao_min": int(first.min()), "primeira_posicao_max": int(first.max())}


def assign_sequences(families: list[str], slots_per_family: int, n_seq: int, seed: int) -> dict[tuple[str, int], int]:
    """Atribuição balanceada e randomizada: família f (ordem permutada) recebe as sequências
    σ[(f·k + s) mod n_seq], s = 0..k−1 (distintas dentro da família se k ≤ n_seq); σ, ordem das famílias e
    mapeamento slot → (caso, réplica) são permutações com semente congelada. Com n_seq par (Williams de n ímpar),
    σ = permutação da 1ª metade (quadrado latino) seguida da permutação da 2ª (reversas): um uso parcial
    (fase cujo nº de blocos não é múltiplo de n_seq) completa primeiro um quadrado latino inteiro."""
    rng = np.random.default_rng(seed)
    if n_seq % 2 == 0:
        h = n_seq // 2
        sigma = np.concatenate([rng.permutation(h), h + rng.permutation(h)])
    else:
        sigma = rng.permutation(n_seq)
    fam_order = [families[i] for i in rng.permutation(len(families))]
    out = {}
    for fi, f in enumerate(fam_order):
        slot_perm = rng.permutation(slots_per_family)
        for s in range(slots_per_family):
            out[(f, int(slot_perm[s]))] = int(sigma[(fi * slots_per_family + s) % n_seq])
    return out


def n_active(arm: str) -> int:
    return sum(ARMS_FACTORIAL[arm]) if arm in ARMS_FACTORIAL else 99
