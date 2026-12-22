<p align="center"><img src="assets/concept_art.png" alt="Aetheria — arte conceitual" width="760"></p>

<h1 align="center">AETHERIA</h1>
<h3 align="center">The Intelligent Realm</h3>

<p align="center"><b>Onde cada token tem um propósito.</b><br><i>Where every token has a purpose.</i></p>

> **Welcome to Aetheria.** A realm where intelligence, efficiency and trust exist in balance.

```
                     AETHERIA
                  The Intelligent Realm
                         👑
                      MERLYN
                  The Intelligence
              ┌──────────┴──────────┐
             ⚙️                    🛡️
           FORGE                  AELYN
       The Engineer             The Guardian
         Efficiency                Trust
              └──────────┬──────────┘
                       ✨ AI
```

O AETHERIA decide, para cada requisição, quanto do contexto (logs, código, JSON, diffs, documentos) enviar a um LLM. Aplica compressão estrutural com recuperação dos trechos relevantes à pergunta e só comprime quando o preditor de qualidade considera seguro.

| | | |
|---|---|---|
| 🧙 **MERLYN** — The Intelligence | decide e aprende | preditor de qualidade, política P11/P11G e Adaptive (SHADOW, sem promoção automática) |
| ⚙️ **FORGE** — The Engineer | eficiência | contagem exata de tokens, compressão L0/L1, recovery, misturas |
| 🛡️ **AELYN** — The Guardian | confiança | detecção OOD, fallbacks, gates G1–G12, redação de segredos, só local, rollback |

Todo o universo (regiões, ecossistema, paleta): [docs/REALM.md](docs/REALM.md). O motor de pesquisa por trás é o **MORSM-AI** (Aetheria Labs).

## O ecossistema

| Produto | O que é | Como entrar |
|---|---|---|
| **Aetheria Console** | CLI `aeth` e API local `127.0.0.1:8799` | [docs/CLI.md](docs/CLI.md) · [docs/API.md](docs/API.md) |
| **Consumo por agente e modelo** | Claude Code (hook), Codex (rollouts), Ollama local e `:cloud` (proxy medidor), Antigravity (só atividade): tokens reais, sem texto | [docs/USAGE.md](docs/USAGE.md) · [Claude Code](docs/CLAUDE_USAGE.md) |
| **Aetheria Realm** | o reino interativo: guardiões, grimórios, mapa e feed ao vivo | `aeth realm` · [docs/REALM_PANEL.md](docs/REALM_PANEL.md) |
| **Aetheria Observatory** | painel de BI, gráficos e evolução dos modelos | `aeth bi` · [docs/BI.md](docs/BI.md) |
| **Aetheria Guild** | skill e servidor MCP no Claude Code, Codex e Antigravity | `aeth install all` · [docs/INSTALL.md](docs/INSTALL.md) |
| **Aetheria Labs** | experimentos, evidência e regressão | [docs/RESULTS_ANALYSIS.md](docs/RESULTS_ANALYSIS.md) · `aeth evals ci` |

Os quatro pilares técnicos: **CLI** · **PROMPT** ([docs/PROMPT.md](docs/PROMPT.md), [prompts/](prompts/)) · **API** ([openapi.json](openapi.json)) · **MODEL** ([docs/MODEL.md](docs/MODEL.md), [models/](models/)).

## Os modelos e a evidência (lidos dos relatórios)

| Modelo | Evidência confirmatória | Qualidade vs contexto completo | Economia de tokens |
|---|---|---|---|
| 🧙 `merlyn-1` (padrão, P11) | 08B.2 (256 famílias) e 14-CONF (128 famílias novas) | não inferior (Δ −0,025 e −0,013; margem −0,05) | ~52–53 % |
| 🛡️ `aelyn-1` (P11G) | 14-CONF | não inferior (Δ +0,001) e mais seguro em diffs e contextos mistos | ~37 % |

- ⚙️ `forge-1` (compressão sem perdas, M1) é o modelo de risco zero; `passthrough` é o contexto completo, usado como referência.
- **Escopo:** famílias sintéticas de 8 arquétipos, qwen2.5-coder:7b local, resposta em uma linha. **Ainda sem validação em tráfego real.**
- A economia é **contrafactual**: comparação com o contexto completo, sem fazer a segunda chamada.

## Início rápido (Windows)

```bat
aeth setup                                       :: confere motor, tokenizador, Ollama e dashboards
aeth optimize --json examples\large_request.json :: 7 035 → 1 694 tokens neste exemplo (−75,9 %, contrafactual)
aeth chat --json examples\request.json           :: otimiza e responde com o LLM local
aeth serve --allow-llm                           :: Console (API) em http://127.0.0.1:8799
aeth bi                                          :: Observatory em http://127.0.0.1:8510
aeth install all                                 :: Guild: skill + MCP nos agentes
aeth evals ci                                    :: regressão contra as decisões congeladas
```

## Garantias do reino

- **Local:** API, BI e dashboard escutam só em 127.0.0.1. O LLM é Ollama em loopback; modelos `:cloud` são recusados.
- **Privacidade:** a telemetria guarda hashes, contagens e decisões, nunca o texto bruto. Segredos são redigidos.
- **Reprodutível:** o motor congelado tem os hashes conferidos a cada inicialização.
- **Seguro:** o Adaptive só roda em SHADOW. Trocar o modelo padrão exige decisão humana e uma nova versão do Static; há rollback.

## Estrutura

```
aetheria/   pacote: cli, api, mcp_server, install, warehouse, models, engine, evals
prompts/    SKILL.md, AGENTS.md, PROMPT_FORMAT.md
models/     model cards (gerados dos relatórios)
bi/         Aetheria Observatory (Streamlit)
docs/       REALM, CLI, API, PROMPT, MODEL, INSTALL, BI, RESULTS_ANALYSIS
assets/     arte conceitual
tests/      testes do produto
```
