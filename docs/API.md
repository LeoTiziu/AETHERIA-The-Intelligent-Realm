# API local (v1)

- Base: `http://127.0.0.1:8799`. Iniciar com `aeth serve` (ou `aeth serve --allow-llm` para habilitar `/v1/chat`). A API só aceita loopback.
- Especificação: `GET /openapi.json` (OpenAPI 3.1), também em [../openapi.json](../openapi.json).
- Autenticação: opcional. Se `AETHERIA_API_TOKEN` estiver definido, use `Authorization: Bearer <token>`. As rotas `/health/*`, `/v1/system/version` e `/openapi.json` são abertas.
- Erros: `{"error": {"type": "aeth_api_error", "code": "aeth_<motivo>", "message": "…", "request_id": "…"}}`, com o mesmo id no cabeçalho `x-aeth-request-id`.

| Rota | Descrição |
|---|---|
| `GET /health/live` | o processo está vivo |
| `GET /health/ready` | o motor carregou (503 se estiver degradado, por exemplo sem tokenizador) |
| `GET /v1/system/version` | versão do produto e da API |
| `GET /v1/models`, `GET /v1/models/{id}` | catálogo e model card com evidência |
| `POST /v1/optimize` | `{context, question, model?, origin?, project?, session?, include_prompt?}` → prompt otimizado e uso, sem chamar o LLM |
| `POST /v1/chat` | igual ao anterior e chama o Ollama local (`llm_model?`), devolvendo `answer` |
| `POST /v1/feedback` | `{request_id, value, source?}` |
| `GET /v1/usage` | uso agregado por origem |
| `GET /v1/adaptive` | estado do Adaptive |

## Resposta de `/v1/optimize` (resumo)

```json
{
  "id": "…", "object": "aetheria.optimization", "model": "aetheria-trim-1", "policy": "P11",
  "engine": "MORSM-AI-Static-1.1.0", "action": "P01", "kind": "log", "ood": false,
  "messages": [{"role": "system", "content": "You are a helpful assistant."}, {"role": "user", "content": "Context:\n<<<\n…"}],
  "context_view": "…", "prompt_sha256": "…",
  "usage": {"input_tokens_logical": 1694, "baseline_input_tokens_logical_cf": 7035, "tokens_saved_cf": 5341, "saving_pct_cf": 75.9, "counterfactual": true,
            "provider_input_tokens": null, "provider_output_tokens": null, "logical_output_tokens": null},
  "timing_ms": {"decision": 441.6, "total": …, "telemetry": …}
}
```

- Campos indisponíveis vêm como `null`, nunca como 0.
- `*_logical` é a contagem pelo tokenizador Qwen; `provider_*` vem do runtime e só aparece no `/v1/chat`; `*_cf` é contrafactual.

Exemplos de uso: [../examples/curl.md](../examples/curl.md) e [../examples/client.py](../examples/client.py).
