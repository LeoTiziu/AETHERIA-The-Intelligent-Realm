# Auditoria de segurança pós-upgrade

Resultado: **PASS**. Script `UPGRADE/scripts/u7_security_audit.py`, exit 0; detalhes em `SECURITY_AUDIT.json`.

| Verificação | Resultado |
|---|---|
| Padrões de segredo na trilha JSONL (27 mil eventos, 12 padrões do redator) | 0 |
| Padrões de segredo no SQLite | 0 |
| Eventos com texto bruto | 0 (flags `store_raw_*` = false) |
| `local_only`, `auto_promote=false` | OK (a config recusa o contrário) |
| Endpoint do LLM | só loopback; modelos `:cloud` recusados (teste) |
| Hosts externos no código novo | nenhum |
| Dashboard | escuta só em 127.0.0.1:8501 (conferido com Get-NetTCPConnection), `gatherUsageStats=false`, banco aberto em modo `ro` |
| Sal dos pseudônimos | local (`telemetry/registry/local_salt.key`) e fora das exportações |
| Dependências | venv científico: só `+pyarrow` (sem dependências; numpy e pandas inalterados). Dashboard em venv separado |
| Push e commit | não realizados |

A redação foi testada em `test_redaction_no_secret_in_storage`, com:
- chaves `sk-`, AWS e GitHub;
- bearer, Authorization e cookie;
- connection string, `password=` e chave privada.
