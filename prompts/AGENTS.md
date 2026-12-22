# AETHERIA — instruções para agentes (Codex, Claude Code ou outro, via AGENTS.md)

Quando a tarefa for uma pergunta objetiva sobre um contexto longo e o LLM for local:

1. Chame o AETHERIA antes do LLM:
   - CLI: `aeth optimize --json req.json --show-prompt`;
   - ou `POST http://127.0.0.1:8799/v1/optimize` com `{"context", "question", "model": "auto"}`.
2. Use as `messages` devolvidas sem editá-las. O formato de resposta validado é `ANSWER: <valor>`.
3. Registre `usage.saving_pct_cf` como economia **contrafactual**, não como economia observada.
4. Se a qualidade da resposta for conhecida: `POST /v1/feedback {"request_id", "value"}`.
5. Não use o AETHERIA para gerar código, resumir ou fazer tarefas abertas (fora do escopo validado). Não altere o modelo padrão.
