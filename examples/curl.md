# Exemplos com curl (PowerShell ou cmd; a API precisa estar rodando com `aeth serve`)

```bat
curl http://127.0.0.1:8799/health/ready
curl http://127.0.0.1:8799/v1/models
curl -X POST http://127.0.0.1:8799/v1/optimize -H "Content-Type: application/json" --data-binary @examples\large_request.json
curl -X POST http://127.0.0.1:8799/v1/chat     -H "Content-Type: application/json" --data-binary @examples\request.json
curl -X POST http://127.0.0.1:8799/v1/feedback -H "Content-Type: application/json" -d "{\"request_id\": \"<id>\", \"value\": 1, \"source\": \"exact_match\"}"
curl http://127.0.0.1:8799/v1/usage
```

Com token (se `AETHERIA_API_TOKEN` estiver definido): acrescente `-H "Authorization: Bearer %AETHERIA_API_TOKEN%"`.
