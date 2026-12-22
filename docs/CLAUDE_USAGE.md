# Consumo do Claude Code (contador por hook)

> Codex, Ollama (local e cloud) e Antigravity: veja [USAGE.md](USAGE.md).

O AETHERIA mede a **economia do que passa por ele**. Para medir também o **consumo do próprio agente**, um hook do Claude Code conta os tokens de cada resposta.

## Como funciona

| Peça | O que faz |
|---|---|
| Hook `Stop` e `SessionEnd` | ao fim de cada resposta, lê só o trecho novo do transcript da sessão (incremental, ~80 ms) e grava um registro por chamada |
| `aetheria/agent_usage.py` | converte o uso real informado pelo provedor em registros; só biblioteca padrão |
| `telemetry/raw/claude_usage_AAAAMMDD.jsonl` | trilha append-only; o estado incremental fica em `telemetry/registry/claude_hook_state.json` |
| Painel do reino (seção "Consumo"), linha de status e ferramenta MCP `aetheria_report` | mostram hoje, total, por dia e os pedidos que mais consumiram |

## O que é gravado

- Por chamada: tokens de entrada, de criação de cache, de leitura de cache e de saída, tokens de raciocínio, modelo, horário, número de chamadas de ferramenta, se foi subagente, e identificadores **pseudonimizados** (HMAC com o sal local) de sessão, projeto, pedido e mensagem.
- **Nunca** o texto de pedidos, respostas ou ferramentas. Há teste que garante isso.
- As contagens são **do provedor** (campo `usage` do transcript), não estimadas. Foi validado contra uma contagem independente de uma sessão de 88 MB: 1 081 chamadas, mesmos totais de entrada, cache e saída.

## Como ler os números

- "Tokens novos" = entrada + criação de cache: o que realmente foi enviado de novo.
- "Do cache" = parte do contexto que foi relida do cache. No Claude Code costuma passar de 95 %, porque cada chamada reenvia o histórico.
- O consumo do Claude Code **não** é economia do AETHERIA. O Claude Code gerencia o próprio contexto; o AETHERIA só reduz o que passa por `aetheria_optimize`, `aeth optimize` ou pela API.

## Comandos

```bat
aeth claude install-hook     :: instala o hook em ~/.claude/settings.json (preserva os outros hooks; backup em install/backup)
aeth claude uninstall-hook   :: remove só o hook do AETHERIA
aeth claude backfill         :: lê o histórico dos transcripts deste projeto (--all-projects para todos)
aeth claude report           :: relatório em JSON
```

O hook nunca bloqueia nem falha: sai sempre com 0 e registra erros em `telemetry/raw/hook_errors.jsonl`. Na primeira resposta de uma sessão nova ele só marca o ponto de partida, sem ler o histórico (use o backfill para isso).