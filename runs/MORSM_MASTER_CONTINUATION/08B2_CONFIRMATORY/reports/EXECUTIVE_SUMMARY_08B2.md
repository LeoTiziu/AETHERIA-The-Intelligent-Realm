# Sumário executivo — 08B.2 CONF

- **Estado: 08B2_CONF_PASS.** Nos três componentes (C1, C2 e C3) a H0 foi rejeitada contra valores críticos calibrados por simulação no SAP congelado.
- **Desenho:** 256 famílias novas, cada uma com 6 casos e 2 braços (P11 e M0), em 3 072 chamadas locais ao qwen2.5-coder:7b. A coleta usou 18,0 M tokens em 2,04 h, e o gate técnico passou nas 11 verificações (11/11).
- **Qualidade:** a P11 acertou 0,792 e o M0, 0,817. A diferença Δ = −2,5 pp tem limite inferior de −3,6 pp, dentro da margem de 5 pp.
- **Leitura do resultado:** a P11 é não inferior ao M0, mas não equivalente. A perda é real e significativa (Wilcoxon p < 0,001).
- **Economia de tokens:** 52,5 % (LCB95 49,2 %), ou 5,80 M contra 12,20 M.
- **Dano por arquétipo:** git_diff −12,5 pp e mixed −10,4 pp. Na camada SMALL, Δ = −5,1 pp.
- **Calibração:** a P11 é superconfiante no bin de probabilidade prevista acima de 0,95.
- **Decisão:** a P11 fica como campeã confirmada dentro do escopo. Não há promoção a produção. Fica recomendado o fallback para M0 em git_diff e em mixed, como política nova ainda a testar.
- **Próximo passo:** 09-MIX.
