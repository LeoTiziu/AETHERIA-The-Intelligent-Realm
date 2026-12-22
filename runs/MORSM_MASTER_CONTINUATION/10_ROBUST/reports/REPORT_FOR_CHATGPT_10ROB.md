# MORSM-AI 10-ROBUST — relato para revisor externo

**Contexto.** Política de compressão de contexto para um LLM local (qwen2.5-coder:7b) avaliada sob ruído de contexto.
- Unidade: família de tarefas (40 novas, 8 arquétipos).
- Ruído: Z0 limpo; Z1/Z2 bloco de log irrelevante de 25 % no início ou no fim; Z3 outra seed.
- 2 400 chamadas DEV, gates técnicos PASS.

**Regras pré-registradas** (α = 0,01 com Bonferroni, LCB99 por bootstrap de famílias):

| Regra | Critério |
|---|---|
| R1 | E(Q) ≥ 0,65 |
| R2 | Δ_Z vs M0 ≥ −0,05 em cada Z |
| R3 | economia ≥ 0,20 |
| R4 | nenhum arquétipo com Δ ≤ −0,10 |
| Campeão | menor CVaR10 da perda |

**Resultados:**

| Braço | Δ | Economia (LCB99) | Gates |
|---|---|---|---|
| P11 | +0,002 | 0,534 (0,422) | PASS |
| P11G | +0,002 | 0,375 (0,244) | PASS, campeão formal pelo CVaR (0,854 vs 0,896) |
| MX_b20_AX_N | — | — | falha (json_tool −0,25) |
| MX_b40_E_RN | — | — | falha R2 |
| M1 | — | — | falha R2, R3 |

- P11G é o P11 com fallback ao M0 nos tipos git_diff/mixed.
- Friedman p = 0,563.

**Ressalvas** (revisão adversarial CONFIRMED_WITH_CAVEAT):
- o campeão se decide por ~2 casos;
- o P11G é pós-hoc e sua premissa não se repetiu;
- o ruído não perturba o roteamento;
- json_tool e logs ficam abaixo de 0,65 até no M0.

**Perguntas ao revisor:**
1. A regra do campeão por CVaR é adequada com resposta discreta e n = 40, ou deveria ter sido pré-registrada uma regra de empate com IC?
2. Que ruído adicional testaria a robustez do roteamento (tipo e OOD)?
3. É razoável manter o P11 como alternativa declarada ao campeão formal no Static?
