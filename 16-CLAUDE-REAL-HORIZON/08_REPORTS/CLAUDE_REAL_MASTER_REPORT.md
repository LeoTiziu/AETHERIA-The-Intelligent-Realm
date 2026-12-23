# MORSM-AI 16 Claude Real Horizon — relatório principal

**Status: PARTIAL.** A engenharia com Claude Code real funciona e há contexto ativo de até 171k em chamadas reais. A **economia de tokens** aparece, mas só em 3 pares com troca de sessão. A **economia de custo não é demonstrada**, a **não inferioridade não é demonstrada** (a qualidade saturou) e a **confirmação não foi executada**.

Rótulos: REAL_EXECUTION_CLAUDE (24 braços, `claude-sonnet-5-6`, Claude Code 2.1.356), DERIVED (contexto ativo F1, custo corrigido), NOT_EXECUTED (confirmação, B_STATIC, ablações, RSM).

## Respostas às 20 perguntas do §51
| # | Pergunta | Resposta |
|---|---|---|
| 1 | Claude Code real funciona com o MORSM-AI? | **Sim**, via `--resume` ou troca de sessão com handoff, sem patch e sem hooks globais. O B teve mais negações de permissão do Bash (31 contra 17 nos longos) |
| 2 | B_HYBRID economiza? | **Tokens do provedor: sim, nos 3 pares com troca de sessão (0,56).** Custo de tabela: não distinguível do ruído (0,90 contra 0,93 dos A/A) |
| 3 | Em fresh input? | Nada: ≈ 1,0 (2 a 4 tokens por chamada em qualquer braço) |
| 4 | `cache_read`? | −47 % nos tratados (0,53), e −8 % nos A/A (ruído) |
| 5 | `cache_creation`? | +6 % nos tratados (1,06); a troca de sessão regrava prefixo e handoff |
| 6 | Output? | ≈ 1,0 |
| 7 | Economia líquida após overhead? | O overhead em tokens do provedor é 0 (sem LLM extra) e o do driver é ≈ 0,2 s por handoff; líquida = bruta |
| 8 | Qualidade preservada? | Sem diferença observada em 12/12 pares; qualidade saturada; não inferioridade **não demonstrada** |
| 9 | Taxa de conclusão? | 11/12 nos dois (a falha é o critério literal `S2_doc` do P11) |
| 10 | Existe região em que FULL é melhor? | **Não testado** |
| 11 | Existe região em que o tiering é melhor? | Só descritivo: nos 3 pares tratados a troca ocorreu com 61–118k de conversa |
| 12 | Ponto aproximado de transição? | **Não estimável** (qualidade sem variância e 3 trocas) |
| 13 | Contexto ativo ≥ 30k por chamada foi testado? | Sim, mas é trivial: o piso é 34k |
| 14 | ≥ 60k? | Sim: A 107 chamadas, B 55 |
| 15 | ≥ 100k? | **Sim, só nos pares longos:** A 54 chamadas (máximo 171.493), B 9 (máximo 152.407) |
| 16 | Fatos naturais ou parafraseados preservados? | Restrições em linguagem natural: 100 % nos dois braços; mas o handoff reenvia tudo verbatim e há efeito teto. NATURAL_FACT não medidos |
| 17 | Menos retrabalho? | **Sem sinal:** 2 eventos no B contra 1 no A |
| 18 | B_HYBRID é Pareto-superior? | **Não demonstrado.** Fracamente não dominado, com qualidade igual |
| 19 | Robusto entre tipos de tarefa? | Parcial: 4 famílias de biblioteca. Nos longos, 3 tratados: 0,60; 0,42; 0,74 (tokens) |
| 20 | Há dados para começar o Adaptive? | **Não** (112 turnos rotulados, praticamente todos com sucesso; a única falha é o critério literal do P11, igual nos dois braços) |

## O que o dado sustenta (e o que não)
1. **Sustentado (exploratório):** em sessões com 6 turnos em que o 2.º turno lê módulos grandes, trocar de sessão com handoff reduz o `cache_read` e, assim, os tokens do provedor em ≈ 44 %, sem perda observável de qualidade nem de restrições. É um efeito de **resetar o contexto**; o baseline nativo nunca compactou.
2. **Não sustentado:** economia de **custo** (0,90, dentro do ruído de 0,93 ± 0,10); superioridade em Pareto; não inferioridade; transição ótima; H3 a H6, H8 e H9.
3. **Corrigido durante a execução:** o custo estava somado em duplicidade (D-CRH1). A conclusão inicial ("0,44 do custo") era errada e foi retirada após a revisão independente.

## Gates
| Gate | Status |
|---|---|
| GATE_CTX_30K | PASS (trivial; piso 34k) |
| GATE_CTX_60K | PASS |
| GATE_CTX_100K | PASS (apenas tarefas longas) |
| GATE_CTX_150K | PASS (A: 16 chamadas; B: 1) |
| GATE_SESSION_30K / 64K / 128K / 256K | PASS (cache_read incluso; não significa contexto grande) |

## Engenharia
Instrumentação por transcripts e `--resume` (sem patch em binário, sem proxy). 15 testes automatizados passando. B_HYBRID 1.0.0 congelado com SHA-256 (`10_MODELS/HYBRID_FROZEN.json`), limiares **não ajustados**. D-LH2 corrigido na versão nova (`SessionLedger2`: pico físico e lógico separados, sem fallback). 15LH preservado.

## Revisão independente
`reviewer2` encontrou 1 erro crítico de custo (D-CRH1, confirmado e corrigido) e 1 crítico metodológico (os 8 pares curtos são A/A, e só 3 pares testam o tratamento). Também apontou o viés de desenho a favor do reset, estatística agrupada indevida (retirada), arquivos novos não preservados (corrigido), piso do contexto 34k (e não 44k) e ordem e cache não verificáveis. Todos os pontos foram incorporados.
