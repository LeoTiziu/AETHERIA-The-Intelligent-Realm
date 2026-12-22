# Revisão adversarial independente — 09-MIX (exploratório, DEV)

Data: 2026-12-21. Revisor independente. Nenhum script de inferência do projeto foi executado. Foram feitas recomputações com pandas e scikit-learn sobre `eval/DEV_OUTCOMES_09MIX.csv` e `planning/09MIX/plan/COMPOSITION_09MIX_DEV.csv` (scripts de rascunho fora do repositório; resultados abaixo).

## Veredito: CONFIRMED_WITH_CAVEAT

Confirmado: a execução é íntegra, o estado `09MIX_COMPLETE_REGION_FOUND` segue a regra pré-registrada, e a emenda foi legítima. Não é confirmado: qualquer leitura de que exista uma composição *melhor* que M0, ou de que a vizinhança "domina". O que o dado sustenta é só "alguns braços compactos não são distinguíveis do M0 (que usa 8 mil tokens) ao custo de 60–80 % menos tokens", e isso é uma hipótese para o 10-ROBUST, não um resultado.

## 1. Aderência ao protocolo e à emenda

Verificado:
- Os hashes de `analysis_09mix.py` (e9f80340…), `analysis_09mix_pareto.py` (e1aaf5c5…) e `PROTOCOL_09MIX.md` (39ddcf8a…) hoje conferem com os freezes.
- Linha do tempo (horário local, mtime): protocolo 13:42, freeze 13:46:28, início do PILOT 13:46:47, Emenda 13:49:00, freeze da emenda 13:49:08, fim do PILOT 13:49:53, início do DEV 13:51, fim da coleta DEV 14:35, análise 14:36. A emenda foi registrada durante o PILOT e antes de qualquer coleta DEV; a afirmação "antes de qualquer leitura de resultado" é plausível para o DEV e, no máximo, não verificável para o PILOT (8 casos, nunca usados na decisão).
- As três adições (E1.1 comparação de delineamentos, E1.2 mapeamento de fatores, E1.3 Pareto) são aditivas e não alteram os estados de decisão. A emenda é legítima.

Achados:

1. [MAIOR | METODOLÓGICO] Modelo quadrático do A4 rodado sem z². O protocolo pede "modelo quadrático" e z tem só 2 níveis (z² inestimável). O desvio é correto, mas aparece apenas no relatório do analisador, não numa emenda nem em nota do protocolo. Correção: registrar na errata do 09-MIX e no manuscrito. O R² de predição por LOO (0,619 para q; 0,928 para log T) refere-se ao nível de célula (n = 20, p = 9, gl = 11), sem réplicas e com termos fixados antes (INFO TERMOS_FIXOS). É apenas triagem.
2. [MENOR | METODOLÓGICO] E1.1 avalia o desenho com composições nominais (G = 0,93), mas o modelo usa as realizadas (G = 1,41 e D-eficiência menor). A conclusão "menor G entre os comparados" vale só para o nominal. Correção: mencionar a diferença; o desvio de §32 já foi declarado.
3. [MENOR | EDITORIAL] E1.2 retira o fator b e o k do mestre (§30). O 09-MIX estima composição a β fixo, não o efeito de b. Isso precisa constar nas limitações e na leitura do 10-ROBUST (P11 usa r×b).
4. [MENOR | METODOLÓGICO] O Pareto E1.3 usa o DP entre famílias de q como "variância". Para respostas binárias o DP é função de q, logo redundante com q. O "pior arquétipo q" tem 12 casos/4 famílias por arquétipo e é quase sempre json_tool. Com 4 objetivos e 21 pontos, 6 não dominados é esperado por acaso, e inclui V_N (q = 0,45) e M0 pelo critério T. O Pareto é descritivo; não pode justificar a escolha do desafiante.

## 2. Seleção pós-hoc e winner's curse

Recomputação:
- Diferenças pareadas por caso contra M0: MX_b20_AX_N 5 ganhos e 3 perdas; MX_b40_E_RN 5 e 3; MX_b40_AX_R 4 e 3; MX_b40_AX_N 4 e 4. O "+0,021" é 2 casos em 96; um teste de sinal exato dá p ≈ 0,73. Não há evidência de superioridade.
- Máximo de Δ entre os 20 braços: observado 0,021. Sob nulo (todas as diferenças centradas e sinais aleatórios por família, 5 000 repetições), o percentil 95 do máximo é 0,175. O melhor braço é inteiramente compatível com ruído.
- Split-half por família (2 000 repetições): escolher o melhor braço em 16 famílias e avaliar nas outras 16 dá Δ médio de −0,011 (DP 0,053) frente ao M0. Ou seja, o "ganho" não se replica.

5. [CRÍTICO se o texto/decisão disser "melhor"; MAIOR caso contrário | METODOLÓGICO] A triagem A2 passa 4 braços por LCB bootstrap com B = 5 000 sobre 32 famílias. O LCB é por braço e sem ajuste de multiplicidade (20 braços); o bootstrap percentil de 32 famílias, com 25 de 32 deltas iguais a 0, é frágil. Esse critério só vale como triagem; o Holm (p ≈ 0,38–0,54) é a leitura correta de "não demonstrado". Correção: o relatório deve dizer "região candidata não confirmada; ganho de q sobre M0 indistinguível de zero", e nunca "q 0,823 vs 0,802" sem o par 5/3.
6. [MAIOR | METODOLÓGICO] O teste t de não inferioridade com Holm sobre deltas por família quase sempre 0 (25/32 em AX_N; valores em {−1/3, 0, 1/3, 2/3}) viola a normalidade. Correção: complementar com o teste exato (sinal/permutação) e um IC exato; não altera o veredito.
7. [MAIOR | METODOLÓGICO] Poder. O EP do Δ por família é ≈ 0,035 (DP de família ≈ 0,2, n = 32). Com margem de 0,05 e α de Holm = 0,05/20, o poder para NI sob Δ verdadeiro 0 é baixo (< 20 %). O desenho não podia confirmar NI neste n; a ausência de significância é falta de poder, não prova de inferioridade, e o "ótimo" não é decidível. Isso reforça que o resultado só pode ser desafiante.
8. [MAIOR | FACTUAL] O M0 é uma referência fraca e heterogênea: q(M0) = 0,42 em json_tool e logs, 0,83–1,00 nos outros seis arquétipos (teto). A não inferioridade em 6 de 8 arquétipos é trivialmente fácil (efeito teto) e as economias de 78 % vêm de comparar com um contexto de ≈ 8 000 tokens. Em json_tool o AX_N tem q = 0,42, igual a M0 (nenhum ganho). Correção: reportar NI por arquétipo e declarar o teto.

## 3. Validade do fator "composição realizada" (endogeneidade)

9. [MAIOR | METODOLÓGICO] A composição realizada é resultado do caso (fechamento depende de n_relevant_lines, tamanho e arquétipo). Evidência: AX_N com nominal 2/3 N realiza N entre 0,52 (test_output; fechamento 0,43; A = 0,44) e 0,70, e o fechamento médio por arquétipo varia de 0,55 (test_output) a 0,93 (json_tool, logs). Portanto a "composição" (A_real, R_real, N_real) é um regressor pós-tratamento, correlacionado com o arquétipo e com o orçamento efetivamente entregue (confusão entre composição e tokens gastos). O fechamento (Σusado/B) varia de 0,38 a 0,995 entre os vértices, o que muda o contexto total entregue, não só a composição. A modelagem em A_real/R_real não identifica um efeito causal de "composição a tamanho constante". O fator causal manipulado é o nominal; QUAD_NOM (log-loss 0,611) deveria ser o modelo de referência para a pergunta causal. Correção: interpretar causalmente apenas o nominal e usar a realizada como descritiva/mediadora; incluir o fechamento ou T_context_delivered como covariável em uma análise de sensibilidade.
10. [MAIOR | METODOLÓGICO] O comportamento dos vértices é parcialmente artefato da implementação: se R não gasta orçamento, as sementes passam a ser as 12 linhas de maior pontuação e `compose` as exclui do contexto (`j not in sds`). V_N e E_AN (R = 0) falham (q 0,44–0,63 e 0,55) porque removem justamente as linhas mais relevantes. Isso não é "N é ruim" nem "N é bom": é um efeito do desenho do código. Do mesmo modo o AX_N funciona porque R_real ≈ 0,13 já inclui as sementes, e N as cerca. O fator N depende de R (não é um componente separável). A leitura "vizinhança dominante" é incorreta: é interação R × N (coeficiente RN = 4,43 no QUAD) em um mecanismo de recuperação BM25 mais janela de contexto. Em AX_N, 65 % do contexto é janela em torno de poucas linhas relevantes, o que é plausível para tarefas de extração pontual de um modelo de 7B (qwen2.5-coder:7b) com contexto longo. Correção: renomear a descoberta como "poucas sementes de relevância mais janela"; não generalizar para outros modelos/tarefas.

## 4. ET vs Scheffé e leitura de COMPOSITION_MATTERS

Recomputação (8 dobras agrupadas por família, mesma semente de partição; log-loss, menor é melhor; a constante de prevalência dá 0,617):
- LIN 0,632 e QUAD 0,625 (relatório); ET completo 0,512 (relatório) e 0,517 (minha recomputação, outra semente do ET).
- ET sem covariáveis (só A_real, R_real, N_real, β) 0,600; ET só com arquétipo e tier 0,716; QUAD + arquétipo + tier 0,640.

11. [MAIOR | METODOLÓGICO] A comparação ET × Scheffé é injusta: o ET recebe tier e arquétipo, e os modelos de Scheffé, não. Q varia de 0,23 (json_tool) a 0,90 (code/test_output); a maior parte da variância de Y é arquétipo. Sem covariáveis, o ET (0,600) é só ligeiramente melhor que a constante (0,617) e que o QUAD (0,625). O mais honesto: nenhum Scheffé bate a constante de prevalência (0,632 e 0,625 > 0,617); eles não têm habilidade preditiva em CV. A frase "melhor modelo CV: ET" não é evidência de estrutura de mistura; é evidência de que arquétipo/tier importam. Correção: reportar a constante como baseline e incluir efeitos de arquétipo/tier (ou efeito aleatório de família) em todos os modelos.
12. [MAIOR | METODOLÓGICO] COMPOSITION_MATTERS = true vem só da razão de verossimilhança LIN × QUAD (LR 50,0, 6 gl, p = 5e-9), com a flag definida por "ou". A LR assume casos independentes, mas as 20 observações por caso e as 3 por família estão correlacionadas (mesmo caso em 20 braços; 96 casos reais, não 1 920), e é calculada dentro da amostra, com C = 10⁶ (quase sem penalização). O critério de CV é falso (`composition_matters_cv: false`; QUAD melhora LIN por 0,006, com EP 0,05). Além disso, LIN já contém efeitos principais de composição (A, R, N soma 1), então LIN × QUAD testa curvatura/interação (sinergia R×N), não "composição importa vs tamanho importa". O protocolo diz que a LR é "descritiva" e depois a usa para ativar a flag: contradição. Correção: reportar a flag como "interação detectada na amostra, não sustentada por CV", com LR por família (cluster/GEE) ou permutação por família.
13. [MENOR | FACTUAL] O ótimo de modelo não foi computado porque o selecionado é ET (o script só otimiza logísticos). Declarar `otimo_modelo_candidato = null` por limitação do script, não por inexistência de região. Como os modelos de Scheffé não têm habilidade em CV, nenhuma otimização por modelo seria defensável de todo modo.

## 5. Plausibilidade e limites do AX_N

14. [MENOR | METODOLÓGICO] A mesma natureza vale para MX_b40_E_RN, AX_R e AX_N (R 0,12–0,40; N 0,27–0,67). O padrão de 4 braços adjacentes (R e N com A baixo) é coerente e dá algum suporte ao "plateau", mas os 4 compartilham os mesmos 96 casos e a mesma referência M0, logo não são evidências independentes.
15. [MAIOR | EDITORIAL] Validade externa: um modelo (qwen2.5-coder:7b), corpus sintético (MP*/MD*), 8 arquétipos, um tamanho de contexto, perguntas públicas, avaliação por linha ANSWER exata, sem réplicas de seed por braço (Y ∈ {0,1}). Nenhuma generalização é possível. Os 96 casos e 32 famílias são o tamanho amostral real (3 casos por família não são independentes).

## 6. Comparações com âncoras (A7)

16. [MENOR | FACTUAL] R15B05 (q 0,750) difere de AX_N em +0,073 (IC [−0,021; +0,177]), que inclui 0. A economia é parecida em b20 (+0,026) e menor em b40. "Misturas mantêm 0,83 vs âncora 0,58 em git_diff" é uma estimativa com 4 famílias (12 casos) por arquétipo; cada família vale 0,083, logo a diferença equivale a 3 casos. Não citar como achado.

## 7. Quem vai ao 10-ROBUST

Sugestão do autor: MX_b20_AX_N (alta economia), MX_b40_E_RN (alta qualidade/Pareto 4 objetivos), P11 e regra derivada P11+M0 em git_diff/mixed.

- Aceitável como desafiantes exploratórios, sob as regras do protocolo (promoção não permitida pelo 09-MIX). Condições:
  1. Declarar os critérios de aceitação do 10-ROBUST antes de ver dados (margem NI, α já com o número de desafiantes).
  2. MX_b20_AX_N é um bom desafiante de custo (economia de 78 %; q igual a M0 em 5/3). MX_b40_E_RN tem a mesma q com economia de 63 %; ambos só diferem de M0 por 2 casos. Se um só pode ir, escolher o AX_N pelo custo; o E_RN entra para cobrir a "outra ponta" de β = 0,40 e para testar a robustez da sinergia R×N. MX_b40_AX_R é praticamente o mesmo ponto (R 0,40; N 0,27) e pode ser descartado; o AX_N de β = 0,40 (q = 0,802, economia 0,615) é dominado pelo b20.
  3. A "regra derivada P11+M0 em git_diff/mixed" nasceu do achado E2 do 08B.2 e de arquétipos com 12 casos; é uma regra pós-hoc e deve entrar rotulada como tal, com a seleção do arquétipo registrada, nunca confundida com a P11.
  4. Incluir M0 e M1 como controles no mesmo orçamento de chamadas e sementes, e não reutilizar as 32 famílias do DEV do 09-MIX para confirmar (winner's curse).
  5. Em json_tool e logs (q(M0) = 0,42) nenhum candidato tem vantagem demonstrada; avaliar por arquétipo.

## Resposta às perguntas de refutação

- A conclusão central se sustenta sem os resultados mais frágeis? Só em forma fraca: a região "de custo baixo sem queda aparente" sobrevive, mas "composição importa" e "AX_N melhor" não.
- O método tem vantagem real sobre o baseline mais forte? NÃO DEMONSTRADA (Δ = +0,021, 5/3 casos; máx. sob nulo 0,175).
- As limitações declaradas bastam? Não: faltam teto, endogeneidade, artefato das sementes, comparação ET, poder.
- A comparação com a literatura é honesta? NÃO VERIFICÁVEL COM O MATERIAL ATUAL (o 09-MIX não cita literatura).
- Uma replicação obteria o mesmo? A execução é reprodutível por hashes e seeds em tese; o ranking dos braços de topo, não (ver split-half).

## Tabela de gravidade

| Gravidade | Itens |
|---|---|
| CRÍTICO | nenhum no registro atual; o item 5 vira CRÍTICO se qualquer texto afirmar superioridade ou "ótimo" |
| MAIOR | 1, 6, 7, 8, 9, 10, 11, 12, 15 |
| MENOR | 2, 3, 4, 13, 14, 16 |
