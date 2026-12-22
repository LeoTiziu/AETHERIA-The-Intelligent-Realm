# Model card — `aelyn-1`

- Política do motor: **P11G**
- Status: **robust_challenger** · Reino: AELYN — The Guardian
- A guardiã: merlyn-1 com fallback ao contexto completo para diffs (git_diff) e contextos mistos; mais segura nesses tipos, menos econômica.
- Artefato congelado: `runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib` (SHA256 `bc1f097c1e8dde6a8c5718248ef37337d08f39ae9e1fe4542ff0d85e1905b12c`)
- Escopo da evidência: famílias sintéticas de 8 arquétipos; qwen2.5-coder:7b Q4_K_M local (llama3.1:8b em DEV); prompt D1; sem validação em tráfego real

## Evidência

| Estudo | Tipo | Famílias | Qualidade | Δ vs passthrough | LCB Δ | Economia | LCB economia | Pior arquétipo | Veredito |
|---|---|---|---|---|---|---|---|---|---|
| 14-CONF | confirmatory | 128 | 0,816 | 0,001 | -0,008 | 0,373 | 0,320 | code -0.052 | 14CONF_P11G_CONFIRMED |
| 10-ROBUST (ruído de contexto) | dev | 40 | 0,854 | 0,002 | — | 0,375 | 0,244 | — | PASS R1–R4 |
| 11-CROSS (llama3.1:8b) | dev | 40 | 0,808 | 0,008 | -0,025 | 0,394 | — | — | — |

Economia = 1 − tokens(modelo)/tokens(contexto completo), média por família; nos confirmatórios, T = entrada lógica + saída real.
LCB99 nos estudos DEV (Bonferroni); LCB95 nos confirmatórios.

## Notas

- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
