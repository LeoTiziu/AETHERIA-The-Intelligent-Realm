---
name: aetheria
description: Reduz os tokens de contexto antes de perguntar algo a um LLM local sobre um contexto longo (logs, código, JSON, diffs, documentos). Use quando houver um contexto grande e uma pergunta objetiva sobre ele, e o usuário quiser economizar tokens com o motor AETHERIA local.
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

## Regras
- A economia informada é contrafactual: é a comparação com o contexto completo, sem fazer a segunda chamada.
- Nunca troque o modelo padrão por conta própria. A troca é decisão do usuário.
- Tudo roda localmente. Nenhum dado sai da máquina.
