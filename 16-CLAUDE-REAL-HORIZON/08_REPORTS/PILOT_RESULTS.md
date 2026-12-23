# Resultados do PILOT (REAL_EXECUTION_CLAUDE; exploratório)

Dados: `05_PILOT/PILOT_RESULTS.json` (P01–P08), `PILOT_LONG_RESULTS.json` (P09–P12), `POOLED_RESULTS.json` (estratos), CSV de chamadas, turnos e sessões. Tabela por par: `PAIR_TABLES.md`. Custos já corrigidos (D-CRH1).

## Execução
- **SMOKE:** R1 (US$ 0,88 inflado; nota: o custo declarado do SMOKE também sofria o D-CRH1) e R2, para 1 tarefa, 2 braços, 2 turnos. R1 mostrou negações de permissão em comandos compostos e uso de PowerShell só no B; o R2 repetiu com a allowlist ampliada e PowerShell bloqueado nos dois braços. Sem vazamento de segredos nos dados (varredura por `sk-ant-`, `Bearer`, `x-api-key`, tokens).
- **PILOT curto (P01–P08):** 8 pares × 2 braços × 4 turnos. Interrompido uma vez por limite de cota do provedor no P05 B (Emenda 1); o braço interrompido foi preservado e refeito.
- **PILOT longo (P09–P12), Emenda 2 pós-hoc:** 4 pares × 2 braços × 6 turnos. Zonas do B_HYBRID observadas: FULL 15 turnos, PREPARE 2, SELECTIVE 2, PRESSURE 1 (3 trocas de sessão).
- Total real: 24 braços, 30,8 M tokens do provedor, ≈ US$ 12,6 a preço de tabela, ≈ 45 min de execução.

## Principais resultados
| Pergunta | Resultado |
|---|---|
| Claude Code real roda com o B_HYBRID? | Sim, sem quebrar tool calls; mais negações de permissão no B (31 contra 17 nos longos) |
| Telemetria do provedor correta? | Sim para tokens (4 campos brutos; reuso de prefixo 100 %). Custo teve D-CRH1, corrigido |
| Qualidade | idêntica em 12/12 pares (0,991 dos dois lados); saturada |
| Tokens (tratados, n = 3) | B/A = 0,56 (0,42–0,74) |
| Tokens (A/A, n = 9) | B/A = 0,92 (0,75–1,12): ruído |
| Custo de tabela (tratados) | B/A = 0,90 (0,75–1,03); **dentro do ruído A/A** (0,93; DP 0,10) |
| Contexto ativo máximo | A 171.493; B 152.407 |
| Gates por chamada | 30k PASS (trivial), 60k PASS, 100k PASS (só pares longos), 150k PASS (A: 16 chamadas; B: 1) |
| Retrabalho | 1 (A) e 2 (B) eventos; sem sinal |
| Poder / n | qualidade sem variância; `POWER_ANALYSIS_CLAUDE.md` |

## Estatística obrigatória (`analise_estatistica.py`)
Rodada sobre os 12 pares agrupados (tokens, custo, qualidade): sem ERRO. Mesmo assim, os resultados foram **retirados** da conclusão e movidos para `07_ANALYSIS/superseded_pooled_tests/`, porque (a) misturavam 9 pares A/A com 3 tratados, (b) o custo estava inflado, e (c) a qualidade é constante. A inferência é por estrato e descritiva.
