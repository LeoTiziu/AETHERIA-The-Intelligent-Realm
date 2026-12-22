# MORSM-AI — Relatório final do protocolo mestre

- Data (UTC): 2026-12-21.
- Autorização literal: "execute esse projeto" (AUTH_SHA db675511…), registrada em `decisions/MORSM_MASTER_CONTINUATION.md`.
- Sem API paga, sem modelos `:cloud`, sem push, sem commit.

## 1. Estado por etapa

| Etapa | Estado | Resultado central | Chamadas | Tokens lógicos |
|---|---|---|---|---|
| 08B.1-S | `08B1S_COMPLETE_P11_RETAINED` | Especialistas não superam a P11 global; P11 mantida | 0 (offline) | 0 |
| 08B.2 CONF | `08B2_CONF_PASS` | P11: p̄ 0,792; Δ −0,025 (não inferior); economia 0,525 (LCB 0,492) | 3 072 | 17 996 248 |
| 09-MIX | `09MIX_COMPLETE_REGION_FOUND` | A composição importa (LR p = 4,7e-9); desafiantes MX_b20_AX_N e MX_b40_E_RN; NI de Holm não significativa | 2 392 | 7 013 601 |
| 10-ROBUST | `10ROBUST_PASS` | P11 e P11G passam R1–R4 sob ruído; campeão formal P11G (CVaR); misturas reprovadas | 2 560 | 13 625 575 |
| 11-CROSS-LLM | `11CROSSLLM_PASS` | P11/P11G UNIVERSAL em qwen2.5-coder:7b e llama3.1:8b (decisão fixa) | 602 | 2 835 650 |
| 12-STATIC | `12STATIC_FROZEN_EQUIVALENT` | MORSM-AI-Static-1.0.0; 480/480 equivalência exata | 0 | 0 |
| 13-ADAPTIVE | `13ADAPTIVE_CYCLE_COMPLETE_CHALLENGER_REJECTED` | Drift sob ruído detectado; challenger rejeitado (calibração 0,064 > 0,05); rollback ok | 0 | 0 |
| **Total** | — | — | **8 626** | **41 471 074** |

Tetos globais: 10 000 chamadas e 75 M tokens (uso de 86 % e 55 %). Custo financeiro: 0.

## 2. Arquitetura final

Ver `MORSM_AI_MASTER_ARCHITECTURE.md`.

Figura 1 - Fluxograma do MORSM-AI Static e Adaptive

![](figures/MORSM_AI_MASTER_FLOWCHART.png)

Fonte: elaborado pelo autor a partir de `morsm_ai/static/` e `morsm_ai/adaptive/`.

**Leitura da Figura 1.**
- A tarefa (contexto e pergunta) passa pela extração de features e pelo roteador de tipo.
- A camada de especialistas existe, mas o 08B.1-S manteve a P11 global (bloco em cinza).
- O detector OOD (Mahalanobis Ledoit–Wolf, limiar 4,67) desvia para M1 (losango).
- A política P11 prediz a qualidade de cada ação candidata e escolhe a de menor custo exato em tokens que satisfaça (p − λU) ≥ 0,65 e Δ ≥ −0,05 contra o M0.
- Se nenhuma ação for viável, ou se o tipo for git_diff ou mixed (regra P11G), a decisão recua para o M0.
- O prompt resultante vai ao LLM local.
- A telemetria alimenta o ciclo adaptativo champion–challenger, que nunca altera o Static.
- Os blocos em rosa marcam a política robusta e o ciclo adaptativo.

## 3. O que pode ser afirmado

1. **Confirmatório.** No 08B.2 CONF, a P11 é não inferior ao M0 (δ = 0,05) e economiza ~52 % dos tokens de entrada no qwen2.5-coder:7b local.
2. **DEV, com ruído e famílias novas.** P11 e P11G mantêm a não inferioridade sob distrator de log de 25 % e outra seed (α = 0,01).
3. **DEV, em dois modelos.** A mesma decisão fixa da P11 não degrada o llama3.1:8b frente ao M0 dele.
4. **Engenharia.** O Static reproduz exatamente as decisões validadas. O ciclo adaptativo rejeita um challenger que falha num gate pré-definido.

## 4. O que NÃO pode ser afirmado

- Que as misturas do 09-MIX são robustas: elas reprovaram no 10-ROBUST.
- Que P11G é melhor que P11: estão empatadas em qualidade, e a P11 economiza mais.
- Que a política é robusta a ruído em geral: o ruído testado não afeta o roteamento.
- Que existe transferência de política aprendida entre LLMs.
- Que qualquer componente está pronto para produção.

## 5. Resultados negativos (§77)

1. Especialistas não superaram a P11 global (08B.1-S).
2. As misturas fixas falharam na robustez (10-ROBUST).
3. MX_b20 falha nos LCBs dos dois modelos (11-CROSS).
4. O challenger adaptativo foi rejeitado (13).
5. O dano da P11 em git_diff, visto no 08B.2, não se repetiu (10-ROBUST).

## 6. Revisões adversariais

| Etapa | Veredito |
|---|---|
| 08B.2 | CONFIRMED_WITH_CAVEAT |
| 09-MIX | CONFIRMED_WITH_CAVEAT |
| 10-ROBUST | CONFIRMED_WITH_CAVEAT |
| 11-CROSS | CONFIRMED_WITH_CAVEAT |
| 12 e 13 | revisão interna declarada, sem subagente |

## 7. Análise estatística (analise_estatistica)

Todas as execuções tiveram exit 0:

| Etapa | Uso | Veredito |
|---|---|---|
| 08B.2 | q | SEM PROBLEMAS |
| 08B.2 | tokens | COM RESSALVAS (Levene) |
| 09-MIX | regressão, triagem | APTO COM RESSALVAS (R²pred q 0,619; logT 0,928) |
| 10-ROBUST | — | SEM PROBLEMAS (Friedman p 0,563) |
| 11-CROSS | — | SEM PROBLEMAS (p 0,855) |
| 13 | — | SEM PROBLEMAS (p 1,0) |

## 8. Decisão e próximos passos

Ver `MORSM_AI_MASTER_DECISION.json` e `NEXT_ACTION.md`.

Recomendação ao avaliador humano: **PASS COM RESSALVAS** para o pipeline. Promoção a produção: **NÃO AUTORIZADA**.
