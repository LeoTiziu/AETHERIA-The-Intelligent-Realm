# Frente de Pareto — qualidade × tokens (DEV; REAL_EXECUTION)

Nenhum escore agregado é usado. A tabela mostra as médias de sessão; cada ponto da figura `pareto_quality_vs_tokens_with_SAFE` é uma sessão.

| Braço | Acerto (média de sessões) | Tokens físicos por sessão (média) | Dominado? |
|---|---:|---:|---|
| A_SAFE | **0,860** | 535.314 | não (maior qualidade) |
| B_STATIC | 0,830 | **157.517** | não (menor custo com qualidade alta) |
| A_FULL | 0,818 | 396.077 | **sim**, pelo B: B tem acerto ≥ com 40 % dos tokens |
| A_WINDOW | 0,519 | 164.908 | **sim**, pelo B: mais tokens e muito menos acerto |

- **Trade-off real:** passar do B para o A_SAFE compra ≈ +0,03 de acerto (IC inclui 0) por ≈ 3,4 × os tokens.
- **Eficiência informacional** (acerto ÷ mil tokens de entrada, média por chamada): B 0,187; A_WINDOW 0,113; A_FULL 0,086. Métrica alternativa, acerto por milhão de tokens acumulados da sessão: B 5,3; A_SAFE 1,6; A_FULL 2,1. Nenhuma das duas substitui a frente de Pareto.
- **Custo e latência:** custo monetário NA (local). A latência é só descritiva por causa do cache de prefixo (`LIMITATIONS.md` item 20).

## Pareto simulado da RSM (SIMULATED, oráculo de disponibilidade)
A figura `rsm_pareto_simulated` mostra os 15 pontos do CCF, as misturas e as referências. O ponto escolhido (CCFm00: 4.000/1.500/750) fica no joelho entre ≈ 4,9k tokens e 0,97 de disponibilidade. Misturas sem HOT (0, ½, ½) chegam a 0,965 com 1,7k tokens, fora da região pré-registrada, e são candidatas a um próximo experimento.
