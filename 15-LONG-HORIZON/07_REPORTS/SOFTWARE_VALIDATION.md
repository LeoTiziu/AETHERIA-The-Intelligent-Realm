# Validação de software

## Testes automatizados
Comando: `python -m pytest 15-LONG-HORIZON/tests -q`. Última execução: **18 passed**, código de saída 0. Os testes rodam sem LLM, com o adapter usando `post` falso, e tudo em `tmp_path`.

| Área | Teste |
|---|---|
| Configuração | validação de campos, modo inválido, orçamento acima do teto do provedor |
| Contabilidade | `SessionLedger` com `NA_PROVIDER`, detecção de truncamento, normalização de usage, escalas |
| Agregação de sessão | acumulado = Σ(input + output) da sessão; nenhum truncamento com o adapter falso |
| Memória | DEDUPLICATE só com bytes idênticos; versão modificada substitui a antiga; ARCHIVE + RETRIEVE; fato fixado sobrevive à compactação |
| Teto do provedor | BUDGET_SHRINK mantém o prompt ≤ teto; `ContextOverflow` quando fatos e pergunta não cabem (nunca truncamento silencioso) |
| Checkpoint | restauração confere o `state_hash`; COLD corrompido é rejeitado |
| Fatos críticos | heurística (decision/update) e `retention_score` |
| OOD | coluna constante e colinear descartadas; ponto distante sinalizado; limiar leave-one-group-out |
| Controlador | OOD → CONSERVATIVE; risco → QUALITY; checkpoint no intervalo |
| Adapters | Ollama normaliza o usage (cache = `NA_PROVIDER`); o adapter do Claude é só leitura e `execute` levanta `BlockedExternal` |
| Telemetria | evento sem campo obrigatório é rejeitado |
| Adaptive | promotion gate (PROMOTE, INSUFFICIENT_DATA); o shadow nunca é aplicado |
| Campanha | trava de execução (`RUN.lock`) |

## Validação em execução real
- SMOKE (66 chamadas), PILOT (288) e DEV (864) sem exceção não tratada. Houve 1 HTTP 500 do Ollama no A_FULL, registrado como erro com 1 retry.
- Restauração do último checkpoint ao fim de cada sessão B_STATIC: **9/9 OK** no DEV, 4/4 no PILOT.
- Reexecução de DEV01: **idêntica** em 16/16 chamadas.
- Integridade do freeze: o `run --stage DEV` confere os SHA-256 do código do pacote e da configuração antes de rodar.

## Defeitos encontrados e corrigidos durante a execução
| ID | Defeito | Correção | Efeito |
|---|---|---|---|
| D-LH1 | `context_churn` gravado depois da montagem (pós-decisão), mas lido pelo OOD antes | harness usa o churn da chamada anterior; freeze 1.0.1 reconstrói o churn do PILOT com deslocamento de uma posição; 1.0.0 preservado em `05_MODELS/superseded/` | encontrado antes do DEV; o 1.0.0 nunca foi usado |
| D-LH2 | pico de contexto caía para a contagem lógica em chamada com erro | análise recalcula só com a contagem física; runtime pendente | 1 linha do DEV |
| D-LH3 | critério de telemetria completa exigia `retention_score` fora das perguntas FACT | `analyze.py` corrigido | gates passaram de FAIL (falso) para o estado real |
| — | texto da projeção de recursos dizia "registrada antes do PILOT" quando o PILOT já rodava | texto corrigido com a cronologia real | — |
