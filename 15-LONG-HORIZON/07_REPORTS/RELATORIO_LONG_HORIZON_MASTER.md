# MORSM-AI Long Horizon — relatório principal (15-LONG-HORIZON)

**Status: PARTIAL.** Os 10 critérios de engenharia do §40 passam com execução real no LLM local, e os gates de 30k a 256k acumulados passam. Ficam pendentes:
- a validação no Claude Code, `BLOCKED_EXTERNAL` por falta de autorização de orçamento;
- a não inferioridade de qualidade, que **não foi demonstrada**, nem contra o melhor baseline nem contra o A_FULL.

Rótulos de evidência usados aqui: REAL_EXECUTION (chamadas reais ao `qwen2.5-coder:7b` local, ou transcripts reais do Claude Code), SIMULATED (sem LLM) e BLOCKED_EXTERNAL.

## 1. Por que o sistema ficava perto de 8k
Não existe limite rígido de 8k no código (`00_AUDIT_8K_LIMIT.md`: 284 arquivos, 1.262 ocorrências classificadas). O comportamento vinha de três coisas juntas:
- **L1 — desenho do corpus.** Os casos de treino e validação da P11 (08A a 14CONF) usam tiers de 4.096, 8.192 e 16.384 tokens, mirando 85 % do tier. O tier central é 8.192 e o máximo fica em ≈ 13,9k.
- **L2 — trava OOD da P11.** Fora dessa faixa a P11 cai para M1 (sem perda). Em saídas reais de ferramentas de 9k a 31k tokens: 100 % OOD e economia ≈ 0.
- **L7 — arquitetura por chamada.** Não havia sessão, memória, checkpoint nem acumulado.

Os tetos físicos reais são `num_ctx` 24.576 (VRAM de 8 GB; L3) e o **truncamento silencioso** do Ollama acima desse valor, que guarda 12.290 tokens (L4, medido).

## 2. O que foi alterado
- Camada nova `morsm_ai/long_horizon/`: sessão, contabilidade lógica e física, HOT/WARM/COLD, ledger de fatos críticos, controlador de orçamento com modos, Mahalanobis regularizado, adapters (Ollama executa; Claude só lê), telemetria, harness, campanhas com trava e retomada, Adaptive em shadow e promotion gate.
- Todos os limites ficam em configuração (`09_CONFIG/long_horizon.yaml`). O teto do provedor é garantido na montagem do prompt, e o truncamento do runtime é detectado chamada a chamada.
- Nada congelado foi alterado (Static 1.0.0/1.1.0, P11, protocolos 05 a 14).
- Static LH **1.0.1** congelado em `05_MODELS/STATIC_LH_FROZEN.json` (config, OOD, shadow e código com SHA-256). O 1.0.0 foi preservado em `superseded/` por causa do defeito D-LH1, encontrado antes do DEV.

## 3. 30k foi atingido?
Sim, em REAL_EXECUTION. **9 de 9** sessões B_STATIC do DEV passaram de 30k acumulados, sem truncamento, sem erro, com telemetria completa, restauração de checkpoint OK e fatos monitorados.

## 4. Maior sessão validada
**265.295 tokens acumulados** (DEV03, B_STATIC, 48 chamadas, pico de 6.612 por chamada, acerto 0,81, retenção 1,0). Os baselines chegaram mais longe em acumulado (A_SAFE até 910.286), justamente porque não economizam. O contexto de pico por chamada nunca passou de 24.576, que é o limite de hardware.

| Gate (acumulado) | Status | Sessões B saudáveis |
|---|---|---|
| GATE_30K | PASS | 9/9 |
| GATE_64K | PASS | 7/7 |
| GATE_128K | PASS | 6/6 |
| GATE_256K | PASS (uma única sessão) | 1/1 |

Os gates não têm critério de qualidade. São prova de **operação** íntegra em sessão longa, não de qualidade nem de janela longa.

## 5. Tokens consumidos (DEV, 9 sessões, físicos)
| Braço | Físicos | Lógicos enviados | Entrada média por chamada |
|---|---:|---:|---:|
| A_FULL (histórico integral; o runtime trunca) | 3.564.695 | 6.594.819 | 12.409 |
| A_SAFE (integral, cortado pelo harness no teto; Emenda 1) | 4.817.825 | ≈ igual | 16.724 |
| A_WINDOW (janela recente com o orçamento do Static) | 1.484.169 | 1.483.881 | 5.150 |
| **B_STATIC** | **1.417.657** | 1.417.369 | **4.918** |

## 6. Tokens economizados pelo B_STATIC
| Referência | Razão B/ref (totais) | Razão média por sessão (IC95 bootstrap) | Economia |
|---|---:|---:|---:|
| A_FULL físico | 0,398 | 0,394 (0,360–0,425) | ≈ 60 % |
| A_FULL lógico (o que seria enviado) | 0,215 | 0,273 (0,216–0,338) | ≈ 73–78 % |
| A_SAFE físico | 0,294 | 0,320 | ≈ 68–71 % |
| A_WINDOW físico | — | 0,918 (0,853–0,980) | ≈ 8 % |

Dentro do B: deduplicação de 46.827 tokens (33 releituras, 0 falsos positivos); compressão L0 de 74 tokens (desprezível em código); 287.784 tokens arquivados no COLD e recuperáveis.

## 7. Qualidade (acerto; gabarito como palavra inteira, resposta ≤ 30 palavras)
| Braço | Por chamada | Média de sessões (IC95) | Estrito |
|---|---:|---:|---:|
| A_FULL | 0,805 | 0,818 (0,773–0,864) | 0,540 |
| A_SAFE | **0,868** | 0,860 | 0,868 |
| A_WINDOW | 0,476 | 0,519 (0,440–0,602) | 0,476 |
| B_STATIC | 0,812 | 0,830 (0,781–0,877) | 0,812 |

Diferenças pareadas por passo, com sessão como unidade:
- **B − A_FULL (primário do protocolo):** +0,014; bootstrap [−0,062; +0,088]; t [−0,080; +0,108]; Wilcoxon p = 0,72. **Não inferioridade (margem 0,05) não demonstrada.**
- **B − A_SAFE (secundário, Emenda 1):** −0,030; bootstrap [−0,108; +0,056]; t [−0,132; +0,072]; p = 0,52. **Não demonstrada.**
- **B − A_WINDOW:** +0,311 [0,243; 0,374]; Holm p = 0,012. O B é superior à regra fixa com o mesmo orçamento.
- Friedman entre A_FULL, A_WINDOW e B: χ² = 14,1, p < 0,001. Analisador sem ERRO.
- Pela variância observada (DP das diferenças de sessão = 0,12), demonstrar a não inferioridade exigiria **≈ 47 sessões**.

## 8. Retenção
- `retention_score` (valor do fato presente no prompt **enviado**): B 1,0, A_FULL 1,0 e A_WINDOW 0,40. O 1,0 do A_FULL **não** reflete o que o modelo viu depois do truncamento.
- **Acerto em FACT:** B 1,00, A_SAFE 1,00, A_FULL 0,89, A_WINDOW 0,33. O 1,00 do B é em grande parte por construção, porque a regex do ledger casa o molde fixo do gerador (`LIMITATIONS.md` item 7).

## 9. Custo
NA. O LLM é local, sem tabela de preço verificada. O custo de energia não foi medido.

## 10. Latência (só descritiva; o cache de prefixo do Ollama favorece o A_FULL antes do truncamento)
Mediana / média: A_FULL 0,94 s / 2,52 s; A_WINDOW 1,78 / 1,32; B 1,84 / 1,79. **Não há ganho de latência a afirmar.**

## 11. Retrabalho
Não se aplica no harness, porque a trajetória é roteirizada. Nos transcripts reais do Claude Code (observacional): 0 releituras de arquivo sem mudança e 2 saídas de Bash repetidas, em 114 sessões.

## 12. Falhas
- 1 HTTP 500 do Ollama no A_FULL (prompt de 45.501 tokens, 1 retry).
- 113 truncamentos silenciosos no A_FULL, todos detectados.
- 0 falhas no B.
- Defeitos D-LH1 (corrigido antes do DEV), D-LH2 (runtime, contornado na análise) e D-LH3 (análise, corrigido).

## 13. OOD
Limiar empírico D = 16,16 (quantil 0,99 leave-one-session-out, 4 sessões PILOT). **0 de 288** estados OOD no DEV (máximo ≈ 8); CONSERVATIVE nunca acionado. H4 não foi testada.

## 14. Melhor política
Pela frente de Pareto (`PARETO_RESULTS.md`), há **duas políticas não dominadas**:
- **A_SAFE** para máxima qualidade (0,868), com o maior custo;
- **B_STATIC** para custo mínimo com qualidade próxima (0,812, ≈ 30 % dos tokens do A_SAFE).

O A_WINDOW e o A_FULL são dominados. Não há uma única "melhor" sem fixar o peso de tokens contra qualidade.

## 15. Baseline × Static × Adaptive
- Baseline (A_FULL, A_SAFE, A_WINDOW) e Static: executados (REAL_EXECUTION).
- **Adaptive:** só em shadow. ExtraTrees com 96 linhas de treino deu AUC 0,47 no DEV, nunca escolheria QUALITY. **NÃO PROMOVIDO** (INSUFFICIENT_DATA).
- No benchmark de ML, ExtraTrees teve a maior AUC (0,766 em todos os braços; 0,709 no B), mas sem poder para separá-lo de logística, RF e HGB. O estado da sessão quase não prevê falha.

## 16. Limitações principais (lista completa em `LIMITATIONS.md`)
- Tarefa sintética e roteirizada, com um modelo 7B e um repositório.
- O harness favorece o B (o WARM responde ORDER, a recuperação filtra pelo caminho, o ledger casa o molde).
- n = 9 sessões.
- RSM simulada com ERRO de falta de ajuste justificado.
- OOD e Adaptive não testados de fato.
- Nada se transfere ao Claude Code sem o A/B.

## 17. Próximo experimento
Ver `NEXT_ACTION.md`. Recomendado: política **híbrida** (histórico integral enquanto couber, camadas só perto do teto), comparada com A_SAFE em ≥ 47 sessões, com ablações (sem WARM, sem filtro de caminho, fatos parafraseados). Antes ou em paralelo, decidir a autorização de orçamento para o A/B no Claude Code.

## Hipóteses
| Hipótese | Resultado |
|---|---|
| H1 — menos tokens com qualidade não inferior | **Parcial**: −60 % a −71 % de tokens; não inferioridade não demonstrada (pontual −0,03 vs A_SAFE) |
| H2 — a política ótima muda com o horizonte | **Exploratória**: antes do ponto de truncamento A_SAFE 0,897 vs B 0,789; depois 0,823 vs 0,850. A composição de tipos de pergunta muda entre as fases e a análise não estava no protocolo |
| H3 — tiering e recuperação reduzem retrabalho | **Não testada** no harness (roteirizado); no Claude real a deduplicação evitaria só 0,06 % |
| H4 — OOD reduz falhas fora da distribuição | **Não testada** (nenhum OOD) |
| H5 — ExtraTrees + RSM melhor que regras fixas | **Parcial**: a RSM levou a um Static muito melhor que a janela fixa (+0,31); não melhor que o A_SAFE; ExtraTrees não superou baselines de forma demonstrável |
| H6 — o Static generaliza para sessões maiores | **Sustentada descritivamente**: calibrado em 24 passos, manteve 0,79 nos passos 41–48 |
| H7 — o Adaptive melhora sem perder estabilidade | **Não testada** (shadow, sem desafiante válido) |

## Revisão independente
Feita pelo `reviewer2`. Ela apontou cinco problemas, todos incorporados:
- troca entre retenção e acerto em FACT (corrigida);
- confusão do truncamento com a perda da instrução (A_SAFE acrescentado);
- H2 confundida pela composição das perguntas (rotulada exploratória);
- vieses de construção do harness (declarados e medidos por replay: 33 de 110 ORDER só respondíveis pelo WARM, 12 acertos);
- IC e n (IC t e n necessário acrescentados).
