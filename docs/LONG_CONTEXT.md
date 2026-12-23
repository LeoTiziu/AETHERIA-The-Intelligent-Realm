# HORIZON — contextos grandes no AETHERIA (0.2.0)

Os modelos originais (`merlyn-1`, `aelyn-1`, `forge-1`) decidem **por requisição** e foram validados com contextos de ≈ 4–16k tokens. Acima disso a trava OOD do `merlyn-1` cai para compressão sem perdas, o que é seguro mas não economiza. O HORIZON leva o AETHERIA para **sessões**, onde o contexto passa de dezenas a centenas de milhares de tokens, com dois modelos novos vindos dos estudos 15-LONG-HORIZON e 16-CLAUDE-REAL-HORIZON. O código congelado dos estudos é verificado por SHA-256 antes de cada uso: se mudar, o AETHERIA recusa.

## `aelyn-hybrid-1` — Claude Code (sessão longa)
- **O que faz:** acompanha o contexto ativo da sessão e, quando ele fica grande, gera um *handoff* para continuar numa sessão nova com contexto pequeno. Não usa LLM, não altera o Claude Code e não instala hooks.
- **Contexto ativo** = `input + cache_read + cache_creation` da última chamada (lido do transcript). **Contexto de conversa** = ativo − ativo da 1.ª chamada (o piso de system e ferramentas).
- **Zonas** (limiares congelados, sobre o contexto de conversa): 🟢 FULL < 30k · 🟡 PREPARE < 60k · 🟠 SELECTIVE < 100k · 🔴 PRESSURE ≥ 100k.
- **Handoff** contém todos os pedidos do usuário verbatim (inclusive documentos anexados; pedidos acima de 30k caracteres são cortados com aviso e ponteiro para o transcript), o `git status` e o `diff --stat`, o resultado dos testes (se você informar o comando), a última resposta do assistente (só em SELECTIVE) e os arquivos relevantes.

```powershell
aeth context                                 # contexto ativo e zona da sessão mais recente desta pasta
aeth context --session <id>                  # de uma sessão específica
aeth handoff --tests "python -m pytest -q"   # imprime o texto e o grava em registry/handoffs/
# depois: /clear no Claude Code e cole o texto
```
- **MCP:** `aetheria_context_status`, `aetheria_handoff`.
- **Statusline:** mostra `ctx 152k 🔴 PRESSURE → aeth handoff` ao lado do placar.

**Evidência** (piloto exploratório, Claude Code real, `claude-sonnet-5-6`; números em `models/aelyn-hybrid-1.md`):
- nos 3 pares em que houve troca de sessão, ≈ 44 % menos tokens do provedor, quase todos de `cache_read`;
- qualidade sem diferença observada (saturada);
- custo a preço de tabela B/A ≈ 0,90, **dentro do ruído** dos pares sem troca (0,93 ± 0,10): economia de custo não demonstrada;
- tarefas com desenho favorável ao reset; não há comparação com `/compact` nem `/clear` manual.

## `merlyn-lh-1` — LLM local (sessão longa)
- **O que faz:** memória HOT (eventos recentes) + WARM (resumos estruturais) + COLD (tudo, com recuperação BM25) + ledger de fatos críticos e checkpoints, do Static LH 1.0.1. O prompt nunca passa do teto do modelo.
- **MCP:** `aetheria_session` com `action` = `start` | `add` (`kind` file|user) | `ask` (com `run_llm=true` responde no Ollama local, se `AETHERIA_ALLOW_LLM=1`) | `info`. As sessões ficam em memória enquanto o servidor MCP estiver vivo; o conteúdo frio é gravado em `registry/lh_sessions/<id>/`.

**Evidência** (DEV, `qwen2.5-coder:7b`, 9 sessões de 16–48 passos; números em `models/merlyn-lh-1.md`):
- ≈ 61 % menos tokens que o histórico integral e ≈ 71 % menos que o melhor baseline;
- qualidade 0,03 abaixo do melhor baseline (IC95 −0,11 a +0,06): não inferioridade não demonstrada;
- sessões até 265k tokens acumulados, sem truncamento.

## O que NÃO mudou
- `aetheria_optimize`/`aetheria_chat` e os modelos por requisição são os mesmos (P11/P11G congelados). Os modelos de sessão não podem ser passados a `optimize`: o AETHERIA recusa e indica a ferramenta certa.
- Nada aqui é confirmatório. A economia informada é de **tokens**; custo e qualidade não têm diferença demonstrada.

## Automático no Claude Code (hooks)
Instalado por `aeth claude install-hook` (remove com `uninstall-hook`). Vale para toda conversa, nova ou continuada, sem precisar pedir:

| Momento | O que acontece |
|---|---|
| depois de cada ferramenta | a saída é compactada **sem perda** (JSON minificado, cores e repetições removidas, conferido por reconstrução); o mesmo comando com a mesma saída vira um aviso curto. `Read` e `Edit` ficam intactos |
| fim de cada resposta | recibo do pedido: chamadas, tokens, contexto, economia automática e retrabalho |
| `/clear` numa conversa grande | o handoff é gravado e a conversa nova sabe onde ele está |
| depois de compactar | os pedidos do usuário voltam na íntegra (até 9 mil caracteres; os mais antigos ficam apontados no transcript) |

**Teto de contexto.** `aeth claude autocompact --tokens 300000` grava a configuração oficial `autoCompactWindow`: o Claude Code resume a conversa sozinho perto desse tamanho. Sem `--tokens`, volta ao padrão. É aqui que está o ganho: em 47 conversas reais (7.030 chamadas, média de 353 mil tokens relidos por chamada), uma **simulação** indica cerca de 50 % menos contexto relido com teto de 300 mil e 61 % com 200 mil. As saídas de ferramenta sem perda somam só cerca de 0,2 %. A compactação é um resumo feito pelo Claude: pode perder detalhes, e o efeito na qualidade não foi medido.

A compressão com perdas da MERLYN (P11) **não** é usada no automático: em saídas reais ela descartou a linha perguntada na maioria dos casos.
Codex, Antigravity e Copilot: só coleta de consumo (Codex e Antigravity) e uso sob pedido.
