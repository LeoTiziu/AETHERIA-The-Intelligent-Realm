# MODEL

Cada modelo do AETHERIA é uma **política congelada** do motor MORSM-AI. Não é um LLM: decide o que o LLM vai receber.

| ID | Política | Status | Como decide |
|---|---|---|---|
| `aetheria-trim-1` | P11 | **champion** (padrão) | Para cada uma das 11 ações (contexto completo, sem perdas e 9 níveis de retenção × orçamento de recuperação), um Extra Trees condicionado à ação prevê a chance de acerto e a diferença em relação ao contexto completo. Escolhe a ação de menor custo com p ≥ 0,65 e Δ ≥ −0,05. Se a distância de Mahalanobis (Ledoit–Wolf) passar de 4,6715, usa compressão sem perdas |
| `aetheria-guard-1` | P11G | robust challenger (confirmado no 14-CONF, com ressalvas) | trim-1, com contexto completo para diffs e contextos mistos |
| `aetheria-lossless-0` | M1 | baseline | só compressão sem perdas |
| `aetheria-passthrough` | M0 | baseline | contexto completo |

## Cards

- [../models/aetheria-trim-1.md](../models/aetheria-trim-1.md)
- [../models/aetheria-guard-1.md](../models/aetheria-guard-1.md)
- [../models/aetheria-lossless-0.md](../models/aetheria-lossless-0.md)
- [../models/aetheria-passthrough.md](../models/aetheria-passthrough.md)
- Versão em máquina: [../models/catalog.json](../models/catalog.json)

Os cards são gerados por `scripts/build_model_cards.py` a partir dos relatórios.

## Qual escolher

| Prioridade | Modelo | Contrapartida |
|---|---|---|
| Custo | `trim-1` | ~52 % de economia; pior arquétipo −0,06 |
| Segurança por tipo de contexto | `guard-1` | ~37 % de economia; pior arquétipo −0,05; +1,4 pp de qualidade |

A diferença entre os dois vem de git_diff e mixed. **Mudar o padrão** do produto exige uma decisão registrada e um Static 1.2.0 (`aeth rollback` volta atrás).

## Modelos de LLM de destino

| Modelo | Situação |
|---|---|
| qwen2.5-coder:7b | validado (confirmatório) |
| llama3.1:8b | DEV, não inferior com decisão fixa |
| Outros modelos locais do Ollama | funcionam via `aeth chat --llm-model`, mas sem evidência |
