# Pareto real (qualidade × tokens × custo × retrabalho × latência)

Nenhum escore agregado. Dados por par em `PAIR_TABLES.md`; figuras `pooled_pareto_quality_vs_tokens` e `pooled_pareto_quality_vs_cost`.

| Eixo | A nativo (12 pares) | B híbrido (12 pares) | Observação |
|---|---:|---:|---|
| Qualidade (`quality_score`) | 0,991 | 0,991 | idêntica em 12/12 pares |
| `task_success` | 11/12 | 11/12 | a falha é o critério literal do P11 |
| Tokens do provedor | 17,70 M | 13,09 M | B menor em 10 de 12 pares |
| Custo de tabela (US$) | 6,58 | 6,01 | B menor em 9 de 12 pares; razão 0,91 |
| Retrabalho (eventos) | 1 | 2 | sem sinal |
| Tempo de parede (s) | 1.343 | 1.317 | praticamente igual |
| Chamadas | 250 | 244 | |

## Leitura
- **Não há diferença desfavorável ao B demonstrada em nenhum eixo** (o retrabalho 2 × 1 e as negações de permissão 31 × 17 não têm base para conclusão), e ele só é *visivelmente* melhor em tokens, e isso apenas nos 3 pares em que trocou de sessão (razão 0,56).
- Em **custo**, a diferença (0,91 no total; 0,90 nos tratados) está **dentro do ruído A/A** (0,93, DP 0,10). Em 3 dos 12 pares o B saiu mais caro (P07 1,06, P08 1,06 e P12 1,03).
- Portanto, B **não é Pareto-superior demonstrado**: com qualidade igual e saturada, ele fica **fracamente não dominado**; o ganho em tokens vem com custo de tabela igual dentro do ruído, e com mais negações de permissão de ferramenta no B (31 contra 17 nos pares longos).
- B_STATIC_1_0_1 (secundário): **NOT_EXECUTED**.
