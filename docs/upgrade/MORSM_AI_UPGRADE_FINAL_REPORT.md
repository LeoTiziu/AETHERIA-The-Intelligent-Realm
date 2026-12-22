# MORSM-AI — relatório final do upgrade Static + Adaptive + Telemetria

- Data (UTC): 2026-12-21.
- Autorização: `decisions/14CONF_UPGRADE.md` ("execute o prompt").
- **Estado terminal: `MORSM_UPGRADE_COMPLETE_14CONF_P11G_CONFIRMED`**, com ressalvas da revisão adversarial.
- Champion ativo: **P11**. A troca para P11G depende de decisão humana.

## Versões

| | Antes | Depois |
|---|---|---|
| Static | 1.0.0 (default P11G) | **1.1.0 ativa** (default **P11**; P11G = robust challenger). A 1.0.0 continua íntegra e é o alvo de rollback |
| Adaptive | protótipo offline (13) | v2 em **SHADOW**, `auto_promote=false`, registro em `telemetry/registry/adaptive/` |
| Telemetria | SQLite por campanha | esquema v1 (19 eventos), JSONL imutável + SQLite + Parquet, local-only |

## Equivalência

| Verificação | Resultado |
|---|---|
| 10-ROBUST DEV | 480/480 em ação, OOD, SHA do prompt, T_in P11, T_in M0 e regra P11G; D² máx. 1,3e-15 |
| llama (11-CROSS) | 120/120 |
| 14-CONF, pelo Static ativo | 768/768 × (P11, P11G, M0) iguais ao plano congelado |

## 14-CONF-P11G

1 536 chamadas locais em 128 famílias novas e independentes, gate PASS 11/11, 1,03 h.

**P11G × M0:**

| Métrica | Estimativa | LCB95 |
|---|---|---|
| q | 0,816 | 0,770 |
| Δ | +0,001 | −0,008 |
| economia | 0,373 | 0,320 |
| pior arquétipo | code −0,052 | — |

Os quatro critérios primários passam.

**P11 × M0:**

| Métrica | Estimativa | LCB95 |
|---|---|---|
| q | 0,802 | — |
| Δ | −0,013 | −0,026 |
| economia | 0,521 | — |
| pior arquétipo | git_diff −0,062 | — |

A P11 também passa os quatro critérios.

**P11G − P11:** Δq = +0,014, IC95 [0,003; 0,027] ⇒ `14CONF_P11G_CONFIRMED` pela regra pré-registrada.

**Ressalvas (revisão adversarial CONFIRMED_WITH_CAVEAT):**
1. O ganho é construtivo: vem só de git_diff e mixed, onde a P11G usa o M0.
2. A P11G custa 14,8 pp de economia frente à P11. Tokens por sucesso: 6 161 na P11G contra 4 773 na P11.
3. A escolha do champion é de risco × custo, não um achado estatístico.

**Estatística:** `analise_estatistica` sem problemas, exit 0, Friedman p = 0,069.

## Adaptive

- Drift entre replay e benchmark: as features não alertaram. Política e custo alertaram, mas é artefato da mistura de três políticas no benchmark. Drift não promove.
- challenger_v3, com calibrador escolhido em CV agrupada no treino (raw venceu Platt, isotônico e beta), foi **REJEITADO** em G7 (calibração 0,064 > 0,05). O champion tem 0,061 no mesmo lote, o que indica desvio de distribuição.
- Nenhuma promoção.

## Telemetria acumulada desde a ativação (`TELEMETRY_BASELINE_METRICS.json`)

| Origem / política | Requisições | Economia cf | Qualidade observada | Tokens/sucesso |
|---|---|---|---|---|
| benchmark (14-CONF) P11 | 768 | 51,9 % | 0,802 | 4 762 |
| benchmark P11G | 768 | 36,8 % | 0,816 | 6 150 |
| benchmark M0 | 768 | 0 % | 0,815 | 9 740 |
| replay P11 (10-ROB qwen 480 + 11-CROSS llama 120) | 600 | 53,2 % | 0,843 | 4 827 |
| synthetic (smoke real) | 1 | 0 % (OOD → M1) | — | — |
| real_world | 0 | — | — | — |

- "cf" = contrafactual: M0 renderizado sem chamada. Não é economia observada em produção.
- Overhead da telemetria: 36 ms por decisão (6,4 %).
- 0 erros de telemetria.

## Caminhos e comandos

| Item | Caminho ou comando |
|---|---|
| Banco | `telemetry/db/morsm_telemetry.sqlite` |
| Trilha imutável | `telemetry/raw/events_*.jsonl` |
| Parquet | `telemetry/parquet/` |
| Relatórios | `telemetry/reports/` |
| Dashboard | `morsm dashboard` → http://127.0.0.1:8501 |
| Status | `morsm status` |
| Registro | `morsm registry list` |
| Rollback | `morsm rollback --dry-run`; efetivo: `morsm rollback --to 1.0.0 --confirm` |

## Testes e segurança

Ver `TEST_REPORT.md` e `SECURITY_AUDIT.md`.
- 21 + 5 + 4 testes passaram.
- Uma falha esperada no 11-CROSS: um invariante de antes da coleta.
- Segurança PASS.

## Pendências reais

1. **Decisão humana sobre o champion.** Manter a P11, mais econômica, ou adotar a P11G, mais segura em git_diff e mixed. Adotar exige o Static 1.2.0 e um registro em `decisions/`.
2. **Uso real (15_REAL_WORLD).** Não há tráfego real, então a origem `real_world` está vazia. A economia observada em produção é ainda desconhecida.
3. **Calibração do Adaptive.** G7 falha até para o champion em famílias novas. É preciso revisar o gate ou recalibrar com dados reais.
4. **Teste do 11-CROSS.** O invariante de antes da coleta precisa de uma versão nova do teste.
5. **Commit e push.** Não feitos; exigem autorização.
