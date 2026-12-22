# Report for ChatGPT — MORSM-AI 08B.2 CONF (master pipeline)

**Pergunta.** A política congelada P11 tem perda de qualidade de até 5 pp em relação ao contexto completo, M0 (não inferioridade), e mantém qualidade absoluta de pelo menos 0,65 e economia de pelo menos 20 % em famílias novas? A política combina Extra Trees condicionado à ação com OOD Mahalanobis e escolhe a compressão L1 + recovery de menor custo que cumpre os limites inferiores de confiança.

**Desenho.**
- 256 famílias novas (8 arquétipos × 32), 6 casos cada, 2 braços.
- 3 072 chamadas ao qwen2.5-coder:7b local.
- IUT pré-registrado com críticos simulados.

**Resultado: 08B2_CONF_PASS.**

| Componente | Estimativa | t | Crítico |
|---|---|---|---|
| C1 (qualidade absoluta) | p̄ = 0,792 | 6,81 | 1,69 |
| C2 (não inferioridade) | d̄ = −0,0247, LCB95 −0,036 | 3,69 | 1,92 |
| C3 (economia) | s̄ = 0,528 | 17,1 | 1,70 |

**Ressalvas.**
- A P11 é significativamente pior que o M0 (Wilcoxon p < 0,001). O resultado é de não inferioridade, não de equivalência.
- O dano se concentra em git_diff (−12,5 pp) e mixed (−10,4 pp). No 08B.1-R, a ausência de dano por arquétipo era critério de elegibilidade. Por isso a promoção é NOT_AUTHORIZED.
- O CONF vem do mesmo gerador sintético do DEV, e o estrato OOD não foi executado.

**Perguntas ao revisor.**
1. O rebaixamento do critério por arquétipo a análise descritiva no SAP deve ser visto como fraqueza do pré-registro?
2. O fallback M0 em git_diff e mixed deve ser confirmado num CONF dedicado antes do 10-ROBUST?
3. A margem δ = 0,05 é defensável?
