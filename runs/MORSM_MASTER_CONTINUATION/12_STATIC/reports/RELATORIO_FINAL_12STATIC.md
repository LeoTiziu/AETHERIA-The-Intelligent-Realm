# MORSM-AI — Passo 12-STATIC: relatório final

- Data (UTC): 2026-12-21.
- Versão: **MORSM-AI-Static-1.0.0**.
- Config congelada (write-once): `morsm_ai/static/STATIC_CONFIG.json`, SHA256 `c16519e75ecdbc9afdc2f82f077cd5f83e8d31dddd5605161774324857bedefb`.
- **Estado: `12STATIC_FROZEN_EQUIVALENT`.**

## 1. O que foi congelado

| Item | Valor |
|---|---|
| Política padrão | P11G: campeão formal do 10-ROBUST pela regra de CVaR10, rotulado variante pós-hoc |
| Alternativas declaradas | P11 (empatada em qualidade, +0,16 de economia), M0 (baseline) |
| Modelo da política | P11 congelada `runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib` (SHA bc1f097c…), não reajustada |
| OOD | Mahalanobis Ledoit–Wolf, limiar 4,6715 → M1 |
| Fallback | tipos git_diff e mixed → M0 (P11G) |
| Misturas | MX_b20_AX_N e MX_b40_E_RN, reprovadas no 10-ROBUST, só para pesquisa |
| Tokenizador lógico | Qwen2.5-Coder-1.5B-Instruct @2e1fd397 (chat template) |
| Alvo | qwen2.5-coder:7b, num_ctx 24 576, saída 128 |
| Integridade | 10 arquivos com SHA256, conferidos em toda inicialização (`VersionRegistry.verify`) |

## 2. Arquitetura (`morsm_ai/static/`)

TokenAccountingEngine → ContextFeatureExtractor → ContextRouter → QualityPredictor / OODDetector (P11) → RobustPolicySelector → FallbackController → CompressionEngine/RecoveryEngine ou MixtureComposer → TelemetryLogger (JSONL) → VersionRegistry.

Interfaces (CLI `python -m morsm_ai.static`):

| Comando | Função |
|---|---|
| `verify` | confere a integridade |
| `decide` | decide para uma entrada |
| `json` | stdin → stdout |
| `serve` | HTTP só em 127.0.0.1: POST /decide, GET /health |
| `observe` | observação |
| `dashboard` | painel HTML local |

Os adaptadores para skill, Codex e Claude Code estão em `adapters/README.md`.

O Static **não chama nenhum LLM**: devolve o prompt comprimido e a contabilidade.

## 3. Verificação (sem LLM, sem rede)

| Teste | Resultado |
|---|---|
| `verify` | ok, 10 arquivos, exit 0 |
| pytest `morsm_ai/static/tests/test_static.py` | **5 passed**, exit 0 |
| Equivalência completa com o 10-ROBUST DEV (`scripts/equivalence_static.py`) | **480/480** ação P11, 480/480 flag OOD, 480/480 regra P11G, 480/480 prompt SHA e T_in de todos os braços físicos. PASS, exit 0 |
| Painel | `dashboard/STATIC_DASHBOARD.html` gerado (0 decisões de telemetria) |

Correção durante o passo: o teste da CLI usava um ambiente vazio demais (faltava o diretório home para o cache do tokenizador). O ambiente agora herda o do processo. Nenhum código congelado mudou.

## 4. Analisador estatístico

`nao-aplica` neste passo: não há modelo ajustado nem comparação nova. A equivalência é exata (binária). As métricas de desempenho são as do 10-ROBUST e do 11-CROSS.

## 5. Recomendação

**PASS** (congelamento e equivalência). Promoção a produção: NÃO AUTORIZADA (§1).
