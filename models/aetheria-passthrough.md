# Model card — `aetheria-passthrough`

- Política do motor: **M0**
- Status: **baseline** · Reino: The Archives (referência)
- Contexto completo, sem compressão (referência).
- Sem modelo aprendido (regra fixa).
- Escopo da evidência: famílias sintéticas de 8 arquétipos; qwen2.5-coder:7b Q4_K_M local (llama3.1:8b em DEV); prompt D1; sem validação em tráfego real

## Evidência

| Estudo | Tipo | Famílias | Qualidade | Δ vs passthrough | LCB Δ | Economia | LCB economia | Pior arquétipo | Veredito |
|---|---|---|---|---|---|---|---|---|---|
| 14-CONF | confirmatory | 128 | 0,815 | — | — | 0,000 | — | — | — |

Economia = 1 − tokens(modelo)/tokens(contexto completo), média por família; nos confirmatórios, T = entrada lógica + saída real.
LCB99 nos estudos DEV (Bonferroni); LCB95 nos confirmatórios.

## Notas

- economia medida contra o contexto completo renderizado (contrafactual) em benchmark; economia em produção precisa de telemetria real
- nenhuma promoção automática; troca de padrão exige nova versão do Static e decisão humana
