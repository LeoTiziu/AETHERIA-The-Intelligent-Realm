# MORSM-AI — 14-CONF-P11G: relatório final

- Data (UTC): 2026-12-21.
- Freeze: `136f44812da6977744befe67a3beed9bdecfdf4829f43c45379b4e6d95175781` (49 arquivos).
- Protocolo: `planning/14CONF/docs/PROTOCOL_14CONF.md`.
- **Estado pela regra pré-registrada: `14CONF_P11G_CONFIRMED`.** Revisão adversarial: CONFIRMED_WITH_CAVEAT.

## 1. Execução

| Planejado | Concluído | Interrompido | Rejeitado | Tokens | Horas | Gate |
|---|---|---|---|---|---|---|
| 1 536 | 1 536 | 0 | 0 | 9 043 910 | 1,03 | PASS 11/11 |

- O modelo qwen2.5-coder:7b Q4_K_M rodou integralmente na GPU (conferido a cada 25 chamadas). Sem truncamento inesperado; metrologia T_in ≥ 0,99.
- Corpus independente: 128 famílias novas (prefixo CF), 16 por arquétipo, 768 casos. Contra todos os corpora anteriores: sobreposição 0, famílias em comum 0, Jaccard máximo 0,116.
- O incidente E14 é benigno e está registrado em `UPGRADE/incidents/`.

## 2. Primário: P11G × M0

Bootstrap de famílias com B = 10 000; α = 0,05 unilateral.

| Critério | Estimativa | LCB95 | Limite | Resultado |
|---|---|---|---|---|
| C1 qualidade | 0,816 | 0,770 | ≥ 0,65 | PASS |
| C2 Δ vs M0 | +0,001 | −0,008 | ≥ −0,05 | PASS |
| C3 economia | 0,373 | 0,320 | ≥ 0,20 | PASS |
| C4 pior arquétipo | code −0,052 | — | > −0,10 | PASS |

O M0 acertou 0,815.

## 3. Secundário

**P11 × M0:**

| Critério | Estimativa | LCB95 |
|---|---|---|
| q | 0,802 | 0,757 |
| Δ | −0,013 | −0,026 |
| economia | 0,521 | 0,477 |
| pior arquétipo | git_diff −0,0625 | — |

A P11 passa os quatro critérios.

**P11G − P11:**
- Δq = +0,014, IC95 [0,003; 0,027], LCB95 0,0039 > 0 ⇒ ramo `P11G_CONFIRMED`.
- Economia da P11 − P11G = +0,148, IC95 [0,103; 0,195].

**Tokens por sucesso:**

| Braço | Tokens por sucesso |
|---|---|
| M0 | 9 751 |
| P11 | 4 773 |
| P11G | 6 161 |

**Δ por arquétipo (P11G / P11):**

| Arquétipo | P11G | P11 |
|---|---|---|
| code | −0,052 | −0,052 |
| conversation | +0,021 | +0,021 |
| documentation | 0 | 0 |
| git_diff | 0 | −0,062 |
| json_tool | +0,052 | +0,052 |
| logs | −0,010 | −0,010 |
| mixed | 0 | −0,052 |
| test_output | 0 | 0 |

## 4. Diagnósticos

- **Determinismo:** quando a P11 escolheu M0, as respostas coincidiram em 163 de 164 casos (0,994). A derivação da P11G tem, no máximo, 1 caso de incerteza.
- **Calibração** (erro médio absoluto): P11 0,005; P11G 0,020. A P11G usa p_pred_M0 nos casos trocados, e isso não foi validado para esse braço.
- **OOD:** 1,6 % dos casos, com qualidade 0,833 tanto na P11G quanto no M0.
- **analise_estatistica** (grupos, q por família × braço): SEM PROBLEMAS DETECTADOS, exit 0. Friedman p = 0,069.

## 5. Interpretação (com as ressalvas da revisão)

1. O ganho da P11G sobre a P11 é **construtivo**: vem só de git_diff e mixed, onde a P11G usa o M0 por regra. Nos demais arquétipos as duas são idênticas. O que se confirmou é que o fallback elimina o dano da P11 nesses tipos, e não uma política melhor em geral. A margem é de 12 casos líquidos, em 11 famílias.
2. A **P11 também passa** os quatro critérios e é 14,8 pp mais econômica. A regra de desempate pré-registrada olha só a qualidade.
3. A **troca de champion não decorre automaticamente** do estado. É uma decisão de preferência de risco:
   - P11G se a prioridade for a segurança por arquétipo;
   - P11 se a prioridade for o custo.
4. A P11G foi desenhada post hoc sobre o 08B.2. O 14-CONF é um teste novo e válido, mas o ganho era esperado por construção.
5. A derivação reduz a variância de Δ, porque 45 % dos casos têm Δ = 0 por construção.

## 6. Recomendação

**PASS COM RESSALVAS.**
- O champion do Static ativo **continua P11** até decisão humana.
- Se o responsável escolher a P11G, cria-se o Static 1.2.0 (default P11G), com rollback para 1.1.0.
- Nada foi promovido automaticamente.