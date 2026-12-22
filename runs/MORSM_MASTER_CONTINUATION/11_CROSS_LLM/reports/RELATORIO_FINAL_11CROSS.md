# MORSM-AI — Passo 11-CROSS-LLM: relatório final

- Data (UTC): 2026-12-21.
- Freeze: `51b01bfee00def2c121e09fd42c87caa0e000193219b3aa8d076e3ea1d30dc26` (41 arquivos).
- Protocolo: `planning/11CROSS/docs/PROTOCOL_11CROSS.md`, mais a Emenda 1.
- **Estado: `11CROSSLLM_PASS` pela regra**, com ressalvas (revisão adversarial CONFIRMED_WITH_CAVEAT).

## 1. Objetivo

Testar se os controles do MORSM-AI mantêm não inferioridade e economia num segundo modelo local:
- llama3.1:8b Q4_K_M, digest 46e0c10c…;
- mesmos 120 casos limpos (Z0, 40 famílias) do 10-ROBUST DEV;
- prompts idênticos ao qwen, conferidos por SHA.

## 2. Emenda 1 (antes de qualquer dado do llama)

- A sonda de VRAM (2 chamadas smoke de 1 token) mostrou que o llama não cabe integralmente nos 8 GB: fração 0,735 com 24 576 e 0,838 com 16 384.
- O STOP do §3 foi trocado por um perfil misto fixo: num_ctx 16 384, residência ≥ 0,80 e size igual ao da sonda ± 2 %.
- A residência foi conferida a cada 25 chamadas, sempre com fração 0,838.
- Critérios, margens e α não mudaram.

## 3. Execução

| Planejado | Concluído | Interrompido | Tokens lógicos | Horas | Gate |
|---|---|---|---|---|---|
| 600 | 600 | 0 | 2 835 620 | 0,39 | PASS 12/12 |

- O gate inclui ausência de truncamento da entrada no runtime do llama: T_in_runtime ≤ num_ctx − 136.
- raw sha `60f91dd3…`, ledger sha `ba3b8e55…`.

## 4. Resultados (40 famílias, Z0)

| Braço | q llama | Δ llama (LCB99) | econ. física llama (LCB99) | q qwen | Δ qwen (LCB99) | econ. qwen (LCB99) | Classe |
|---|---|---|---|---|---|---|---|
| M0 | 0,800 | — | — | 0,867 | — | — | — |
| M1 | 0,825 | +0,025 (−0,017) | 0,078 (0,041) | 0,833 | −0,033 (−0,083) | 0,069 (0,036) | FAILS_BOTH |
| **P11** | 0,800 | 0,000 (**−0,042**) | 0,547 (0,430) | 0,867 | 0,000 (−0,025) | 0,540 (0,424) | **UNIVERSAL** |
| **P11G** | 0,808 | +0,008 (−0,025) | 0,394 (0,260) | 0,875 | +0,008 (0,000) | 0,388 (0,256) | **UNIVERSAL** |
| MX_b20_AX_N | 0,800 | 0,000 (−0,075) | 0,787 (0,765) | 0,817 | −0,050 (−0,133) | 0,783 (0,760) | UNRESOLVED* |
| MX_b40_E_RN | 0,825 | +0,025 (−0,042) | 0,639 (0,581) | 0,850 | −0,017 (−0,075) | 0,631 (0,572) | MODEL_SPECIFIC* |

- Economia lógica do llama contra a física: diferença de no máximo 0,008. Não há TOKENIZER_SPECIFIC.
- **Interação modelo × controle** (Δ_llama − Δ_qwen, IC95):

| Braço | Interação | IC95 |
|---|---|---|
| P11 | 0,000 | [−0,033; 0,033] |
| MX_b40 | 0,042 | [−0,017; 0,10] |
| MX_b20 | 0,050 | [−0,008; 0,117] |
| M1 | 0,058 | [0,000; 0,133] |

- \* **Ressalva da revisão.**
  - MODEL_SPECIFIC no MX_b40_E_RN: "passa num e falha noutro" não é diferença demonstrada entre modelos (o IC da interação inclui 0).
  - UNRESOLVED no MX_b20_AX_N: as duas LCB99 de Δ falham. O rótulo vem da regra por estimativa pontual, com Δ_qwen = −0,050 exatamente no limite e `≥` com tolerância de ponto flutuante.

**analise_estatistica** (q do llama por braço, blocos de família):
- SEM PROBLEMAS DETECTADOS, 0 ERRO, 0 AVISO, exit 0.
- Friedman = 1,954, p = 0,855.

## 5. Interpretação (revisão adversarial: CONFIRMED_WITH_CAVEAT)

**O que o PASS demonstra.** A mesma decisão fixa da P11, calculada com o tokenizador do qwen, não degrada o llama frente ao M0 do próprio llama.
- A economia é igual nos dois modelos por construção.
- O LCB99 de Δ no llama (−0,042) fica a ~1 caso de 120 do limite.

**O que não demonstra:**
- transferência de política *aprendida* (a decisão não depende do modelo);
- vantagem sobre um corte ingênuo de mesma economia (não testado);
- generalização entre dados (os casos são os mesmos do 10-ROBUST, onde os braços foram escolhidos).

Os dois modelos têm 7–8B e a mesma quantização. "UNIVERSAL" quer dizer "nos dois modelos testados".

## 6. Recomendação

**PASS COM RESSALVAS.** Pendências:
- baseline ingênuo de mesma economia no llama;
- casos novos;
- orçamento nos tokens do próprio llama.
