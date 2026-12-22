"""09-MIX — compositor de MISTURA (módulo ADITIVO; structural/recovery/policy2 ficam congelados).

v2.0.0 (2026-12-21). Três componentes REAIS do compressor existente; o orçamento total B = β · T_original é dividido pelas frações X = (A, R, N), ΣX = 1:
- A structural_anchors: linhas de prioridade estrutural do L1 (structural.compress com retenção B_A / T; agnóstico à pergunta);
- R relevance: linhas com maior pontuação do recovery (BM25 da pergunta + bônus de identificador; recovery.score_lines), em ordem de pontuação;
- N neighborhood: vizinhos (distância 1..D_MAX, em anéis) das linhas escolhidas por R — ou, se R não escolheu nada, das 12 linhas de maior pontuação —
  sem incluir as próprias sementes.
Cada componente gasta apenas o próprio orçamento (sem empréstimo entre componentes); linhas já escolhidas não são recontadas. O orçamento não gasto
NÃO é redistribuído: a composição REALIZADA (fração de tokens efetivamente usada por componente) e o fechamento (Σ usado / B) são medidos e registrados.
Histórico: v1.0.0 (4 componentes, com 'identificadores' separado e vizinhança D = 2) foi auditada offline e descartada antes de qualquer coleta:
o componente identificadores fechava ≈ 8 % do orçamento (categoria que o compressor não consegue produzir em volume) e a vizinhança D = 2 ≈ 44 %.
Renderização: uma única visão em ordem original com marcas de omissão (structural._render). Nenhuma entrada oculta é usada; a única entrada
específica da tarefa é a pergunta pública.
"""
from __future__ import annotations

import hashlib
from typing import Callable

from morsm_ai.context import detector, recovery, structural
from morsm_ai.context.policy import SYSTEM_D1, user_prompt

MIX_VERSION = "morsm_ai.context.mixture-2.0.0"
N_SEEDS = 12
D_MAX = 20
COMPONENTS = ("A_structural", "R_relevance", "N_neighborhood")


def compose(original: str, question: str, kind: str | None, tok_len: Callable[[str], int], beta: float, X: tuple[float, float, float]) -> dict:
    if len(X) != 3 or abs(sum(X) - 1) > 1e-9 or min(X) < 0:
        raise ValueError("X deve estar no simplex de 3 componentes")
    if not 0 < beta <= 1:
        raise ValueError("beta fora de (0, 1]")
    kind = kind or detector.detect(original)["type"]
    lines = original.split("\n")
    T = max(tok_len(original), 1)
    B = beta * T
    bud = [x * B for x in X]
    used = [0.0, 0.0, 0.0]
    kept: set[int] = set()
    cost = {}

    def c(i):
        if i not in cost:
            cost[i] = tok_len(lines[i]) + 1
        return cost[i]
    if bud[0] > 0:
        _, m = structural.compress(original, min(1.0, bud[0] / T), tok_len, kind)
        for i in m["kept_lines"]:
            if used[0] + c(i) <= bud[0] or not kept:
                kept.add(i)
                used[0] += c(i)
    ids = recovery.identifiers(question)
    full = recovery.score_lines(lines, question, ids)
    ranked = sorted((i for i in range(len(lines)) if full[i] > 0), key=lambda i: (-full[i], i))
    seeds: list[int] = []
    for i in ranked:
        if i in kept or used[1] + c(i) > bud[1]:
            continue
        kept.add(i)
        seeds.append(i)
        used[1] += c(i)
    sd = seeds or ranked[:N_SEEDS]
    sds = set(sd)
    if bud[2] > 0:
        for dist in range(1, D_MAX + 1):
            for s in sorted(sd, key=lambda i: (-full[i], i)):
                for j in (s - dist, s + dist):
                    if 0 <= j < len(lines) and j not in kept and j not in sds and used[2] + c(j) <= bud[2]:
                        kept.add(j)
                        used[2] += c(j)
    ctx = structural._render(lines, sorted(kept), tok_len)
    user = user_prompt(ctx, question, "")
    tot = sum(used)
    realized = [u / tot if tot else 0.0 for u in used]
    meta = {"version": MIX_VERSION, "kind": kind, "beta": beta, "X": list(X), "T_context_original": T, "T_context_delivered": tok_len(ctx), "budget": B, "used": used,
            "X_realized": realized, "closure_budget_used_frac": tot / B if B else 0.0, "n_ids": len(ids), "n_relevant_lines": len(ranked), "n_lines_kept": len(kept),
            "CR": 1 - tok_len(ctx) / T, "level": "MIX", "T_recovery": 0, "recovery": {"triggered": False, "chunks": [], "ranks": []}}
    return {"system": SYSTEM_D1, "user": user, "context": ctx, "recovered": "", "meta": meta, "prompt_sha256": hashlib.sha256((SYSTEM_D1 + "\x00" + user).encode()).hexdigest()}
