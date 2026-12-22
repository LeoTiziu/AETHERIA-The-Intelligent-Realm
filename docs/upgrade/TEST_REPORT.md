# Relatório de testes do upgrade

Os testes não fazem inferência real (`MORSM_NO_REAL_LLM=1`; rede e porta 11434 bloqueadas nos testes unitários). A exceção é o smoke real declarado abaixo.

| Suíte | Resultado | Exit |
|---|---|---|
| Pré-migração (`PRE_UPGRADE_TEST_RESULTS.md`): Static 5 testes, `verify` 1.0.0, registro Adaptive | 5 passed; ok; ok | 0 |
| `tests_upgrade/test_upgrade.py` | **21 passed** | 0 |
| `morsm_ai/static/tests/test_static.py` (pós-upgrade) | 5 passed | 0 |
| `planning/14CONF/tests/test_14conf.py` | 4 passed | 0 |
| `planning/11CROSS/tests/test_11cross.py` | 3 passed, 1 failed (ver nota) | 1 |
| Equivalência pós-upgrade | 480/480 × 6 verificações; D² máx. 1,3e-15; llama 120/120 | 0 |
| Equivalência no 14-CONF (`BENCHMARK_14CONF_INGESTION.json`) | 768/768 em P11, P11G e M0 | 0 |
| CLI (`cli_checks/`): status, registry list, rollback --dry-run, telemetry status/export/report ×3, adaptive status/due/evaluate/recommend/drift | todos | 0 |
| Smoke real: `morsm optimize --run-llm` (qwen local, 1 chamada) | `ANSWER: req-7731` (correta); provedor 2 091 + 10 tokens, lógicos 9 na saída | 0 |
| Dashboard ao vivo (`/_stcore/health` = ok) e AppTest das 7 páginas | 7/7 sem exceção | 0 |
| Auditoria de segurança | PASS | 0 |

**Cobertura do `test_upgrade`:**
- candidatos iguais ao runtime e às decisões congeladas;
- pipeline igual ao Static ponta a ponta;
- separação de tokens (null em vez de 0);
- campos do provedor e campos inesperados;
- falhas do LLM: timeout, servidor/GPU indisponível;
- guarda contra endpoint remoto e `:cloud`;
- esquema e evento inválido;
- redação;
- rebuild do banco com linha malformada;
- DB locked sem perda de evento;
- falha de telemetria sem quebrar a decisão;
- tokenizador ausente → M0 degradado;
- troca de versão, rollback, adulteração e registro corrompido;
- registro Adaptive corrompido;
- drift; calibradores; gates; shadow sem alterar a saída;
- replay e agregações; config que proíbe auto_promote; dashboard.

**Correção durante o upgrade:** `morsm optimize --json` passou a aceitar JSON com BOM (`utf-8-sig`). `cli.py` não faz parte dos hashes da 1.1.0.

**Nota sobre a falha do 11-CROSS:**
- `test_fake_run`, linha 64, afirma que o diretório REAL ainda não tem `raw/`. Era um invariante de antes da coleta.
- Depois da coleta real do 11-CROSS, a asserção falha por construção. O fake run em si passou (gate PASS, 600 chamadas).
- O teste está no manifesto congelado do 11-CROSS, por isso não foi alterado.
- Não é regressão do upgrade.
