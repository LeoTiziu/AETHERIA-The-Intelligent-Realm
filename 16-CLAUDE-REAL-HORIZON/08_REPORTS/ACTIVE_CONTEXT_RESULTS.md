# Contexto ativo por chamada (REAL_EXECUTION_CLAUDE)

Piso: a 1.ª chamada de cada braço já tem **34,1–34,2k** de contexto ativo (system + ferramentas; 24 braços, min 34.128, máx 34.216), então o limiar de 30k é atingido por construção. (A sonda inicial e o SMOKE mediram 38–44k com outra configuração; o valor válido para os pares é o de 34,2k.)

| Gate (contexto ativo por chamada) | Resultado | Chamadas A | Chamadas B | Maior contexto |
|---|---|---:|---:|---|
| GATE_CTX_30K | **PASS (trivial: piso ≈ 34k)** | 250 | 244 | A 171.493; B 152.407 |
| GATE_CTX_60K | PASS | 107 | 55 | |
| GATE_CTX_100K | **PASS só nos pares longos** | 54 | 9 | |
| GATE_CTX_150K | PASS só nos pares longos | 16 | **1** (152.407, P09) | |

Gates acumulados (por sessão): GATE_SESSION_30K, 64K, 128K e 256K: PASS nos 12 pares, nos dois braços (0,5 a 3,9 M tokens do provedor por tarefa). Como o `cache_read` entra na soma, esses gates são fáceis; não significam contexto grande.

## Por faixa de contexto (média por chamada; n = chamadas)
| Faixa ativa | A n | A cache_read | B n | B cache_read |
|---|---:|---:|---:|---:|
| < 50k | 109 | 38.318 | 135 | 38.968 |
| 50–75k | 72 | 59.085 | 93 | 57.179 |
| 75–100k | 15 | 75.009 | 7 | 75.622 |
| 100–125k | 17 | 109.197 | 3 | 86.051 |
| 125–150k | 21 | 131.899 | 5 | 133.049 |
| 150k+ | 16 | 161.017 | 1 | 145.108 |

O A fez **54 chamadas com ≥ 100k** (média de ≈ 130k de cache lido cada); o B fez 9, todas dentro de um único turno de leitura de módulo, antes de poder trocar de sessão.

## Limitação estrutural do B_HYBRID 1.0.0
A política decide **entre turnos do usuário**. Se um único turno lê módulos enormes (turno 2 das tarefas longas), o contexto cresce dentro do turno sem intervenção: B chegou a 152k no P09, 101k no P11 e 96k no P12. Só no turno seguinte houve a troca de sessão, e o contexto de conversa caiu de 118k, 67k e 61k para 15k, 12k e 11k. Agir dentro do turno exigiria hooks (PreCompact/PostToolUse) que não foram instalados; ver NEXT_ACTION.

A compactação automática do Claude Code **não ocorreu em nenhuma das 12 sessões do A** (janela de 1 M), então o baseline nativo deixa o contexto crescer até o fim da tarefa.
