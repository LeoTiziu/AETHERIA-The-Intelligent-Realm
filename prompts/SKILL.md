---
name: aetheria
description: Reduz os tokens de contexto antes de perguntar algo a um LLM local sobre um contexto longo (logs, código, JSON, diffs, documentos), e acompanha sessões longas do Claude Code (contexto ativo, zona e handoff para uma sessão nova). Use quando houver um contexto grande e uma pergunta objetiva sobre ele, quando uma sessão do Claude Code estiver muito longa, ou quando o usuário quiser economizar tokens com o motor AETHERIA local.
---

# AETHERIA — skill de redução de contexto

O AETHERIA decide, por requisição, a compressão mais barata que o preditor considera segura. O prompt resultante é o mesmo que foi validado nos experimentos confirmatórios.

## Quando usar
- Há um contexto longo (milhares de tokens) e uma pergunta objetiva sobre ele, com resposta curta (um identificador, um valor, um nome).
- O LLM de destino é local (Ollama). O motor foi validado com qwen2.5-coder:7b; com o llama3.1:8b, só em DEV.

## Quando NÃO usar
- Tarefas abertas (escrever código, resumir, raciocinar em várias etapas): fora do escopo validado.
- Contexto curto (algumas centenas de tokens): a economia é desprezível.

## Como usar

1. Monte um JSON `{"context": "...", "question": "..."}`.
2. Otimize pela CLI:
   ```
   aeth optimize --json req.json --model auto --show-prompt
   ```
   Ou pela API local: `POST http://127.0.0.1:8799/v1/optimize`.
3. Envie ao LLM exatamente as `messages` devolvidas (system + user). Elas pedem a resposta numa linha: `ANSWER: <valor>`.
4. Para otimizar e responder num passo só: `aeth chat --json req.json` (Ollama local).
5. Se souber se a resposta estava certa, registre o rótulo: `aeth feedback --request-id <id> --value 1`.

## Informar o resultado ao usuário (sempre)

- Depois de cada uso, mostre ao usuário a linha `report` da resposta (tokens antes → depois e economia da requisição, mais o placar do dia).
- Quando o usuário pedir o placar, chame `aetheria_report` e mostre o total do dia e o total por agente.
- Se souber se a resposta final estava certa, chame `aetheria_feedback` (valor 1 ou 0). É assim que a qualidade real é medida com o tempo.

## Modelos

| Modelo | Uso |
|---|---|
| `merlyn-1` | a inteligência: padrão e o mais econômico |
| `aelyn-1` | a guardiã: mais segura em diffs e contextos mistos, menos econômica |
| `forge-1` | o engenheiro: só compressão sem perdas |
| `passthrough` | sem compressão |
| `aelyn-hybrid-1` | sessão longa do Claude Code: zona do contexto e handoff para sessão nova (ferramentas `aetheria_context_status` e `aetheria_handoff`) |
| `merlyn-lh-1` | sessão longa com LLM local: memória HOT/WARM/COLD (ferramenta `aetheria_session`) |

## Contextos grandes (HORIZON, desde a 0.2.0)

Para sessões longas, em que o contexto passa de dezenas de milhares de tokens:

- **Claude Code (`aelyn-hybrid-1`).** `aetheria_context_status` (ou `aeth context`) mostra o contexto ativo da sessão e a zona: 🟢 FULL < 30k de conversa, 🟡 PREPARE < 60k, 🟠 SELECTIVE < 100k e 🔴 PRESSURE ≥ 100k. A statusline também mostra. Em SELECTIVE ou PRESSURE, ofereça ao usuário `aetheria_handoff` (ou `aeth handoff`): ele monta um texto com todos os pedidos do usuário verbatim, o estado do git, os testes (se você passar o comando), a última resposta e os arquivos relevantes. O usuário abre uma sessão nova (`/clear`) e cola o texto. Nunca troque de sessão por conta própria.
- **LLM local (`merlyn-lh-1`).** `aetheria_session` com `start`, depois `add` (conteúdo lido, mensagens do usuário com decisões) e `ask` (devolve as messages com o prompt montado dentro do teto do modelo: memória recente + resumos + trechos recuperados + fatos críticos).
- **Evidência (exploratória, diga isso ao usuário):**
  - no piloto com Claude Code real, a troca de sessão reduziu os tokens do provedor em ≈ 44 % nos 3 pares em que ocorreu, sem diferença de qualidade observada; mas o custo a preço de tabela ficou dentro do ruído (economia de custo **não** demonstrada);
  - no LLM local, a memória de sessão usou ≈ 60–71 % menos tokens que históricos integrais, com qualidade 0,03 abaixo do melhor baseline (não inferioridade não demonstrada).

## Regras
- A economia informada é contrafactual: é a comparação com o contexto completo, sem fazer a segunda chamada.
- Nunca troque o modelo padrão por conta própria. A troca é decisão do usuário.
- Tudo roda localmente. Nenhum dado sai da máquina.
