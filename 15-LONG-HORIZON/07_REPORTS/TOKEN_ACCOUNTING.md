# Contabilidade de tokens

## Definições (não misturar)
- **Físicos**: tokens informados pelo provedor. No Ollama: `prompt_eval_count` e `eval_count`. No Claude: `input`, `cache_read`, `cache_creation` e `output` do transcript.
- **Lógicos**: tokens contados localmente com o tokenizador Qwen2.5 (revisão fixa `2e1fd397…`) no template de chat exato. Medem o que foi **enviado**.
- `session_tokens_cumulative` = Σ (input + output) **físicos** de todas as chamadas da sessão. `logical_tokens_cumulative` é a soma equivalente em tokens lógicos.
- Métrica que o provedor não informa vale `NA_PROVIDER` (no Ollama: cache, ferramentas). Nada é estimado em silêncio. Custo monetário: `NA`, porque o LLM é local e não há tabela de preço verificada.

## Verificações (REAL_EXECUTION)
| Verificação | Resultado |
|---|---|
| Paridade lógico = físico nas chamadas sem truncamento (DEV) | **750/750 idênticas** (diferença 0) |
| Chamadas com truncamento silencioso detectado (DEV, A_FULL) | 113 de 288. O runtime avaliou 12.290 tokens (≈ num_ctx/2) em vez do prompt enviado |
| Truncamento no B_STATIC / A_WINDOW | 0 / 0 |
| Erro do provedor | 1 (A_FULL, DEV09 passo 37, prompt lógico de 45.501 tokens: HTTP 500 nas duas tentativas). Sessão marcada `physical_complete = False` |
| Cache de prefixo | não altera a contagem (só o tempo), como já reconciliado no 08B; por isso a latência é só descritiva |
| Reexecução de DEV01 (B_STATIC) | respostas, contagens e ações idênticas em 16/16 chamadas (`08_DATA/REPRO_CHECK/REPRO_CHECK.json`) |

## Totais por braço (DEV, 9 sessões)
| Braço | Físicos acumulados (Σ sessões) | Lógicos acumulados | Média de entrada física por chamada | Pico físico |
|---|---:|---:|---:|---:|
| A_FULL | 3.564.695 | 6.594.819 | 12.409 | 24.504 |
| A_SAFE (Emenda 1; 240 chamadas novas + 48 reutilizadas do A_FULL) | 4.817.825 | ≈ igual (0 truncamentos) | 16.724 | 24.030 |
| A_WINDOW | 1.484.169 | 1.483.881 | 5.150 | 6.248 |
| B_STATIC | 1.417.657 | 1.417.369 | 4.918 | 6.800 |

No A_FULL, o físico é **menor** que o lógico porque o runtime descartou a parte truncada. A economia "real" depende da referência:
- contra o que o A_FULL de fato processou (físico): razão B/A por sessão de **0,394** (IC95 0,360–0,425), cerca de 61 % de economia;
- contra o que um agente sem gestão **enviaria** (lógico): razão **0,273** (IC95 0,216–0,338), cerca de 73 % de economia.

## Defeitos de contabilidade encontrados
- **D-LH2**: quando falta a contagem física (chamada com erro), `context_tokens_peak` e `context_tokens_current` caíam para o valor lógico. Isso afetou uma única linha do DEV. A análise recalcula o pico só com os valores físicos. Correção no runtime: pendente para a próxima versão, porque mudar o código agora invalidaria o freeze 1.0.1.
- **D-LH3** (só no script de análise): o critério de telemetria completa exigia `retention_score` também nas perguntas que não são FACT, onde o campo é `None` por definição. Corrigido em `analyze.py`.
