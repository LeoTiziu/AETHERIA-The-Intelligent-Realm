# Relatório de migração

| Passo | Resultado |
|---|---|
| 0 Descoberta | Static 1.0.0 (default P11G), Adaptive offline (13), CLI `python -m morsm_ai.static` |
| 1 Backup | `UPGRADE/backup/PRE_UPGRADE_20261221T203446Z/`: 112 arquivos, somente leitura, SHA conferido |
| 2 Inventário e hashes | `PRE_UPGRADE_*` (inventário, manifesto, SHA256SUMS, config, ambiente, dependências) |
| 3 Testes pré-migração | 3/3 com exit 0 |
| 4 Static | versões imutáveis em `morsm_ai/static/versions/`: 1.0.0 (cópia byte a byte) e **1.1.0 (default P11, P11G como robust challenger)**. O `STATIC_CONFIG.json` original não foi tocado |
| 5 Equivalência | 480/480 PASS → `ACTIVE.json` = 1.1.0 (registrado em `telemetry/registry/static_versions.jsonl`) |
| 6–7 Adaptive | `morsm_ai/adaptive/` v2, modo **SHADOW**. Registro em `telemetry/registry/adaptive/` com o histórico do 13 importado. challenger_v3 treinado e REJEITADO (G7) |
| 8–9 Telemetria | `telemetry/` (JSONL imutável, SQLite, Parquet, relatórios, snapshots, registry); esquema v1 com 19 eventos |
| 10 Dashboard | Streamlit em venv separado, 7 páginas, 127.0.0.1 |
| 11 Registry | versões do Static e do Adaptive, append-only |
| 12 Testes | ver `TEST_REPORT.md` |
| 13 Coleta | telemetria ativa. `real_world` vazia (não há tráfego de produção). Carregados: replay (600) e benchmark (2 304). Smoke real: 1 |
| 14 Baseline | `TELEMETRY_BASELINE_METRICS.json`; relatórios em `telemetry/reports/` |
| 15–17 14-CONF | protocolo, poder (G = 128, poder 0,983 no cenário conservador), corpus independente; freeze `136f4481…` |
| 18 Execução | 1 536 chamadas, gate PASS |
| 19 Análise | **`14CONF_P11G_CONFIRMED`**, revisão CONFIRMED_WITH_CAVEAT |
| 20 Relatórios | este diretório |

**Incidente E14:** cópias acidentais do corpus do 08B.2 dentro da pasta do 08B.2. Foram movidas para quarentena; nenhum histórico foi alterado. Ver `incidents/`.
