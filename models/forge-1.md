# Model card — `forge-1`

- Política do motor: **M1**
- Status: **baseline** · Reino: FORGE — The Engineer
- O engenheiro: só compressão sem perdas (L0). Determinístico e sem risco de perda de informação; economia pequena.
- Sem modelo aprendido (regra fixa).
- Escopo da evidência: famílias sintéticas de 8 arquétipos; qwen2.5-coder:7b Q4_K_M local (llama3.1:8b em DEV); prompt D1; sem validação em tráfego real

## Evidência

| Estudo | Tipo | Famílias | Qualidade | Δ vs passthrough | LCB Δ | Economia | LCB economia | Pior arquétipo | Veredito |
|---|---|---|---|---|---|---|---|---|---|
| 10-ROBUST (ruído de contexto) | dev | 40 | 0,846 | -0,006 | — | 0,047 | 0,032 | — | falha R1–R4 |

Economia = 1 − tokens(modelo)/tokens(contexto completo), média por família; nos confirmatórios, T = entrada lógica + saída real.
LCB99 nos estudos DEV (Bonferroni); LCB95 nos confirmatórios.

## Notas

- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
