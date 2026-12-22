# CLI `aeth`

| Comando | O que faz |
|---|---|
| `aeth setup` | Confere o motor, o tokenizador (cache local), o Ollama (só modelos locais) e o venv do dashboard. Exit 0 = pronto |
| `aeth status` | Versão, motor ativo, modelo padrão, modo do Adaptive e telemetria |
| `aeth models [list]` / `aeth models show <id\|alias>` | Catálogo com a evidência confirmatória; model card completo |
| `aeth optimize --json req.json [--model auto] [--show-prompt]` | Devolve o prompt otimizado e o uso. Também aceita `--context-file arquivo --question "…"` ou stdin (`--json -`) |
| `aeth chat --json req.json [--llm-model qwen2.5-coder:7b]` | Otimiza e chama o LLM local (Ollama em 127.0.0.1). É o pedido explícito de inferência local |
| `aeth feedback --request-id <id> --value 1 [--source exact_match]` | Registra o rótulo de qualidade observado (alimenta métricas e Adaptive) |
| `aeth serve [--port 8799] [--allow-llm]` | API local (ver API.md); `/v1/chat` só responde com `--allow-llm` |
| `aeth usage` | Uso agregado por origem (economia contrafactual, qualidade observada, tokens por sucesso) |
| `aeth dashboard` | Painel Streamlit em http://127.0.0.1:8501 |
| `aeth evals ci [--n 40]` | Reexecuta fixtures congeladas (10-ROBUST e 14-CONF) e falha se ação, OOD, prompt ou tokens divergirem |
| `aeth prompt show skill\|agents\|format` | Mostra a skill e as instruções de agente |
| `aeth prompt install --target claude\|codex --dest DIR` | Copia a skill ou o AGENTS.md para a pasta indicada (nunca sobrescreve um AGENTS.md existente) |
| `aeth adaptive status\|drift\|recommend\|due\|evaluate` | Adaptive (SHADOW) |
| `aeth rollback [--dry-run] [--to 1.0.0 --confirm]` | Rollback do Static. Sem `--confirm` é sempre dry-run |
| `aeth openapi [--out arquivo]` | Imprime ou grava a especificação |

## Formato de entrada

```json
{"context": "…", "question": "…", "model": "auto"}
```

## Aliases de modelo

`auto` (padrão do Static ativo, hoje merlyn-1), `merlyn`, `aelyn`, `forge`, `passthrough`. Os nomes antigos (`trim`, `guard`, `lossless` e `aetheria-*`) continuam valendo como apelidos.

## Saídas reais

Ficam em `checks/`: `setup.json`, `chat_smoke.json` (resposta correta) e `evals_ci.json` (131/131).
