<p align="center"><img src="assets/screens/hero.png" alt="Aetheria Realm — painel em pixel art" width="860"></p>

<h1 align="center">✨ AETHERIA — The Intelligent Realm</h1>

<p align="center"><b>Metade dos tokens. A mesma resposta.</b><br><i>Where every token has a purpose.</i></p>

<p align="center">
  <img alt="economia" src="https://img.shields.io/badge/economia_de_tokens-52%25-3fbf86?style=for-the-badge">
  <img alt="qualidade" src="https://img.shields.io/badge/qualidade_mantida-98%25-a46be0?style=for-the-badge">
  <img alt="confirmatório" src="https://img.shields.io/badge/teste_confirmat%C3%B3rio-PASS-c9a227?style=for-the-badge">
  <img alt="custo" src="https://img.shields.io/badge/custo_dos_experimentos-R%24_0-6ea2ff?style=for-the-badge">
</p>
<p align="center">
  <img alt="local" src="https://img.shields.io/badge/100%25-local-1b1340">
  <img alt="LLMs" src="https://img.shields.io/badge/testado_em-qwen2.5--coder%3A7b_%C2%B7_llama3.1%3A8b-1b1340">
  <img alt="agentes" src="https://img.shields.io/badge/funciona_em-Claude_Code_%C2%B7_Codex_%C2%B7_Antigravity-1b1340">
  <img alt="evals" src="https://img.shields.io/badge/evals-131%2F131-3fbf86">
</p>

---

O AETHERIA decide, **mensagem a mensagem**, quanto de um contexto longo (logs, código, JSON, diffs, documentos) precisa chegar ao LLM. Ele comprime o resto e recupera os trechos que a pergunta pede. Só comprime quando o preditor de qualidade diz que é seguro; quando não reconhece o contexto, envia tudo sem perder nada.

```mermaid
flowchart LR
    A["📜 contexto longo<br/>+ pergunta"] --> M{"🧙 MERLYN<br/>prevê a qualidade<br/>de 11 ações"}
    M -- "reconhece e é seguro" --> F["⚙️ FORGE<br/>comprime + recupera<br/>os trechos certos"]
    M -- "contexto desconhecido" --> G["🛡️ AELYN<br/>sem perda de informação"]
    F --> L["🤖 LLM<br/>~metade dos tokens"]
    G --> L
    L --> R["✅ mesma resposta"]
    style M fill:#2a1a4a,stroke:#a46be0,color:#fff
    style F fill:#3a2010,stroke:#e86a22,color:#fff
    style G fill:#0f3326,stroke:#3fbf86,color:#fff
    style R fill:#1b1340,stroke:#c9a227,color:#fff
```

## 🏆 Resultados

<table>
<tr>
<td align="center" width="25%"><h2>52 %</h2>menos tokens<br><sub>merlyn-1 · 128 famílias novas</sub></td>
<td align="center" width="25%"><h2>98 %</h2>da qualidade do contexto completo<br><sub>dentro da margem de não inferioridade</sub></td>
<td align="center" width="25%"><h2>2 LLMs</h2>mesma economia em outro modelo<br><sub>llama3.1:8b: 55 %, qualidade igual</sub></td>
<td align="center" width="25%"><h2>−80 %</h2>numa mensagem real<br><sub>log de 8 330 → 1 669 tokens, resposta correta</sub></td>
</tr>
</table>

| Modelo | O que faz | Economia | Qualidade mantida | Veredito |
|---|---|:---:|:---:|:---:|
| 🧙 **`merlyn-1`** (padrão) | escolhe a compressão mais barata que o preditor considera segura | **52 %** | **98 %** | ✅ aprovado (08B.2 e 14-CONF) |
| 🛡️ **`aelyn-1`** | `merlyn-1` + proteção extra em diffs e contextos mistos | **37 %** | **100 %** | ✅ aprovado (14-CONF) |
| ⚙️ **`forge-1`** | só compressão sem perdas, determinística | **8 %** | **100 %** | ✅ sem perda de informação |
| 📚 `passthrough` | contexto completo | — | referência | base de comparação |

<details>
<summary><b>🔬 Robustez: os mesmos ganhos em todos os estudos</b></summary>

| Estudo | O que testou | `merlyn-1` economia | Qualidade mantida |
|---|---|:---:|:---:|
| 08B.2 | confirmatório, 256 famílias | 53 % | 97 % |
| 10-ROBUST | estresse (R1–R4) | 53 % | 100 % |
| 11-CROSS | outro LLM (llama3.1:8b) | 55 % | 100 % |
| 14-CONF | confirmatório, 128 famílias novas | 52 % | 98 % |

</details>

<details>
<summary><b>📐 Números completos (Δ, limites e escopo)</b></summary>

- Qualidade = taxa de acerto da resposta em uma linha; Δ = diferença para o contexto completo, com bootstrap por família e margem de não inferioridade δ = 0,05.
- `merlyn-1`: Δ −0,025 (08B.2) e −0,013 (14-CONF); economia 0,528 (LCB 0,496) e 0,521.
- `aelyn-1`: Δ +0,001 (LCB −0,008), economia 0,373 (LCB 0,320) no 14-CONF.
- `forge-1`: não passa no critério de economia mínima de 20 % (por desenho: é sem perdas).
- A economia é **contrafactual**: compara com o contexto completo sem fazer a segunda chamada.
- Escopo: famílias sintéticas de 8 arquétipos, LLMs locais, resposta curta. O uso em tráfego real está começando a ser medido pelo próprio painel.
- Ao todo: 8 626 chamadas e 41,47 M tokens na sequência mestra, mais 1 536 chamadas no 14-CONF, custo zero (tudo local).

Relatórios: [docs/RESULTS_ANALYSIS.md](docs/RESULTS_ANALYSIS.md) · [relatório completo](docs/relatorio_completo/).

</details>

## 🏰 O painel: Aetheria Realm

`aeth realm` abre o reino em `http://127.0.0.1:8520`: pixel art animada, guardiões clicáveis, grimórios com gráficos e o **recibo de cada mensagem**, ao vivo.

<p align="center"><img src="assets/screens/guardians.png" alt="Os três guardiões" width="820"></p>

<details open>
<summary><b>🔴 Ao vivo: o que cada mensagem economizou</b></summary>
<br>
<p align="center"><img src="assets/screens/live.png" alt="Recibos por mensagem" width="820"></p>

Cada mensagem ganha um recibo: tokens poupados, % de contexto a menos e o selo de qualidade (prevista pelo MERLYN ou "🛡️ sem perda" quando a AELYN protege). O painel também conta o consumo do Claude Code, do Codex e do Ollama (local e `:cloud`).
</details>

<details>
<summary><b>📜 Os modelos, com evidência</b></summary>
<br>
<p align="center"><img src="assets/screens/models.png" alt="Cartões dos modelos" width="820"></p>
</details>

## ⚡ Comece em 1 minuto (Windows)

```bat
aeth setup                                       :: confere motor, tokenizador e Ollama
aeth optimize --json examples\large_request.json :: 7 035 → 1 694 tokens (−75,9 %)
aeth chat --json examples\request.json           :: otimiza e responde com o LLM local
aeth install all                                 :: skill + MCP no Claude Code, Codex e Antigravity
aeth realm                                       :: o painel do reino
```

<details>
<summary><b>🧰 Todos os produtos do reino</b></summary>

| Produto | O que é | Como entrar |
|---|---|---|
| **Aetheria Console** | CLI `aeth` e API local `127.0.0.1:8799` | [CLI](docs/CLI.md) · [API](docs/API.md) · [openapi.json](openapi.json) |
| **Aetheria Realm** | painel interativo, recibos ao vivo | `aeth realm` · [REALM_PANEL](docs/REALM_PANEL.md) |
| **Aetheria Observatory** | BI com gráficos e evolução dos modelos | `aeth bi` · [BI](docs/BI.md) |
| **Aetheria Guild** | skill e servidor MCP nos agentes | `aeth install all` · [INSTALL](docs/INSTALL.md) |
| **Consumo por agente** | Claude Code, Codex, Ollama local e `:cloud` | `aeth agents report` · [USAGE](docs/USAGE.md) |
| **Aetheria Labs** | experimentos e regressão | `aeth evals ci` · [RESULTS_ANALYSIS](docs/RESULTS_ANALYSIS.md) |

Pilares: **CLI** · **PROMPT** ([docs/PROMPT.md](docs/PROMPT.md)) · **API** · **MODEL** ([docs/MODEL.md](docs/MODEL.md), [models/](models/)).
</details>

## 🛡️ Garantias do reino

| | |
|---|---|
| 🏠 **Local** | API e painéis só em 127.0.0.1; LLM via Ollama em loopback |
| 🔒 **Privado** | a telemetria guarda contagens e decisões, nunca o texto; segredos são redigidos |
| 🧊 **Congelado** | o motor tem os hashes conferidos a cada inicialização; a versão estática reproduziu 480/480 decisões do motor de pesquisa (12-STATIC) |
| ↩️ **Reversível** | o Adaptive só aprende em SHADOW; trocar o modelo padrão exige decisão humana; há rollback |

<details>
<summary><b>🗺️ O universo</b></summary>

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
```

Regiões, ecossistema e paleta: [docs/REALM.md](docs/REALM.md). O motor de pesquisa por trás é o **MORSM-AI** (Aetheria Labs).
</details>

<p align="center"><img src="realm/brand/banner.png" alt="AETHERIA — The Intelligent Realm — Where every token has a purpose." width="720"><br><sub>Aetheria · The Intelligent Realm · powered by MORSM-AI</sub></p>
