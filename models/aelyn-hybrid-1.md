# Model card — `aelyn-hybrid-1`

- Tipo: **modelo de sessão (contextos grandes)** · política **CLAUDE-HYBRID-1.0.0**
- Status: **pilot** · Reino: AELYN — Session Guardian (troca de sessão com handoff)
- Para o Claude Code: acompanha o contexto ativo da sessão (zonas FULL/PREPARE/SELECTIVE/PRESSURE) e, quando o contexto de conversa passa de 60k/100k, gera um handoff determinístico (pedidos do usuário verbatim, estado do git, testes, última resposta) para continuar numa sessão nova.
- Como usar: ferramentas aetheria_context_status e aetheria_handoff; CLI aeth context / aeth handoff; statusline
- Escopo da evidência: 16-CLAUDE-REAL-HORIZON: Claude Code 2.1.356, claude-sonnet-5-6, ambiente limpo; 12 tarefas reais pareadas (PILOT exploratório), só 3 com troca de sessão; tarefas com desenho favorável ao reset

## Evidência (exploratória; números lidos dos relatórios)

### 16CRH-PILOT (Claude Code real) (pilot)

| Medida | Valor |
|---|---|
| pares no piloto | 12 |
| pares em que houve troca de sessão | 3 |
| qualidade, Claude Code nativo | 0,963 |
| qualidade, com handoff | 0,963 |
| pares com diferença de qualidade | 0 |
| tokens do provedor B/A | 0,559 |
| faixa por par | 0,424 a 0,745 |
| cache_read B/A | 0,534 |
| custo a preço de tabela B/A | 0,898 |
| ruído do custo B/A em pares sem troca (média, DP) | média 0,928; DP 0,105 |
| veredito | tokens do provedor menores nos pares com troca; custo de tabela não distinguível do ruído; qualidade sem diferença (saturada); não inferioridade não demonstrada |

## Notas

- Nenhum destes resultados é confirmatório; não inferioridade de qualidade não foi demonstrada.
- Economia de tokens não é economia de custo: no Claude Code quase todo o tráfego é cache_read, o item mais barato.
- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
