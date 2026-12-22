# Model card — `merlyn-1`

- Política do motor: **P11**
- Status: **champion** · Reino: MERLYN — The Intelligence
- A inteligência: escolhe, por requisição, a compressão estrutural com recovery mais barata que o preditor considera segura; OOD → compressão sem perdas; inviável → contexto completo.
- Artefato congelado: `runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib` (SHA256 `bc1f097c1e8dde6a8c5718248ef37337d08f39ae9e1fe4542ff0d85e1905b12c`)
- Escopo da evidência: famílias sintéticas de 8 arquétipos; qwen2.5-coder:7b Q4_K_M local (llama3.1:8b em DEV); prompt D1; sem validação em tráfego real

## Evidência

| Estudo | Tipo | Famílias | Qualidade | Δ vs passthrough | LCB Δ | Economia | LCB economia | Pior arquétipo | Veredito |
|---|---|---|---|---|---|---|---|---|---|
| 08B.2-CONF | confirmatory | 256 | 0,792 | -0,025 | — | 0,528 | — | — | 08B2_CONF_PASS |
| 14-CONF | confirmatory | 128 | 0,802 | -0,013 | -0,026 | 0,521 | 0,477 | git_diff -0.062 | passa C1–C4 (secundário) |
| 10-ROBUST (ruído de contexto) | dev | 40 | 0,854 | 0,002 | — | 0,534 | 0,422 | — | PASS R1–R4 |
| 11-CROSS (llama3.1:8b) | dev | 40 | 0,800 | 0,000 | -0,042 | 0,547 | — | — | — |

Economia = 1 − tokens(modelo)/tokens(contexto completo), média por família; nos confirmatórios, T = entrada lógica + saída real.
LCB99 nos estudos DEV (Bonferroni); LCB95 nos confirmatórios.

## Notas

- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
