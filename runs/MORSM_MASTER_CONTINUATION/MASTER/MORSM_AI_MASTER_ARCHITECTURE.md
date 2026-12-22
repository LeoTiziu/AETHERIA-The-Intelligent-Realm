# MORSM-AI — Arquitetura

## Componentes (`morsm_ai/static/engine.py`)

| Componente | Função | Origem |
|---|---|---|
| TokenAccountingEngine | contagem exata de tokens pelo chat template do Qwen2.5-Coder @2e1fd397, igual ao `prompt_eval_count` do qwen | 08A |
| ContextFeatureExtractor | features F1 do contexto e da pergunta | 08B.1 |
| ContextRouter | tipo de contexto (code, log, json, git_diff…) | 08A |
| SpecialistRegistry | especialistas; a P11 global foi mantida pelo 08B.1-S | 08B.1-S |
| QualityPredictor | Extra Trees ação-condicional (folha 5), p e U por ação | 08B.1-R |
| OODDetector | Mahalanobis Ledoit–Wolf, limiar 4,6715 (q* 0,99) → M1 | 08B.1-R |
| CompressionEngine / RecoveryEngine | L0 lossless, L1 estrutural e recovery BM25 + identificadores, ações P01–P09 (R, B) | 08A/08A-2 |
| MixtureComposer | A estrutural, R relevância, N vizinhança; orçamento β | 09-MIX |
| RobustPolicySelector | mín. T_pred sujeito a p − λU ≥ 0,65 e d − λdU ≥ −0,05; senão M0 | 08B.1-R |
| FallbackController | P11G: git_diff/mixed → M0 | 10-ROBUST |
| TelemetryLogger | JSONL por decisão | 12 |
| VersionRegistry | SHA256 de 10 arquivos conferidos na inicialização | 12 |

## Adaptive (`morsm_ai/adaptive/`)

- `registry.py`: log de eventos append-only, ponteiro CHAMPION, operações promote/reject/rollback, sem deleção.
- `monitor.py`: PSI, KS e energia; taxa OOD; resíduo de calibração; gates §67; domínios candidatos (KMeans, suporte ≥ 50, ≥ 5 famílias).

## Interfaces

CLI `python -m morsm_ai.static {verify, decide, json, serve, observe, dashboard}`; HTTP só em 127.0.0.1. Adaptadores em `morsm_ai/static/adapters/README.md`.

## Fluxo

Ver a Figura 1 em `MORSM_AI_MASTER_FINAL_REPORT.md`.
