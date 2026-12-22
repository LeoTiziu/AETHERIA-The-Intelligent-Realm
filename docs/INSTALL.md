# Instalação nos agentes (Claude Code, Codex, Antigravity)

```bat
aeth install all       :: ou: aeth install claude | codex | antigravity
aeth install status
```

| Agente | Skill | Servidor MCP `aetheria` (stdio) |
|---|---|---|
| Claude Code | `~/.claude/skills/aetheria/SKILL.md` | `claude mcp add -s user aetheria …` (escopo usuário; status **Connected**) |
| Codex | `~/.codex/skills/aetheria/SKILL.md` | bloco `[mcp_servers.aetheria]` acrescentado ao `~/.codex/config.toml`. Os outros servidores ficam intactos e o TOML é validado |
| Antigravity | `~/.gemini/config/skills/aetheria/SKILL.md` e `MORSM-AI/.agents/skills/aetheria/SKILL.md` | `mcpServers.aetheria` em `~/.gemini/config/mcp_config.json` |

## Ferramentas MCP

| Ferramenta | Função |
|---|---|
| `aetheria_optimize` | prompt otimizado e uso de tokens |
| `aetheria_chat` | otimiza e responde com o Ollama local. Habilitada por `AETHERIA_ALLOW_LLM=1` na configuração instalada |
| `aetheria_models` | catálogo e evidência |
| `aetheria_usage` | uso acumulado |
| `aetheria_feedback` | rótulo de qualidade |

## Substituição da skill antiga

- A skill `morsm-ai-static` v0.1.0 era um prompt de política experimental, **não** a P11 validada. Ela foi removida do Claude Code, do Antigravity e de `MORSM-AI/.agents/skills`.
- Cópias foram guardadas em `AETHERIA/install/backup/`.
- Todo arquivo de configuração alterado foi copiado antes para `AETHERIA/install/backup/`. O registro fica em `install/INSTALL_LOG.jsonl`.

## Desfazer

1. Copie de volta os arquivos de `install/backup/`.
2. Rode `claude mcp remove aetheria -s user`.
3. Remova o bloco `[mcp_servers.aetheria]` do `config.toml` e a chave `aetheria` do `mcp_config.json`.

Reinicie cada agente para ele carregar o servidor MCP.
