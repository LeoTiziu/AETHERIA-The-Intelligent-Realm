# MORSM-AI — Passo 13-ADAPTIVE: relatório final

- Data (UTC): 2026-12-21. Execução offline, sem chamadas ao LLM. Script: `scripts/run_adaptive_cycle.py`, seed 20280701.
- **Estado: `13ADAPTIVE_CYCLE_COMPLETE_CHALLENGER_REJECTED`.** O champion_v1 (P11 congelada) foi mantido.

## 1. Objetivo

Demonstrar o ciclo do §64–§68 de ponta a ponta: telemetria → rótulos → drift → dataset candidato → challenger → validação offline → gates → decisão → rollback. O Static nunca é atualizado.

## 2. Desenho

- **Produção simulada:** os logs do 10-ROBUST DEV (40 famílias × 3 tamanhos × 4 ruídos).
- **Referência de drift:** o DEV do 08B.1.
- **Lotes por família, estratificados por arquétipo:**
  - lote A, com 16 famílias, só para treino;
  - lote B, com 24 famílias, só para validação.
- **challenger_v2:** mesmo estimador da P11 (Extra Trees ação-condicional, folha 5, λ 0, q* 0,99), reajustado com as linhas do 08B.1 mais 534 linhas rotuladas do lote A (3 030 linhas).
- **Validação por replay no lote B:** só é avaliável a ação do challenger que foi observada no log. A cobertura avaliável é um gate.
- **Gates do §67** (LCB por bootstrap de famílias):

| Gate | Critério |
|---|---|
| qualidade | ≥ 0,65 |
| não inferioridade | vs M0 e vs champion ≥ −0,05 |
| economia | ≥ 0,20 |
| calibração | erro ≤ 0,05 |
| OOD | — |
| pior domínio | — |
| robustez | — |

## 3. Drift

| Recorte | DRIFT | Sinais | Taxa OOD (ref 0,010) |
|---|---|---|---|
| Z0 limpo | não | — | 0,025 |
| Z1/Z2 com ruído | **sim** | features (7 alertas), calibração | 0,017 |
| todos | sim | features, calibração | 0,021 |

O PSI de arquétipo é 0. O bloco de ruído desloca as features de tamanho e composição. Isso é coerente com o desenho do 10-ROBUST.

## 4. Challenger e decisão

| Métrica (lote B, 24 famílias) | Valor | Gate |
|---|---|---|
| Cobertura avaliável | 0,951 | — |
| LCB q | 0,771 | PASS |
| LCB Δ vs M0 | −0,017 | PASS |
| LCB Δ vs champion | 0,000 | PASS |
| LCB economia | 0,420 | PASS |
| Erro de calibração | **0,064** | **FAIL** (> 0,05) |
| Pior arquétipo | code, −0,056 | PASS |
| OOD / robustez | — | PASS |

- **Decisão: REJECT.** O challenger_v2 fica registrado como REJECTED, e o champion_v1 continua CHAMPION.
- O challenger escolheu ação diferente do champion em 12 de 274 casos avaliáveis.

**Analisador estatístico** (`analise_estatistica grupos`, q por família × política: champion_v1, challenger_v2, M0):
- SEM PROBLEMAS DETECTADOS, exit 0.
- Friedman = 0,000, p = 1,000: as médias por família são idênticas no replay.

## 5. Domínio OOD candidato

SUPORTE_INSUFICIENTE: 10 casos OOD, abaixo do mínimo de 50. Nenhum especialista novo foi criado.

## 6. Rollback

Num registro de teste separado (`registry_rollback_test/`):
1. promoção forçada do challenger_v2;
2. rollback.

O resultado é champion_v1 = CHAMPION, sem apagar eventos (versions.jsonl append-only). `rollback_teste_ok = true`.

## 7. Recomendação

**PASS COM RESSALVAS** para o mecanismo adaptativo. Não há ganho do challenger a promover. Nenhuma atualização online sem validação. Nenhuma promoção a produção.
