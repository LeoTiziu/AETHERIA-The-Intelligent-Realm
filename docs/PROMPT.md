# PROMPT

| Arquivo | Para quê |
|---|---|
| [../prompts/SKILL.md](../prompts/SKILL.md) | Skill para Claude Code: quando usar o AETHERIA, como chamar e o que não fazer. Instale com `aeth prompt install --target claude --dest <pasta de skills>` |
| [../prompts/AGENTS.md](../prompts/AGENTS.md) | Instruções para agentes que leem AGENTS.md (Codex e outros). `aeth prompt install --target codex --dest <repo>` grava `AGENTS.aetheria.md` se já existir um AGENTS.md |
| [../prompts/PROMPT_FORMAT.md](../prompts/PROMPT_FORMAT.md) | O formato exato do prompt validado: system D1 e user com Context, Recovered excerpts, Question e a instrução `ANSWER:` |

## Regra principal

Envie ao LLM as `messages` devolvidas pelo AETHERIA **sem editá-las**. Só esse formato tem evidência.

O campo `context_view` (contexto entregue sem o envelope) existe para integrações. Usá-lo com outro prompt ou em tarefas abertas está fora do escopo validado.
