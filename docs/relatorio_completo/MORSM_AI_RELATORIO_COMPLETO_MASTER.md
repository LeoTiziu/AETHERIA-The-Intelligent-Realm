<p align="center">**MORSM-AI**</p>

<p align="center">**Relatório técnico completo do protocolo mestre de execução**</p>

<p align="center">Etapas 08B.1-S, 08B.2, 09-MIX, 10-ROBUST, 11-CROSS-LLM, 12-STATIC e 13-ADAPTIVE</p>

<p align="center">Data de referência (UTC): 2026-12-21</p>

<p align="center">*Inferência exclusivamente local (Ollama), sem API paga. Documento gerado de forma determinística a partir dos arquivos de análise; nenhum número foi digitado manualmente.*</p>

## 1 Resumo

Este relatório consolida a execução do protocolo mestre do MORSM-AI (Multi-Objective Robust Surface Methodology for AI Agents), cujo objetivo é reduzir os tokens de entrada enviados a um large language model (LLM) local sem perda de qualidade funcional. Foram executadas 8 626 chamadas ao LLM, com 41,47 milhões de tokens lógicos e custo financeiro nulo, abaixo dos tetos de 10 000 chamadas e 75 milhões de tokens.

O resultado confirmatório é o do 08B.2: em 256 famílias novas, a política P11 atingiu acerto médio de 0,792, diferença de −0,025 em relação ao baseline sem compressão (M0), dentro da margem de não inferioridade de −0,05, e economia média de tokens de 0,528. As etapas seguintes são de desenvolvimento (DEV): sob ruído de contexto (10-ROBUST), a P11 e a sua variante P11G passaram nos quatro critérios de robustez, enquanto as misturas do 09-MIX reprovaram; no segundo modelo (llama3.1:8b, 11-CROSS-LLM) a mesma decisão fixa da P11 manteve a não inferioridade. O pacote estático congelado reproduziu exatamente as 480 decisões validadas, e o ciclo adaptativo rejeitou um challenger que falhou no critério de calibração.

As revisões adversariais independentes classificaram as conclusões de 08B.2, 09-MIX, 10-ROBUST e 11-CROSS-LLM como confirmadas com ressalva. Nenhum componente foi promovido a produção.

## 2 Objetivo, escopo e hipóteses

A pergunta do protocolo é se uma política de compressão de contexto, escolhida caso a caso por um modelo de qualidade, consegue economizar tokens mantendo a qualidade do M0 sob três exigências crescentes: confirmação em famílias novas, robustez a ruído de contexto e transferência para outro LLM. A unidade experimental é a família de tarefas: cada família reúne casos derivados do mesmo contexto-base, e toda inferência é feita por família, nunca por caso, para não tratar casos correlacionados como independentes.

- Modelo principal: qwen2.5-coder:7b, quantização Q4_K_M, digest dae161e2…, num_ctx 24 576, saída máxima de 128 tokens, integralmente na GPU (RTX 5070 Laptop, 8 GB).
- Segundo modelo (11-CROSS-LLM): llama3.1:8b, Q4_K_M, digest 46e0c10c…, num_ctx 16 384, perfil misto GPU/CPU declarado na Emenda 1.
- Corpus: famílias sintéticas de 8 arquétipos (code, conversation, documentation, git_diff, json_tool, logs, mixed, test_output), com resposta oculta verificada por comparação exata da linha ANSWER:.
- Restrições do protocolo: sem API paga, sem modelos remotos, sem mudança silenciosa de critério, sem seleção por oráculo, sem ajuste no conjunto confirmatório e sem promoção automática a produção.

## 3 Arquitetura do sistema

A Figura 1 apresenta o fluxo de decisão. A tarefa, formada pelo contexto e pela pergunta, passa pela extração de features e pelo roteador, que identifica o tipo de contexto. A camada de especialistas foi avaliada no 08B.1-S e não substituiu a política global, por isso aparece em cinza. O detector out-of-distribution (OOD) usa a distância de Mahalanobis com covariância de Ledoit–Wolf e desvia para a ação M1 (compressão sem perdas) quando o caso está fora do domínio de treino (losango). Para os demais casos, o preditor estima a qualidade de cada ação candidata, a contagem exata de tokens é feita com o template de chat do tokenizador, e a política robusta (em rosa) escolhe a ação mais barata que satisfaz as restrições de qualidade. Se nenhuma ação é viável, ou se o tipo é git_diff ou mixed na variante P11G, a decisão recua ao M0. O prompt resultante vai ao LLM local, a telemetria é registrada e alimenta o ciclo adaptativo champion–challenger (em rosa), que nunca altera o pacote estático.

<p align="center">Figura 1 - Fluxo de decisão do MORSM-AI Static e Adaptive</p>

<p align="center"><img src="figuras/fig01_fluxograma.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir de morsm_ai/static e morsm_ai/adaptive.</p>

<p align="center">Quadro 1 - Componentes do pacote estático</p>

| Componente | Função | Origem |
|---|---|---|
| TokenAccountingEngine | Contagem exata de tokens pelo template de chat (Qwen2.5-Coder, revisão 2e1fd397) | 08A |
| ContextFeatureExtractor | Features F1 do contexto e da pergunta | 08B.1 |
| ContextRouter | Tipo de contexto | 08A |
| QualityPredictor | Extra Trees condicionado à ação: p e U por ação | 08B.1-R |
| OODDetector | Mahalanobis Ledoit–Wolf, limiar 4,6715 | 08B.1-R |
| CompressionEngine | L0 sem perdas, L1 estrutural e recovery (ações P01–P09) | 08A, 08A-2 |
| MixtureComposer | Componentes A, R e N com orçamento β | 09-MIX |
| FallbackController | P11G: git_diff e mixed → M0 | 10-ROBUST |
| VersionRegistry | SHA256 de 10 arquivos conferidos na inicialização | 12-STATIC |

<p align="center">Fonte: morsm_ai/static/engine.py e STATIC_CONFIG.json.</p>

## 4 Métodos

### 4.1 Respostas e estimandos

A qualidade de uma família f é a fração de casos com resposta exata, em que Y vale 1 quando a linha ANSWER: coincide com a resposta oculta:

$$
q_f=\frac{1}{n_f}\sum_{i=1}^{n_f}Y_{f,i},\quad Y_{f,i}\in\{0,1\}.
\tag{1}
$$

A diferença de qualidade de um braço (1) em relação ao M0 (0), média sobre as G famílias, é o estimando de não inferioridade, com margem δ = 0,05:

$$
\Delta=\frac{1}{G}\sum_{f=1}^{G}\left(q_f^{(1)}-q_f^{(0)}\right),\quad H_0:\Delta\le-\delta.
\tag{2}
$$

O custo de uma chamada é a soma dos tokens de entrada (incluído o trecho de recovery) e de saída. A economia é calculada dentro de cada família e depois promediada; no 08B.2 também se reporta a razão das somas globais:

$$
s_f=1-\frac{\sum_{i}T_{f,i}^{(1)}}{\sum_{i}T_{f,i}^{(0)}},\quad T=T_{\mathrm{in}}+T_{\mathrm{out}},\quad \bar{s}=\frac{1}{G}\sum_{f=1}^{G}s_f.
\tag{3}
$$

### 4.2 Inferência

No 08B.2, a decisão usa o teste de interseção–união (IUT) sobre três componentes: C1 (qualidade absoluta, θ₀ = 0,65), C2 (não inferioridade, θ₀ = −0,05) e C3 (economia, θ₀ = 0,20). A hipótese nula global é a união das nulas, e ela só é rejeitada se cada estatística superar o seu valor crítico cₖ pré-registrado no plano de análise:

$$
t_k=\frac{\bar{\theta}_k-\theta_{0,k}}{\hat{\sigma}_k/\sqrt{G}},\quad H_0=\bigcup_{k=1}^{3}H_{0,k},\quad \text{rejeitar se}\ t_k>c_k\ \forall k.
\tag{4}
$$

Nas etapas DEV (09-MIX a 13-ADAPTIVE), os limites inferiores de confiança (LCB) são obtidos por bootstrap de famílias: as famílias são reamostradas com reposição B = 10 000 vezes (5 000 no 13-ADAPTIVE) e o LCB é o quantil α da distribuição das médias reamostradas. No 10-ROBUST e no 11-CROSS-LLM, α = 0,01 (correção de Bonferroni sobre os candidatos):

$$
\mathrm{LCB}_{1-\alpha}=Q_{\alpha}\left(\left\{\bar{\theta}^{*}_{b}\right\}_{b=1}^{B}\right).
\tag{5}
$$

A cauda de perda do 10-ROBUST é medida pelo valor em risco condicional (CVaR) a 10 %, a média das 10 % piores perdas por célula família × ruído (C células):

$$
\mathrm{CVaR}_{0{,}10}=\frac{1}{k}\sum_{j=1}^{k}L_{(j)},\quad L_c=1-q_c,\quad k=\lceil 0{,}10\,C\rceil.
\tag{6}
$$

A desejabilidade combina qualidade e economia em [0, 1] e foi usada só como critério descritivo:

$$
D=\sqrt{d_Q\,d_s},\quad d_Q=\min\left(1,\max\left(0,\frac{E(Q)-Q_{\mathrm{min}}}{1-Q_{\mathrm{min}}}\right)\right),\quad d_s=\min\left(1,\max\left(0,\bar{s}\right)\right).
\tag{7}
$$

### 4.3 Política P11

Para cada ação candidata a do conjunto 𝒜 (M0, M1, P01–P09), o modelo Extra Trees condicionado à ação estima a probabilidade de acerto p̂ₐ, a sua incerteza Ûₐ e a diferença d̂ₐ em relação ao M0. A política escolhe a ação de menor custo previsto que respeita as duas restrições:

$$
a^{*}=\mathrm{arg\,min}_{a\in\mathcal{A}}\hat{T}_a\quad\text{sujeito a}\quad \hat{p}_a-\lambda\hat{U}_a\ge Q_{\mathrm{min}},\quad \hat{d}_a-\lambda\hat{U}^{d}_a\ge-\delta,
\tag{8}
$$

com λ = 0, Q<sub>min</sub> = 0,65 e δ = 0,05. Se nenhuma ação é viável, a decisão é o M0. Antes disso, o vetor de features x é comparado ao domínio de treino pela distância de Mahalanobis, com média μ̂ e covariância encolhida de Ledoit–Wolf (S é a covariância amostral, ρ a intensidade de encolhimento e ν a média dos autovalores de S):

$$
D^2(\mathbf{x})=(\mathbf{x}-\hat{\mathbf{\mu}})^{\mathrm{T}}\hat{\mathbf{\Sigma}}_{\mathrm{LW}}^{-1}(\mathbf{x}-\hat{\mathbf{\mu}}),\quad \hat{\mathbf{\Sigma}}_{\mathrm{LW}}=(1-\rho)\mathbf{S}+\rho\,\nu\,\mathbf{I}.
\tag{9}
$$

Quando D²(x) > τ = 4,6715 (quantil 0,99 do treino), o caso é marcado OOD e recebe a ação M1. A variante P11G acrescenta uma regra: para os tipos git_diff e mixed, a ação é sempre o M0.

### 4.4 Misturas

No 09-MIX, o orçamento B é uma fração β dos tokens do contexto original e é dividido entre três componentes: A (âncoras estruturais), R (linhas mais relevantes para a pergunta, por BM25 com bônus de identificador) e N (vizinhança das linhas de R, sem as próprias sementes). O orçamento não gasto não é redistribuído, e a composição realizada é registrada:

$$
x_A+x_R+x_N=1,\quad x_i\ge0,\quad B=\beta\,T_{\mathrm{orig}},\quad \beta\in\{0{,}20;\ 0{,}40\}.
\tag{10}
$$

A superfície de qualidade sobre o simplex foi comparada entre modelos lineares, quadráticos e de Scheffé, este último na forma:

$$
\eta(\mathbf{x})=\sum_{i}\gamma_i x_i+\sum_{i<j}\gamma_{ij}x_i x_j.
\tag{11}
$$

### 4.5 Monitoramento adaptativo

O drift de cada feature é medido pelo population stability index (PSI) entre a distribuição de referência r e a corrente c em K faixas, pelo teste de Kolmogorov–Smirnov e pela distância de energia. O critério de calibração do challenger é o erro médio absoluto entre acerto observado e probabilidade prevista:

$$
\mathrm{PSI}=\sum_{k=1}^{K}(c_k-r_k)\ln\frac{c_k}{r_k},\qquad e_{\mathrm{cal}}=\left|\frac{1}{n}\sum_{i=1}^{n}(Y_i-\hat{p}_i)\right|\le0{,}05.
\tag{12}
$$

### 4.6 Critérios de decisão

<p align="center">Quadro 2 - Critérios pré-registrados por etapa</p>

| Etapa | Critério | Estados possíveis |
|---|---|---|
| 08B.2 | IUT: C1 p̄ ≥ 0,65; C2 Δ ≥ −0,05; C3 s̄ ≥ 0,20 (equações 2–4) | PASS ou FAIL por componente |
| 09-MIX | Braço viável: LCB95 de q ≥ 0,65, Δ ≥ −0,05 e s ≥ 0,20; NI com Holm | região encontrada ou não |
| 10-ROBUST | R1 LCB99 E(Q) ≥ 0,65; R2 LCB99 Δ ≥ −0,05 em cada ruído; R3 LCB99 s ≥ 0,20; R4 nenhum arquétipo com Δ ≤ −0,10; campeão = menor CVaR | PASS ou FAIL_NO_ROBUST_CANDIDATE |
| 11-CROSS-LLM | Pass = LCB99 Δ ≥ −0,05 e LCB99 s físico ≥ 0,20, por modelo | UNIVERSAL, MODEL_SPECIFIC, TOKENIZER_SPECIFIC, UNRESOLVED, FAILS_BOTH |
| 13-ADAPTIVE | Gates §67: qualidade, NI vs M0 e vs champion, economia, calibração, OOD, pior arquétipo, cobertura ≥ 0,90 | PROMOTE ou REJECT |

<p align="center">Fonte: Protocolos pré-registrados em planning/*/docs.</p>

## 5 Resultados

### 5.1 08B.1-S: especialistas e mistura de especialistas

Foram avaliadas 5 arquiteturas com especialistas por arquétipo, hierárquicas e mixture of experts (MoE). Nenhuma atendeu simultaneamente aos quatro critérios de substituição da P11 (Tabela 1); a principal falha foi a qualidade em validação deixando um arquétipo de fora (LOAO). A P11 global foi mantida.

<p align="center">Tabela 1 - Critérios de substituição da P11 no 08B.1-S</p>

| Política | Elegível | Suporte amostral | Economia melhor que P11 | Qualidade não pior (0,02) | Substitui P11 | Lim. inf. IC95 Δq (CV) | Lim. inf. IC95 Δq (LOAO) |
|---|---|---|---|---|---|---|---|
| P14_SPECIALIST | não | não | sim | não | não | −0,031 | −0,161 |
| P15_HIERARCHICAL_SPECIALIST | não | sim | sim | não | não | −0,016 | −0,167 |
| P16_MOE | não | sim | sim | não | não | −0,031 | −0,146 |
| P17_MOE_OOD_M1 | sim | sim | não | não | não | −0,036 | 0,000 |
| P18_MOE_OOD_HIERARCHICAL | sim | sim | não | não | não | −0,031 | −0,021 |

<p align="center">Nota: Δq é a diferença de qualidade em relação à P11; LOAO = leave-one-archetype-out.</p>

<p align="center">Fonte: 08B1S_SPECIALISTS/tables/ARCHITECTURE_DECISION_08B1S.csv.</p>

### 5.2 08B.2: confirmação da P11

A coleta confirmatória teve 3 072 chamadas (256 famílias × 6 casos × 2 braços) e passou no gate técnico. Os três componentes do IUT rejeitaram as respectivas nulas (Tabela 2). O M0 acertou em média 0,817; a P11 escolheu o próprio M0 em 20,6 % dos casos e marcou 1,1 % como OOD. Em 201 das 256 famílias a diferença foi exatamente zero; no nível de caso houve 22 ganhos e 60 perdas.

<p align="center">Tabela 2 - Teste de interseção–união do 08B.2</p>

| Componente | Estimativa | θ₀ | t | Valor crítico | Rejeita H₀ | LCB95 bootstrap |
|---|---|---|---|---|---|---|
| C1 qualidade p̄ | 0,792 | 0,650 | 6,81 | 1,689 | sim | 0,757 |
| C2 diferença Δ | −0,025 | −0,050 | 3,69 | 1,923 | sim | −0,036 |
| C3 economia s̄ | 0,528 | 0,200 | 17,08 | 1,698 | sim | 0,496 |
| Economia (razão das somas) | 0,525 | — | — | — | — | 0,492 |

<p align="center">Nota: Equações 1–4; G = 256 famílias.</p>

<p align="center">Fonte: 08B2_CONFIRMATORY/analysis/CONF_RESULT_08B2.json.</p>

A Figura 2 detalha o resultado. No painel (a), cada ponto é a diferença média Δ por arquétipo (32 famílias cada), com intervalo de confiança de 95 % por bootstrap percentil de famílias (10 000 reamostras); a linha tracejada marca a margem de −0,05 e a pontilhada o limite de dano de −0,10. Os arquétipos git_diff (Δ = −0,125) e mixed (−0,104) ficaram abaixo da margem, o que gerou o sinal ARCHETYPE_HARM, tratado como descritivo pelo plano. No painel (b), a curva de confiabilidade compara a probabilidade prevista pela P11 com a frequência observada em cinco faixas; a diagonal tracejada é a calibração perfeita. A faixa superior (n = 849) é sobreconfiante: previsto 0,994, observado 0,955.

<p align="center">Figura 2 - Diferença de qualidade por arquétipo e calibração da P11 no 08B.2</p>

<p align="center"><img src="figuras/fig02_08b2.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

<p align="center">Tabela 3 - Resultados do 08B.2 por arquétipo</p>

| Arquétipo | q P11 | q M0 | Δ | IC95 Δ | Taxa OOD | Economia | Dano (Δ ≤ −0,10) |
|---|---|---|---|---|---|---|---|
| code | 0,969 | 1,000 | −0,031 | [−0,062; −0,005] | 0,052 | 0,629 | não |
| conversation | 1,000 | 0,990 | +0,010 | [0,000; +0,026] | 0,000 | 0,807 | não |
| documentation | 0,932 | 0,906 | +0,026 | [−0,005; +0,057] | 0,000 | 0,506 | não |
| git_diff | 0,667 | 0,792 | −0,125 | [−0,198; −0,057] | 0,000 | 0,543 | sim |
| json_tool | 0,453 | 0,432 | +0,021 | [+0,005; +0,042] | 0,000 | 0,278 | não |
| logs | 0,443 | 0,443 | 0,000 | [0,000; 0,000] | 0,016 | 0,260 | não |
| mixed | 0,875 | 0,979 | −0,104 | [−0,146; −0,062] | 0,021 | 0,648 | sim |
| test_output | 1,000 | 0,995 | +0,005 | [0,000; +0,016] | 0,000 | 0,553 | não |

<p align="center">Fonte: 08B2_CONFIRMATORY/analysis/CONF_BY_ARCHETYPE_08B2.csv e dados/derivados/F2_DELTA_ARQUETIPO_IC95_08B2.csv.</p>

Por tamanho de contexto, Δ foi −0,051 no SMALL, −0,012 no MEDIUM e −0,012 no LARGE, com economias de 0,554, 0,515 e 0,522, respectivamente.

### 5.3 09-MIX: composição do contexto

Foram avaliados 23 braços em 32 famílias DEV: o M0, o M1, a âncora R15B05 e 20 misturas (10 pontos do simplex × 2 orçamentos). A Figura 3 mostra cada ponto do desenho na posição das suas proporções nominais (vértices A, R e N): a cor indica a qualidade média nos painéis (a) e (b) e a economia nos painéis (c) e (d), para β = 0,20 (esquerda) e β = 0,40 (direita), na escala sequencial cividis. Os vértices puros de A e de N têm a pior qualidade; os pontos com R e N combinados ficam no topo da escala. A economia cai com β, como esperado.

<p align="center">Figura 3 - Qualidade e economia sobre o simplex de mistura no 09-MIX</p>

<p align="center"><img src="figuras/fig03_09mix_simplex.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

<p align="center">Tabela 4 - Braços viáveis e âncoras do 09-MIX</p>

| Braço | q | LCB95 q | Δ | LCB95 Δ | Economia | p NI (Holm) | Viável |
|---|---|---|---|---|---|---|---|
| M0 | 0,802 | 0,708 | 0,000 | 0,000 | 0,000 | — | não |
| M1 | 0,802 | 0,698 | 0,000 | −0,031 | 0,069 | — | não |
| R15B05 | 0,750 | 0,635 | −0,052 | −0,146 | 0,756 | — | não |
| MX_b20_AX_N | 0,823 | 0,719 | +0,021 | −0,031 | 0,782 | 0,392 | sim |
| MX_b40_AX_N | 0,802 | 0,698 | 0,000 | −0,042 | 0,615 | 0,535 | sim |
| MX_b40_AX_R | 0,812 | 0,719 | +0,010 | −0,031 | 0,629 | 0,384 | sim |
| MX_b40_E_RN | 0,823 | 0,729 | +0,021 | −0,031 | 0,629 | 0,392 | sim |

<p align="center">Nota: NI = não inferioridade com δ = 0,05, valor-p corrigido por Holm entre as misturas.</p>

<p align="center">Fonte: 09_MIXTURE/analysis/ARM_SUMMARY_09MIX.csv.</p>

Entre os modelos da superfície (Tabela 5), o Extra Trees teve o menor log-loss em validação cruzada por família; os modelos de mistura paramétricos (linear, quadrático e Scheffé) ficaram próximos entre si e piores que o Extra Trees. Por isso nenhum ótimo foi calculado sobre a superfície paramétrica.

<p align="center">Tabela 5 - Comparação dos modelos da superfície de mistura (validação cruzada por família)</p>

| Modelo | Log-loss | Brier | Diferença para o melhor | EP da diferença |
|---|---|---|---|---|
| LIN | 0,632 | 0,219 | 0,120 | 0,053 |
| QUAD | 0,625 | 0,215 | 0,113 | 0,050 |
| SC | 0,625 | 0,215 | 0,114 | 0,050 |
| QUAD_NOM | 0,611 | 0,208 | 0,099 | 0,046 |
| ET | 0,512 | 0,163 | 0,000 | 0,000 |

<p align="center">Fonte: 09_MIXTURE/analysis/MIXTURE_MODEL_CV_09MIX.csv.</p>

### 5.4 10-ROBUST: robustez a ruído de contexto

O DEV teve 2 400 chamadas em 40 famílias novas × 3 tamanhos × 4 condições de ruído: Z0 limpo; Z1 e Z2 com um bloco de log irrelevante de 25 % no início ou no fim; Z3 limpo com outra seed. O gate técnico passou nas 11 verificações. A Tabela 6 resume os critérios R1–R4.

<p align="center">Tabela 6 - Resultados do 10-ROBUST (40 famílias, α = 0,01)</p>

| Braço | E(Q) | LCB99 E(Q) | Δ | Pior LCB99 Δ por ruído | Economia | LCB99 economia | CVaR10 | Pior arquétipo Δ | R1–R4 |
|---|---|---|---|---|---|---|---|---|---|
| M0 | 0,852 | 0,738 | — | — | 0,000 | 0,000 | 0,854 | — | referência |
| M1 | 0,846 | 0,731 | −0,006 | −0,092 | 0,047 | 0,032 | 0,896 | −0,033 | falha |
| P11 | 0,854 | 0,740 | +0,002 | −0,025 | 0,534 | 0,422 | 0,896 | 0,000 | passa |
| P11G | 0,854 | 0,740 | +0,002 | −0,033 | 0,375 | 0,244 | 0,854 | 0,000 | passa |
| MX_b20_AX_N | 0,810 | 0,673 | −0,042 | −0,125 | 0,778 | 0,758 | 1,000 | −0,250 | falha |
| MX_b40_E_RN | 0,846 | 0,731 | −0,006 | −0,075 | 0,632 | 0,577 | 0,938 | −0,067 | falha |

<p align="center">Nota: Campeão pela regra (menor CVaR10): P11G. Equações 5–7.</p>

<p align="center">Fonte: 10_ROBUST/analysis/ROBUST_SUMMARY_10ROB.csv.</p>

Na Figura 4, o painel (a) mostra, para cada braço e condição de ruído (marcadores), a diferença média Δ<sub>Z</sub> em relação ao M0 na mesma condição (marcador) e o segmento até o LCB99; o critério R2 exige que todos os segmentos terminem acima da linha tracejada de −0,05. Só P11 e P11G cumprem isso nas quatro condições. O painel (b) cruza a qualidade esperada com a economia; a barra horizontal vai da estimativa ao LCB99 da economia, e as linhas marcam Q<sub>min</sub> = 0,65 e E<sub>min</sub> = 0,20. MX_b20_AX_N tem a maior economia (0,778) e a menor qualidade.

<p align="center">Figura 4 - Não inferioridade por condição de ruído e compromisso entre qualidade e economia no 10-ROBUST</p>

<p align="center"><img src="figuras/fig04_10rob.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

O efeito médio do ruído (Z − Z0) ficou entre −0,033 e +0,033 em todos os braços, com intervalos que incluem ou tocam o zero. Esse ruído não alterou o tipo de contexto detectado em nenhum caso, de modo que a robustez do roteamento não foi testada.

A Figura 5 mostra Δ por arquétipo (colunas) e braço (linhas) em escala divergente: azul para perda, cinza para zero e laranja para ganho, com o valor escrito em cada célula. P11 e P11G não têm perda em nenhum arquétipo; MX_b20_AX_N perde 0,25 em json_tool, o que viola R4.

<p align="center">Figura 5 - Diferença de qualidade por arquétipo e braço no 10-ROBUST</p>

<p align="center"><img src="figuras/fig05_10rob_arquetipos.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

Pela regra pré-registrada, o campeão é a P11G (CVaR10 de 0,854 contra 0,896 da P11). A revisão adversarial mostrou que essa diferença equivale a cerca de dois casos binários em 480 e que P11 e P11G diferem apenas em seis casos de git_diff, com saldo nulo. A P11 economiza mais (0,534 contra 0,375).

### 5.5 11-CROSS-LLM: segundo modelo

A sonda de memória mostrou que o llama3.1:8b não cabe integralmente nos 8 GB: com num_ctx 24 576 ficaram 0,735 do modelo na GPU e com 16 384, 0,838. A Emenda 1, registrada antes de qualquer dado do llama, fixou o perfil misto com num_ctx 16 384 e verificação de residência a cada 25 chamadas. Foram 600 chamadas, com gate técnico aprovado nas 12 verificações, inclusive a ausência de truncamento da entrada no runtime do llama.

<p align="center">Tabela 7 - Resultados do 11-CROSS-LLM nos dois modelos (40 famílias, Z0)</p>

| Braço | qwen q | qwen Δ | qwen LCB99 Δ | qwen LCB99 s | llama q | llama Δ | llama LCB99 Δ | llama s lógico | llama s físico | llama LCB99 s físico | Classe |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 0,867 | 0,000 | 0,000 | 0,000 | 0,800 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 | — |
| M1 | 0,833 | −0,033 | −0,083 | 0,036 | 0,825 | +0,025 | −0,017 | 0,069 | 0,078 | 0,041 | FAILS_BOTH |
| P11 | 0,867 | 0,000 | −0,025 | 0,424 | 0,800 | 0,000 | −0,042 | 0,540 | 0,547 | 0,430 | UNIVERSAL |
| P11G | 0,875 | +0,008 | 0,000 | 0,256 | 0,808 | +0,008 | −0,025 | 0,388 | 0,394 | 0,260 | UNIVERSAL |
| MX_b20_AX_N | 0,817 | −0,050 | −0,133 | 0,760 | 0,800 | 0,000 | −0,075 | 0,783 | 0,787 | 0,765 | UNRESOLVED |
| MX_b40_E_RN | 0,850 | −0,017 | −0,075 | 0,572 | 0,825 | +0,025 | −0,042 | 0,631 | 0,639 | 0,581 | MODEL_SPECIFIC |

<p align="center">Nota: s lógico usa o template do qwen; s físico usa prompt_eval_count + eval_count do llama.</p>

<p align="center">Fonte: 11_CROSS_LLM/analysis/CROSS_SUMMARY_11CROSS.csv e COMPONENT_CLASSIFICATION_11CROSS.csv.</p>

Na Figura 6, o painel (a) mostra Δ e o segmento até o LCB99 de cada braço nos dois modelos; P11 e P11G ficam acima da margem nos dois. O painel (b) mostra a interação modelo × controle, a diferença pareada por família Δ<sub>llama</sub> − Δ<sub>qwen</sub> com IC95: para a P11 ela é 0,000, e nenhum intervalo das misturas exclui o zero.

<p align="center">Figura 6 - Não inferioridade por modelo e interação modelo × controle no 11-CROSS-LLM</p>

<p align="center"><img src="figuras/fig06_11cross.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

$$
\Delta_{\mathrm{llama}}-\Delta_{\mathrm{qwen}}=\frac{1}{G}\sum_{f=1}^{G}\left(d_f^{\mathrm{llama}}-d_f^{\mathrm{qwen}}\right).
\tag{13}
$$

A equação (13) define a interação. Como a decisão da P11 é calculada com o tokenizador e as features do qwen e reaplicada ao llama, a economia lógica é idêntica nos dois modelos por construção; o teste mede se o llama tolera o mesmo corte, não se a política transfere aprendizado.

### 5.6 12-STATIC: congelamento e equivalência

<p align="center">Tabela 8 - Equivalência do pacote estático com o 10-ROBUST DEV</p>

| Verificação | Casos iguais | Total |
|---|---|---|
| Ação da P11 | 480 | 480 |
| Marcação OOD | 480 | 480 |
| Regra P11G | 480 | 480 |
| SHA do prompt e tokens de entrada de todos os braços | 480 | 480 |

<p align="center">Fonte: 12_STATIC/audit/EQUIVALENCE_STATIC.json.</p>

O pacote MORSM-AI-Static-1.0.0 congela a política padrão P11G, a P11 como alternativa declarada, o detector OOD, as misturas (só para pesquisa) e os hashes de 10 arquivos. A equivalência foi exata em todas as dimensões (Tabela 8). O pacote não chama nenhum LLM: devolve o prompt comprimido e a contabilidade de tokens.

### 5.7 13-ADAPTIVE: ciclo champion–challenger

Os logs do 10-ROBUST foram usados como produção simulada. O drift foi detectado nas condições com ruído (Z1 e Z2: 7 alertas de feature e sinal de calibração) e não no limpo. O challenger_v2 foi reajustado com 534 linhas rotuladas de 16 famílias (lote A) e validado por replay em 24 famílias disjuntas (lote B), com cobertura avaliável de 0,951.

<p align="center">Tabela 9 - Gates de promoção do challenger_v2 (lote B)</p>

| Gate | Valor | Limite | Resultado |
|---|---|---|---|
| Qualidade | 0,771 | ≥ 0,65 | PASS |
| Não inferioridade | −0,017 / 0,000 | ≥ −0,05 | PASS |
| Economia | 0,420 | ≥ 0,20 | PASS |
| Calibração | 0,064 | ≤ 0,05 | FAIL |
| OOD | — | q OOD ≥ q M0 − 0,05 | PASS |
| Pior arquétipo | code −0,056 | > −0,10 | PASS |
| Cobertura | 0,951 | ≥ 0,90 | PASS |

<p align="center">Nota: Qualidade, não inferioridade e economia são LCB95 por bootstrap de famílias (5 000 reamostras); a não inferioridade é contra o M0 e contra o champion.</p>

<p align="center">Fonte: 13_ADAPTIVE/analysis/ADAPTIVE_CYCLE_RESULT.json.</p>

Na Figura 7, o painel (a) compara a calibração do champion e do challenger no lote B, por faixa de probabilidade prevista; os dois são subconfiantes nas faixas baixas. O painel (b) mostra a folga de cada gate até o seu limite (valor positivo, em verde, passa; negativo, em laranja, falha): só a calibração falha (erro 0,064 > 0,05). Decisão: REJECT; o champion_v1 continua ativo e o teste de rollback passou.

<p align="center">Figura 7 - Calibração e gates do challenger no 13-ADAPTIVE</p>

<p align="center"><img src="figuras/fig07_13adaptive.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

### 5.8 Recursos

A Figura 8 mostra as chamadas (a) e os tokens lógicos (b) acumulados ao fim de cada etapa com coleta, com os tetos globais em tracejado. O uso final foi de 86,3 % do teto de chamadas e 55,3 % do teto de tokens.

<p align="center">Figura 8 - Chamadas e tokens acumulados por etapa</p>

<p align="center"><img src="figuras/fig08_recursos.png" width="90%"></p>

<p align="center">Fonte: Elaborado pelo autor a partir dos dados do projeto (scripts/figuras.py).</p>

<p align="center">Tabela 10 - Contabilidade de recursos</p>

| Etapa | Chamadas | Tokens lógicos | Chamadas acumuladas | Tokens acumulados | Custo financeiro |
|---|---|---|---|---|---|
| 08B1S | 0 | 0 | 0 | 0 | 0 |
| 08B2 CONF | 3 072 | 17 996 248 | 3 072 | 17 996 248 | 0 |
| 09MIX | 2 392 | 7 013 601 | 5 464 | 25 009 849 | 0 |
| 10ROBUST | 2 560 | 13 625 575 | 8 024 | 38 635 424 | 0 |
| 11CROSS sonda | 2 | 30 | 8 026 | 38 635 454 | 0 |
| 11CROSS | 600 | 2 835 620 | 8 626 | 41 471 074 | 0 |
| 12STATIC | 0 | 0 | 8 626 | 41 471 074 | 0 |
| 13ADAPTIVE | 0 | 0 | 8 626 | 41 471 074 | 0 |
| Total | 8 626 | 41 471 074 | — | — | 0 |

<p align="center">Fonte: MASTER/MORSM_AI_MASTER_RESOURCE_ACCOUNTING.csv.</p>

## 6 Diagnóstico estatístico

<p align="center">Tabela 11 - Vereditos do analisador estatístico</p>

| Etapa | Resposta | Modo | Uso declarado | Veredito | Erros | Avisos |
|---|---|---|---|---|---|---|
| 08B.2 | qualidade | grupos | explicacao | SEM PROBLEMAS DETECTADOS | 0 | 0 |
| 08B.2 | tokens | grupos | explicacao | COM RESSALVAS | 0 | 1 |
| 09-MIX | q (células) | regressao | triagem | APTO COM RESSALVAS para triagem | 0 | 3 |
| 09-MIX | log T (células) | regressao | triagem | APTO COM RESSALVAS para triagem | 0 | 2 |
| 10-ROBUST | q por braço | grupos | explicacao | SEM PROBLEMAS DETECTADOS | 0 | 0 |
| 11-CROSS | q do llama por braço | grupos | explicacao | SEM PROBLEMAS DETECTADOS | 0 | 0 |
| 13-ADAPTIVE | q por política (replay) | grupos | explicacao | SEM PROBLEMAS DETECTADOS | 0 | 0 |

<p align="center">Fonte: analise_estatistica.py (academic-q1); relatórios .md e .json em analise_estatistica/.</p>

Todos os relatórios terminaram com código de saída 0 e sem erro. No 09-MIX, o modelo quadrático pré-registrado tinha posto deficiente (o termo z² é inestimável com dois níveis de β) e foi reajustado sem esse termo; o R² de predição foi 0,619 para q e 0,928 para log T, aptos apenas para triagem. Os testes de Friedman do 10-ROBUST, do 11-CROSS-LLM e do 13-ADAPTIVE são testes de superioridade: a ausência de significância não demonstra equivalência, que vem dos critérios de não inferioridade.

## 7 Discussão

### 7.1 Achados

- Confirmatório (08B.2): a P11 é não inferior ao M0 com δ = 0,05 e economiza 52,5 % dos tokens (razão das somas) no qwen2.5-coder:7b.
- DEV (10-ROBUST): P11 e P11G mantêm a não inferioridade sob distrator de log de 25 % e outra seed; as misturas fixas não.
- DEV (11-CROSS-LLM): a decisão fixa da P11 mantém a não inferioridade no llama3.1:8b.
- Engenharia: o pacote estático é exatamente equivalente ao validado; o ciclo adaptativo rejeita um challenger por um gate pré-definido.

### 7.2 Interpretação

A economia vem de uma escolha por caso: a P11 comprime quando o modelo de qualidade prevê acerto e recua ao M0 quando não, o que protege os arquétipos estruturados (json_tool) que as misturas fixas prejudicam. O dano em git_diff visto no 08B.2 não se repetiu no 10-ROBUST, o que indica efeito instável ou dependente do corpus, e não uma falha sistemática da política.

### 7.3 Comparação entre etapas

A economia da P11 foi 0,528 no 08B.2, 0,534 no 10-ROBUST e 0,547 (física) no llama; Δ ficou entre −0,025 e +0,002. As misturas do 09-MIX, viáveis no DEV daquela etapa, falharam sob o critério mais rígido e em famílias novas, padrão compatível com a maldição do vencedor (winner's curse). Os corpora das etapas são distintos e não foram concatenados.

### 7.4 Limitações

- Corpus sintético de 8 arquétipos e desfecho de acerto exato de uma linha; não há validação em tarefas reais de agentes.
- Só o 08B.2 é confirmatório; 09-MIX, 10-ROBUST e 11-CROSS-LLM são DEV, sem reserva confirmatória nova.
- O ruído do 10-ROBUST não perturba o roteamento nem o OOD; a escolha P11G × P11 se decide por cerca de dois casos.
- No 11-CROSS-LLM a decisão é a mesma nos dois modelos, os casos são reutilizados do 10-ROBUST e a folga do LCB99 da P11 no llama é de cerca de um caso; não houve baseline ingênuo de mesma economia.
- A faixa superior de probabilidade da P11 é sobreconfiante; o challenger adaptativo falhou na calibração; o replay só avalia ações observadas.
- json_tool e logs ficam abaixo de 0,65 de acerto até no M0.
- Perfil misto GPU/CPU e num_ctx diferente no llama; não se promete igualdade bit a bit entre versões, hardware ou perfis de offload.
- Nada foi commitado; o estado existe apenas na árvore de trabalho local.

## 8 Conclusão e decisões pendentes

O protocolo mestre foi concluído sem parada material e com todos os gates técnicos aprovados. A P11 é a única arquitetura com evidência confirmatória de não inferioridade com economia substancial; a sua robustez a ruído e a transferência para um segundo modelo têm suporte de desenvolvimento, com as ressalvas acima. Ficam para decisão humana: (1) a política padrão do pacote estático, P11G pela regra ou P11, mais econômica e empatada em qualidade, o que exigiria uma versão 1.0.1; (2) a aprovação científica de cada etapa; (3) o commit e, separadamente, o push.

## Apêndice A - Inventário de dados

Os arquivos abaixo foram copiados para a pasta dados/ deste relatório, organizados por etapa; os derivados das figuras estão em dados/derivados/. Os arquivos originais continuam nas pastas de cada etapa, e os hashes estão em MASTER/SHA256SUMS.txt.

<p align="center">Tabela 12 - Arquivos de dados incluídos</p>

| Etapa | Arquivo | Bytes |
|---|---|---|
| 08B1S | ARCHITECTURE_DECISION_08B1S.csv | 726 |
| 08B1S | MOE_CALIBRATION.csv | 3 594 |
| 08B1S | MOE_LOAO.csv | 3 455 |
| 08B1S | MOE_ROUTER_RESULTS.csv | 988 |
| 08B1S | SPECIALIST_LOFO_PREDICTIONS.csv | 301 942 |
| 08B1S | SPECIALIST_MODEL_COMPARISON.csv | 7 571 |
| 08B1S | SPECIALIST_OOF_PREDICTIONS.csv | 3 781 216 |
| 08B1S | SPECIALIST_PAIRWISE_HOLM.csv | 1 056 |
| 08B1S | SPECIALIST_STABILITY.csv | 905 |
| 08B2 | CONF_BY_ARCHETYPE_08B2.csv | 745 |
| 08B2 | CONF_BY_SIZE_08B2.csv | 136 |
| 08B2 | CONF_CASE_LEVEL_08B2.csv | 194 767 |
| 08B2 | CONF_FAMILY_LEVEL_08B2.csv | 19 599 |
| 08B2 | CONF_P11_CALIBRATION_08B2.csv | 300 |
| 08B2 | CONF_RESULT_08B2.json | 1 282 |
| 08B2 | STATS_GRUPOS_Q_08B2.csv | 10 855 |
| 08B2 | STATS_GRUPOS_T_08B2.csv | 10 962 |
| 08B2 | STATS_INPUT_D_08B2.csv | 10 193 |
| 08B2 | CONF_OUTCOMES_08B2.csv | 1 319 907 |
| 09MIX | ARM_BY_ARCHETYPE_09MIX.csv | 11 961 |
| 09MIX | ARM_SUMMARY_09MIX.csv | 5 826 |
| 09MIX | MIX_RESULT_09MIX.json | 3 831 |
| 09MIX | MIX_VS_ANCHORS_09MIX.csv | 5 629 |
| 09MIX | MIXTURE_MODEL_CV_09MIX.csv | 440 |
| 09MIX | PARETO_09MIX.csv | 3 493 |
| 09MIX | PARETO_09MIX.json | 187 |
| 09MIX | STATS_INPUT_CELLS_09MIX.csv | 1 937 |
| 09MIX | DEV_OUTCOMES_09MIX.csv | 1 048 998 |
| 10ROB | NOISE_MODEL_10ROB.csv | 1 145 |
| 10ROB | ROBUST_BY_ARCHETYPE_10ROB.csv | 1 924 |
| 10ROB | ROBUST_POLICY_10ROB.json | 412 |
| 10ROB | ROBUST_RESULT_10ROB.json | 6 493 |
| 10ROB | ROBUST_SUMMARY_10ROB.csv | 2 622 |
| 10ROB | STATS_INPUT_Q_10ROB.csv | 5 723 |
| 10ROB | DEV_OUTCOMES_10ROB.csv | 1 093 582 |
| 10ROB | COLLECTION_CLOSED_DEV.json | 246 |
| 10ROB | COLLECTION_CLOSED_PILOT.json | 244 |
| 10ROB | DEV_10ROB_GATE.json | 637 |
| 10ROB | PILOT_10ROB_GATE.json | 761 |
| 11CROSS | COMPONENT_CLASSIFICATION_11CROSS.csv | 400 |
| 11CROSS | CROSS_BY_ARCHETYPE_11CROSS.csv | 4 697 |
| 11CROSS | CROSS_RESULT_11CROSS.json | 7 337 |
| 11CROSS | CROSS_SUMMARY_11CROSS.csv | 2 325 |
| 11CROSS | MODEL_X_CONTROL_11CROSS.csv | 363 |
| 11CROSS | STATS_INPUT_Q_LLAMA_11CROSS.csv | 5 492 |
| 11CROSS | CROSS_OUTCOMES_11CROSS.csv | 276 385 |
| 11CROSS | COLLECTION_CLOSED_CROSS.json | 244 |
| 11CROSS | CROSS_11CROSS_GATE.json | 690 |
| 12STATIC | EQUIVALENCE_STATIC.csv | 29 432 |
| 12STATIC | EQUIVALENCE_STATIC.json | 135 |
| 13ADAPT | ADAPTIVE_CYCLE_RESULT.json | 5 874 |
| 13ADAPT | OFFLINE_VALIDATION_REPLAY.csv | 40 579 |
| 13ADAPT | STATS_INPUT_Q_13ADAPT.csv | 1 954 |
| 13ADAPT | CHAMPION | 11 |
| 13ADAPT | versions.jsonl | 2 260 |
| MASTER | MORSM_AI_MASTER_RESOURCE_ACCOUNTING.csv | 523 |
| MASTER | ARTIFACT_MANIFEST.json | 33 555 |
| MASTER | MORSM_AI_MASTER_ARTIFACT_MANIFEST.json | 33 555 |
| MASTER | MORSM_AI_MASTER_DECISION.json | 1 269 |

<p align="center">Fonte: Pastas de análise de cada etapa em runs/MORSM_MASTER_CONTINUATION.</p>

## Apêndice B - Reprodução

- Figuras: <venv>/python scripts/figuras.py (q1fig, largura final de 160 mm, auditoria automática sem erro).
- Relatório: python scripts/montar_relatorio.py, seguido de tabelas_abnt.py para o estilo de três linhas.
- Coletas e análises de cada etapa: ver MASTER/MORSM_AI_MASTER_REPRODUCE.md.

*Declaração de uso de IA: o código, as análises e este relatório foram produzidos com assistência do Claude Code (Anthropic), sob supervisão do autor; as inferências experimentais foram executadas apenas pelos modelos locais.*
