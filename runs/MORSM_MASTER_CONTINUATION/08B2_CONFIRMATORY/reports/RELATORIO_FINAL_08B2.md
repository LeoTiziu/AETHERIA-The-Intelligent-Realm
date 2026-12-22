# Relatório final — Passo 08B.2 CONF (confirmatório da política P11)

Data (UTC): 2026-12-21. Autorização: `decisions/MORSM_MASTER_CONTINUATION.md` (bloco literal "execute esse projeto").
Estado: **08B2_CONF_PASS** (IUT C1 ∧ C2 ∧ C3 rejeitam H0) — com condicionantes por arquétipo (ver §5).

## 1. O que foi testado

- Política congelada **P11** (Extra Trees condicionado à ação + OOD Mahalanobis Ledoit-Wolf, q* 0,99 → M1), objeto `models/P11_FROZEN.joblib`, SHA bc1f097c…; nada foi reajustado no CONF.
- Comparador: M0 (contexto completo). Modelo de inferência: qwen2.5-coder:7b local (Ollama), saída ≤128, num_ctx 24576.
- Corpus CONF novo (semente 20280301, famílias `BK*`), gerado e verificado antes de qualquer chamada: 256 famílias (32 por arquétipo × 8) × 6 casos = 1 536 casos; zero sobreposição com corpora anteriores (incluindo o 08B.2 cancelado); Jaccard máximo 0,115.
- SAP pré-registrado: `planning/08B2M_CONF/docs/SAP_08B2.md`; freeze 6d2ab9b8… (o freeze anterior 122b6968… foi invalidado por bug de caminho antes de qualquer chamada e mantido como `*_INVALIDATED_LOC_BUG.json`).
- Unidade de análise: família. Margens: Q_MIN 0,65, δ 0,05, E_MIN 0,20, α 0,05 (unilateral por componente; IUT dispensa correção).

## 2. Execução e integridade

| Item | Valor |
|---|---|
| Chamadas (plano/realizadas) | 3 072 / 3 072 |
| Tokens totais | 17 996 248 (teto do passo 30 M) |
| Tempo de parede | 2,04 h (teto 8 h; previsão pessimista 7,12 h) |
| Gate técnico | PASS — 11/11 verificações (`audit/CONF_08B2_GATE.json`) |
| raw SHA-256 | 568a198c8a7d5445c7ec475e8a098974176d3c57e1e6ba578fcc2c2f01aa498c |
| ledger SHA-256 | 54a1b98142aa59f2a5d68129ad8f5c60e0078c708126827657eae2c4e449da8f |
| STOP events | nenhum |

## 3. Testes primários (SAP)

| Componente | H1 | Estatística observada | t | crítico (simulado) | Decisão |
|---|---|---|---|---|---|
| C1 qualidade absoluta | p̄₁ ≥ 0,65 | p̄₁ = 0,792 | 6,81 | 1,689 | rejeita H0 |
| C2 não inferioridade | d̄ ≥ −0,05 | d̄ = −0,0247 (EP 0,0069) | 3,69 | 1,923 | rejeita H0 |
| C3 economia | s̄ ≥ 0,20 | s̄ = 0,528 | 17,08 | 1,698 | rejeita H0 |

Secundárias (bootstrap por família, B = 10 000): LCB95 de p̄₁ 0,757; de d̄ −0,036; de s̄ 0,496. Economia como razão de somas 0,525 (LCB95 0,492): 5,80 M contra 12,20 M tokens de entrada+saída. p̄₀ (M0) = 0,817.

Analisador obrigatório (`analise_estatistica.py grupos`, pareado por família):
- qualidade: SEM PROBLEMAS DETECTADOS, código 0; Wilcoxon pareado p < 0,001, δ de Cliff 0,05 (M0 > P11);
- tokens: COM RESSALVAS (1 aviso: Levene, variâncias diferentes), código 0; Wilcoxon p < 0,001, δ de Cliff 0,75. O aviso não afeta o C3, que é um t sobre a economia relativa por família com valor crítico calibrado por simulação.

## 4. Leitura correta do PASS

- **Não inferioridade não é equivalência.** A P11 é *estatisticamente pior* que M0 (Wilcoxon p < 0,001): perda média de 2,5 pp, LCB95 −3,6 pp. O PASS afirma apenas que a perda é menor que δ = 5 pp.
- A distribuição de d é concentrada em zero: 201 famílias com d = 0, 39 com d < 0, 16 com d > 0; nos casos, 60 perdas e 22 ganhos.
- Economia de tokens ≈ 52 % e robusta (LCB95 ≈ 0,49–0,50).
- A política escolheu M0 em 20,6 % dos casos; OOD em 1,1 %. Ações: P01 662, P02 394, M0 317, M1 102, demais 61.

## 5. Heterogeneidade (secundária, não confirmatória)

| Arquétipo | q P11 | q M0 | Δ | economia | ARCHETYPE_HARM |
|---|---|---|---|---|---|
| code | 0,969 | 1,000 | −0,031 | 0,629 | não |
| conversation | 1,000 | 0,990 | +0,010 | 0,807 | não |
| documentation | 0,932 | 0,906 | +0,026 | 0,506 | não |
| git_diff | 0,667 | 0,792 | **−0,125** | 0,543 | **sim** |
| json_tool | 0,453 | 0,432 | +0,021 | 0,278 | não |
| logs | 0,443 | 0,443 | 0,000 | 0,260 | não |
| mixed | 0,875 | 0,979 | **−0,104** | 0,648 | **sim** |
| test_output | 1,000 | 0,995 | +0,005 | 0,553 | não |

Por tamanho: SMALL Δ −0,051 (no limite da margem), MEDIUM −0,012, LARGE −0,012.
Calibração: bom ajuste até 0,95; no bin (0,95; 1,0] a previsão média 0,994 contra 0,955 observado (superconfiança onde a política mais comprime).
Em json_tool e logs a qualidade absoluta (≈0,44) já é baixa com M0: o limite é a tarefa/modelo, não a compressão.

## 6. Decisão

- Estado de máquina: `08B2_CONF_PASS` → próximo passo 09-MIX (pelo protocolo mestre).
- **Promoção a produção: não** (`AUTO_PRODUCTION_PROMOTION = FALSE`). A P11 fica como **campeã confirmada no escopo**, com exclusões recomendadas: git_diff e mixed devem cair para M0 (ou M1) até nova evidência; a regra só pode ser adotada como política nova e testada de novo, não como reanálise deste CONF.
- Escopo: famílias novas dos 8 arquétipos sintéticos do gerador do projeto; um único LLM (qwen2.5-coder:7b); CONF-OOD não executado (sem gerador independente de arquétipos novos).

## 7. Arquivos

`analysis/` (CONF_RESULT_08B2.json, CONF_CASE_LEVEL, CONF_FAMILY_LEVEL, CONF_BY_ARCHETYPE, CONF_BY_SIZE, CONF_P11_CALIBRATION, STATS_INPUT_D, STATS_GRUPOS_Q/T), `audit/`, `raw/`, `ledger/`; relatórios do analisador em `analise_estatistica/CONF_08B2_*.md`; revisões em `reports/`.

## 8. Errata e achados da revisão adversarial (adicionados após a revisão; a análise não foi alterada)

- **E1 (documental, MENOR).** O SAP declara S = 20.000. Esse valor vale para C1 e C2. O C3 foi calibrado com S = 5 000 (`c3_sap_calibrate.py`, linha 60), e o JSON congelado registra isso. A decisão não muda: t = 17,08 contra o crítico 1,698.
- **E2 (CRÍTICO para promoção, não para o PASS).**
  - No 08B.1-R, "sem ARCHETYPE_HARM" era critério de elegibilidade (c5). O SAP do 08B.2 rebaixou esse critério a descritivo.
  - Com o critério anterior, a P11 seria inelegível no CONF: git_diff −12,5 pp (IC95 [−19,8; −5,7]) e mixed −10,4 pp (IC95 [−14,6; −6,8]).
  - O dano se concentra em P01/P02. Em git_diff, a ação P02 tem Δ −46 pp em 26 casos.
  - A P11 previu Δ ≈ 0 nesses arquétipos e o guarda OOD não disparou (OOD = 0).
  - **Promoção: NOT_AUTHORIZED.**
- **E3 (MAIOR).** O CONF usa o mesmo gerador sintético do DEV. Ele confirma em instâncias novas, não em uma distribuição nova. O DEV deu Δ +0,5 pp e o CONF −2,5 pp, o que é coerente com encolhimento do campeão selecionado (winner's curse).
- **E4 (pós-hoc, não confirmatório).**
  - Sem git_diff, Δ = −1,0 pp. Sem git_diff e mixed, Δ = +0,5 pp.
  - "M0 forçado em git_diff e mixed" é hipótese a confirmar em corpus novo. Não se retuna a P11 com dados do CONF.
- Formulação admitida: **"PASS agregado de não inferioridade com dano localizado"**. Não usar "equivalente", "sem perda" nem "preserva a qualidade".
- Revisão completa em `reports/ADVERSARIAL_REVIEW_08B2.md`, com veredito CONFIRMED_WITH_CAVEAT.
