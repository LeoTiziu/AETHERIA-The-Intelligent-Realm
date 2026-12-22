# 08B.1-S: especialistas e Mixture-of-Experts (relatório final)

- **Escopo.** Offline, com 0 chamadas ao LLM. O protocolo foi pré-especificado (`PROTOCOL_08B1S.md`, SHA fa0bd906…).
- **Estado:** **08B1S_COMPLETE_P11_RETAINED**.

## Modelos de qualidade
Modelos action-conditional, com linhas das 11 ações. O log-loss do S0 (0,255) difere do M15 (0,233) porque o M15 usava só as 9 ações do delineamento.

| Modelo | Log-loss CV família | LOAO | LOFO dentro do arquétipo |
|---|---|---|---|
| S0 global com KIND (= P11) | 0,255 | 0,545 | 0,248 |
| S1 global sem KIND | 0,255 | **0,505** | — |
| S3 especialistas por tipo detectado | 0,265 | 0,545 (vira global) | 0,258 |
| S4 hierárquico | 0,256 | 0,560 | — |
| S5 MoE hard | 0,265 | 0,835 | — |
| S6 MoE soft | 0,265 | 0,574 | — |

Comparações contra S0 (bootstrap de famílias, B = 2000, Holm):
- **CV:** os especialistas pioram em +0,010 (IC 0,001–0,021, Holm 0,15).
- **LOAO:**
  - S1 melhora −0,040 (Holm 0,0025);
  - S5 piora +0,290 (Holm 0,0025);
  - S4 piora +0,015 (Holm 0,04).

Suporte amostral: 7 famílias de treino por especialista na CV, abaixo de 20. PURE_SPECIALIST_PROMOTION = FALSE.

## Políticas

| Política | Δ CV vs M0 [limite inferior] | Economia CV | Δ LOAO | Economia LOAO |
|---|---|---|---|---|
| P11 / P13 (controle; reprodução 100 %) | +0,5 [−3,1] | 0,454 | +0,5 | 0,081 |
| P14 especialista | −0,5 [−4,2] | 0,366 | −8,3 | 0,575 |
| P15 hierárquico | +0,5 [−2,6] | 0,480 | −8,3 | 0,633 |
| P16 MoE | −0,5 [−4,2] | 0,359 | −7,3 | 0,710 |
| P17 MoE+OOD→M1 | −1,0 [−4,7] | 0,349 | +0,5 | 0,093 |
| P18 MoE+OOD hierárquico | −0,5 [−4,2] | 0,336 | +0,5 | 0,014 |

Decisão pelo critério pré-especificado (`tables/ARCHITECTURE_DECISION_08B1S.csv`):
- Nenhuma alternativa é ao mesmo tempo elegível, melhor em economia que o P11 (IC pareado > 0) e sem perda de qualidade > 2 p.p.
- P15 e P16 só "ganham economia" no LOAO porque não têm guarda, e perdem de 7 a 8 p.p.
- P17 e P18 são elegíveis, mas economizam menos que o P11 na CV (−10 a −12 p.p.).

**Conclusão: o P11 é mantido.** O 08B.2 segue com o P11 congelado (SHA bc1f097c…).

Achado lateral, que não altera a decisão: remover as variáveis KIND melhora a generalização a arquétipos novos (S1). Fica como hipótese para trabalho futuro; nenhuma política S1 foi pré-registrada.

## Errata (revisão adversarial; acréscimo)
- **A1/A2.** O P15 tem ganho de economia na CV (+2,5 p.p., IC 0,3–5,4). Esse ganho vem da ausência de guarda OOD, não dos especialistas (w = 0 em 5 de 8 folds; 97,4 % das ações iguais às do P10). O P15 é reprovado pelo LOAO (−8,3 p.p.). O desenho não isola a arquitetura da guarda, exceto em P17 e P18.
- **A3.** S1 − S0 no LOAO, com o arquétipo como unidade: 7 de 8 negativos, IC [−0,077; −0,005], sinal exato p = 0,086. A evidência é sugestiva, não forte. O "Holm 0,0025" é por família.
- **A4.** Onde se lê "especialistas pioram", leia-se "sem evidência de melhora (+0,010, Holm 0,15)". S3 ≡ S5 na CV.
- **A5.** Os hiperparâmetros do LOAO foram escolhidos em folds internos por família, sem deslocamento de domínio.
- **A7.** p_boot = 2,0 em S3 − S0 no LOAO deve ser lido como 1,0 (diferença nula). O piso de p é 0,0005.
- **A9.** "LOFO dentro do arquétipo" é LOFO global avaliado por arquétipo.
