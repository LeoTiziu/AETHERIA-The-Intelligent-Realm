# 14-CONF-P11G — relato para revisor externo

**Desenho:** confirmação independente com 128 famílias novas e 1 536 chamadas locais, comparando M0, P11 e P11G (P11G derivada).

**Resultados:**
- P11G × M0: Δ +0,001 (LCB −0,008) e economia 0,373 (LCB 0,320). Passa nos critérios.
- P11: também passa, com economia 0,521.
- P11G − P11: Δq +0,014 (IC95 0,003–0,027) ⇒ estado CONFIRMED pela regra.
- O ganho é construtivo (vem de git_diff e mixed).

**Perguntas ao revisor:**
1. Um desempate só por qualidade é adequado quando a outra política economiza 14,8 pp a mais?
2. Deve-se exigir um limiar de relevância na próxima confirmação?