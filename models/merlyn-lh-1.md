# Model card — `merlyn-lh-1`

- Tipo: **modelo de sessão (contextos grandes)** · política **LH-STATIC-1.0.1**
- Status: **experimental_dev** · Reino: MERLYN — Long Horizon (memória de sessão)
- Memória de sessão para LLM local: HOT (recente) + WARM (resumos estruturais) + COLD (recuperação BM25) + ledger de fatos críticos e checkpoints; o prompt nunca passa do teto do modelo. Para sessões que acumulam dezenas a centenas de milhares de tokens.
- Como usar: ferramenta aetheria_session (start / add / ask)
- Escopo da evidência: 15-LONG-HORIZON: sessões roteirizadas de compreensão de repositório (16–48 passos), qwen2.5-coder:7b local (num_ctx 24576); 9 sessões DEV + emenda A_SAFE; sem validação em tráfego real nem no Claude

## Evidência (exploratória; números lidos dos relatórios)

### 15LH-DEV (sessões longas, qwen2.5-coder:7b) (dev)

| Medida | Valor |
|---|---|
| sessões | 9 |
| qualidade (acerto por chamada) | 0,812 |
| qualidade do histórico integral (truncado pelo runtime) | 0,805 |
| qualidade do melhor baseline (histórico integral cortado no teto) | 0,868 |
| Δ vs melhor baseline (pareado por sessão) | -0,030 |
| IC95 do Δ | -0,108 a 0,056 |
| economia de tokens vs histórico integral (físico) | 0,606 |
| economia de tokens vs melhor baseline | 0,706 |
| acerto em fatos críticos | 1,000 |
| maior sessão (tokens acumulados) | 265295 |
| maior contexto numa chamada | 6800 |
| veredito | não inferioridade NÃO demonstrada (n = 9 sessões); economia de tokens clara |

## Notas

- Nenhum destes resultados é confirmatório; não inferioridade de qualidade não foi demonstrada.
- Economia de tokens não é economia de custo: no Claude Code quase todo o tráfego é cache_read, o item mais barato.
- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
