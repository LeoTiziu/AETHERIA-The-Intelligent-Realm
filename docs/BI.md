# BI — painel de resultados e acompanhamento dos modelos

```bat
aeth bi            :: ingere tudo e abre http://127.0.0.1:8510
aeth bi ingest     :: só atualiza o warehouse e grava um snapshot no histórico
aeth results add --study REAL01 --policy P11 --llm qwen2.5-coder:7b --quality 0.81 --delta -0.01 --economy 0.48 --notes "avaliação em tarefas reais"
aeth results history
```

## Dados

| Arquivo | Natureza | Conteúdo |
|---|---|---|
| `bi/results_warehouse.sqlite` | derivado; reconstruído a cada ingestão | tabelas `studies`, `model_results`, `archetype_results`, `adaptive_cycles`, `telemetry_daily` |
| `registry/results_history.jsonl` | **append-only** | um snapshot por ingestão: leaderboard, contagens, totais da telemetria, fontes ausentes |
| `registry/manual_results.jsonl` | **append-only** | resultados registrados à mão (uso real, novos LLMs, avaliações externas) |

**Fontes lidas automaticamente:**
- relatórios do 08B.2, 09-MIX, 10-ROBUST, 11-CROSS, 14-CONF, 08B.1-S, 12-STATIC e 13-ADAPTIVE;
- o estado de todos os estudos anteriores (`runs/*/…/DECISION*.json`);
- os ciclos do Adaptive;
- a telemetria diária por origem, política e modelo.

Nenhum número é digitado.

## Páginas

| Página | Conteúdo |
|---|---|
| Visão geral | KPIs, evidência confirmatória, todos os estudos com estado e revisão |
| Modelos (leaderboard) | dispersão qualidade × economia por estudo e LLM; Δ por estudo frente à margem −0,05 |
| Evolução | trajetória de economia, qualidade e Δ dos modelos ao longo dos estudos e histórico das ingestões |
| Arquétipos | mapa de calor de Δ por arquétipo × modelo e qualidade por arquétipo |
| Produção e telemetria | requisições, tokens originais e usados, economia (cf), qualidade e tokens por sucesso por origem e política |
| Adaptive | erro de calibração × gate G7 e matriz de gates G1–G12 por challenger |
| Recursos | chamadas e tokens por estudo |
| Registro de resultados | como registrar, resultados manuais, histórico de ingestões |

## Para melhorar com o tempo

1. Usar o AETHERIA com `origin=real_world`, que é o padrão da CLI e do MCP.
2. Registrar a qualidade observada com `aeth feedback` ou a ferramenta `aetheria_feedback`.
3. Rodar `aeth bi ingest` periodicamente.
4. Quando `aeth adaptive due` indicar, treinar um challenger novo. Uma promoção só ocorre com gates aprovados e decisão humana.
