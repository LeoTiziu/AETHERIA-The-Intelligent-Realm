# 10-ROBUST — Revisão científica

## Achado

P11 e P11G não são inferiores ao M0, com δ = 0,05, em cada condição de ruído (LCB99 de Δ_Z ≥ −0,033). Ambos mantêm economia grande (LCB99 ≥ 0,24) em 40 famílias inéditas.

## Interpretação

- A economia da P11 não depende do corpus do 08B.2 (0,525 lá; 0,534 aqui).
- O distrator de log não desloca a qualidade de nenhum braço de forma mensurável.
- As misturas fixas do 09-MIX economizam mais, mas perdem qualidade em arquétipos estruturados (json_tool). Uma política por caso (P11), que recua ao M0 quando não é viável (28 % dos casos), protege esses arquétipos.

## Comparação

- Com o 08B.2: o dano em git_diff (−12,5 pp) não se repetiu (Δ = 0). Isso sugere que aquele efeito era instável ou específico daquele corpus.
- Com o 09-MIX: MX_b20_AX_N era viável lá (q 0,823) e reprovou aqui em json_tool. É o padrão de *winner's curse* que a revisão do 09-MIX apontou.

## Limitação

Ver `LIMITATIONS_10ROB.md`, sobretudo o ruído estreito e a escolha frágil do campeão.

## Avaliação do método

- Pré-registro com freeze; gates aplicados como escritos.
- α = 0,01 com Bonferroni; unidade família; nenhuma mudança de critério depois dos dados.
- Adequado para triagem robusta (DEV). Não substitui uma confirmação independente sob ruído mais forte.
