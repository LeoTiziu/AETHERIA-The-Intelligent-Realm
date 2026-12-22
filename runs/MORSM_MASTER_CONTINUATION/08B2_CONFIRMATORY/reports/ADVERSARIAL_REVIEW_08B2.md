# Revisão adversarial independente do 08B.2-CONF (P11 × M0)

Veredito final: **CONFIRMED_WITH_CAVEAT**. O PASS é legítimo como não inferioridade agregada, sob SAP, em corpus sintético, com um único LLM. Não sustenta "P11 preserva a qualidade" nem promoção sem condição.

Verificado pela leitura do SAP, do freeze, do executor, da análise e dos CSVs, com recálculo em pandas. Nenhuma inferência foi executada.

## 1. Aderência ao SAP (item 1)
Conferido:
- Hashes do SAP e dos valores críticos coincidem com `FREEZE_08B2.json` (sha 6d2ab9b8…, igual ao registrado no snapshot de início). O `decision_sha256` do freeze (663f7dea…) coincide com o arquivo de decisão atual.
- `analysis_08b2.py` usa t = (média − limite)/(DP/√G), com G = 256 famílias, ddof = 1. Os limites são 0,65, −0,05 e 0,20, e os críticos vêm do JSON congelado (1,6885; 1,9230; 1,6981). A regra é IUT com todos t > crítico. Recalculei C2: média −0,02474, DP 0,10964, t = 3,686.
- A unidade é a família (d_f, s_f = 1 − ΣT1/ΣT0). Não há ajuste pós-hoc visível. O bootstrap usa a seed do SAP (20280103).
- Ordem aleatorizada (seed 20280302), mesma seed de geração nos dois braços (máx. 1 seed por caso) e sem família consecutiva. Gate técnico PASS: 3.072 chamadas, 0 abandonos, 0 STOP. Teto de chamadas e tokens respeitado (17,99 M de 30 M).
- Linha do tempo: freeze 14:27:55Z, início 14:29:24Z, primeira chamada 14:29:35Z, lacre 16:31:59Z. O freeze anterior foi invalidado antes de qualquer chamada (bug de caminho), e a nota está na decisão. É compatível com o dito, mas só os timestamps o atestam.

Achados:

| # | Gravidade | Categoria | Evidência | Correção mínima |
|---|---|---|---|---|
| 1.1 | MENOR | EDITORIAL | O SAP diz S = 20.000 e "reamostragem empírica" para C3. O `regra` do JSON diz "S=5000" para C3. | Registrar a discrepância no relatório; não muda a decisão (t3 = 17,1 contra 1,70). |
| 1.2 | MENOR | METODOLÓGICO | O freeze não inclui hash do `FREEZE_08B2_INVALIDATED_LOC_BUG.json` nem do conteúdo antigo da decisão. O texto da decisão mudou entre os dois freezes (f13d5b… para 663f7d…). | Declarar que a única diferença foi a nota técnica e o caminho. NÃO VERIFICÁVEL COM O MATERIAL ATUAL: o texto antigo não foi preservado. |
| 1.3 | MENOR | METODOLÓGICO | O analisador estatístico foi rodado com `explicacao` e o teste recomendado é Wilcoxon contra H0 = "sem diferença". O resultado (P11 < M0, p < 0,001) não é o teste de não inferioridade. O aviso Levene em tokens é irrelevante para o teste pareado usado. | Relatar o Wilcoxon só como descritivo, ao lado do teste IUT. Não o citar como "contradição". |
| 1.4 | MENOR | METODOLÓGICO | O SAP só prevê um desfecho secundário ("ARCHETYPE_HARM") sem consequência. Ele era critério de elegibilidade (c5) no 08B.1-R e no PROTOCOL_08B1S. Aqui virou descritivo. | Ver item 4. |

## 2. Vazamento e contato CONF ↔ treino (item 2)
Nenhum vazamento direto encontrado:
- Corpus novo (seed 20280301, famílias BK*): 0 famílias em comum, 0 pares pergunta-contexto repetidos e 0 contextos exatos repetidos. Jaccard máximo de linhas 0,115 contra o material anterior. Perguntas sem resposta nem fato necessário. `chaves_proibidas_no_publico` = 0.
- O arquivo oculto só é lido após `COLLECTION_CLOSED_CONF.json`. As decisões do P11 (`P11_DECISIONS_08B2.csv`) foram tomadas sobre dados públicos antes da coleta, e estão no manifesto.
- Nenhum ajuste de política, de limiar ou de teste após o CONF (a análise só lê arquivos congelados).

Achados:

| # | Gravidade | Categoria | Evidência | Correção mínima |
|---|---|---|---|---|
| 2.1 | MAIOR | METODOLÓGICO | O CONF vem do mesmo gerador sintético (`c1_corpus.py`) que o DEV. O P11 foi escolhido entre P1–P12 nas 64 famílias DEV, e os valores críticos foram calibrados com o gerador do DEV. É confirmatório em instâncias, não em distribuição. O estrato CONF-OOD está NOT_EXECUTED. Jaccard baixo não mede dependência de modelo-gerador (modelos de contexto, gabaritos). | Dizer "confirmatório intra-gerador". Informar número de gabaritos por arquétipo. NÃO VERIFICÁVEL COM O MATERIAL ATUAL se as 256 famílias são independentes em estrutura; o n efetivo pode ser menor que 256. |
| 2.2 | MENOR | METODOLÓGICO | O DEV estimou Δ = +0,5 pp [−3,6; +4,7] e a calibração assumiu delta_obs = +0,0052. O CONF deu −2,5 pp (LCB −3,6 pp). Cheira a winner's curse (seleção do champion no mesmo DEV). | Registrar como encolhimento esperado e usar −2,5 pp, não +0,5 pp, como estimativa operacional. |

## 3. O PASS e sua formulação (item 3)
Números recalculados, coerentes com `CONF_RESULT_08B2.json`:
- p1 = 0,792 (M0 = 0,817). Perda de 2,47 pp. Limite inferior unilateral 95 % por bootstrap: −3,65 pp, contra a margem de −5 pp.
- Economia média 0,528 (razão de médias 0,525; LCB 0,492).
- Discordantes por caso: 60 perdas contra 22 ganhos, com teste binomial p ≈ 3·10⁻⁵. 201 de 256 famílias têm d = 0, e a média −0,025 vem de 55 famílias.

Formulação defensável: "No corpus sintético CONF (256 famílias novas, 8 arquétipos balanceados, qwen2.5-coder:7b Q4_K_M, prompt D1), P11 foi não inferior a M0 em qualidade com margem de 5 pp (média −2,5 pp; LCB95 −3,6 pp) e reduziu o uso de tokens em cerca de 53 %. P11 é pior que M0 em média: a perda é real e estatisticamente detectável."

Achados:

| # | Gravidade | Categoria | Evidência | Correção mínima |
|---|---|---|---|---|
| 3.1 | MAIOR | METODOLÓGICO | Não inferioridade não é equivalência nem "preserva qualidade". O Wilcoxon p < 0,001 indica perda. Qualquer texto "sem perda" ou "mesma qualidade" é incorreto. | Proibir os termos "equivalente", "sem perda" e "preserva". Reportar a perda com IC. |
| 3.2 | MAIOR | METODOLÓGICO | C1 (p1 ≥ 0,65) é pouco informativo: M0 tem 0,817 e C1 passa com t = 6,8. O trabalho real é feito por C2. A margem de 5 pp é herdada (sem justificativa clínica ou de uso no SAP). A média por arquétipo é balanceada por desenho (12,5 % cada), então o teste é sobre uma mistura que não corresponde a uso real. | Declarar que o PASS vale para a mistura balanceada. Dar o ponto de equilíbrio (item 4). |
| 3.3 | MAIOR | METODOLÓGICO | Efeito de teto/piso. Logs e json_tool têm M0 ≈ 0,43–0,44, e logs tem d = 0 em 32 famílias. Conversation, test_output e code têm M0 ≥ 0,99. Cerca de 60 % da amostra (4 arquétipos) é pouco informativa para a diferença. O IUT agregado é dominado por arquétipos sem sensibilidade. | Reportar o resultado por arquétipo como achado principal, junto do agregado. |
| 3.4 | MAIOR | FACTUAL/EDITORIAL | O escopo do SAP (sintético, um LLM, D1, Q4_K_M) está no aviso do JSON, mas o relatório final pode generalizar. Um único LLM e seed fixa por caso: variância entre seeds e entre modelos não medida. | Manter o escopo no resumo, no título e na conclusão. |
| 3.5 | MENOR | METODOLÓGICO | Temperatura 0,1 e uma só réplica por (caso, braço). A variância intra-caso não foi estimada, mas a unidade-família absorve isso parcialmente. | Registrar como limitação. |

## 4. Dano por arquétipo: bloquear ou condicionar (item 4)
Dados recalculados (Δ = P11 − M0, 32 famílias por arquétipo, bootstrap de famílias 95 %):

| Arquétipo | Δ (pp) | IC95 (pp) | Perdas/ganhos (casos) |
|---|---|---|---|
| git_diff | −12,5 | [−19,8; −5,7] | 31 / 7 |
| mixed | −10,4 | [−14,6; −6,8] | 21 / 1 |
| code | −3,1 | [−6,2; −1,0] | 6 / 0 |
| documentation | +2,6 | [0; +5,7] | 2 / 7 |
| json_tool | +2,1 | [+0,5; +4,2] | 0 / 4 |
| conversation | +1,0 | [0; +2,6] | 0 / 2 |
| test_output | +0,5 | [0; +1,6] | 0 / 1 |
| logs | 0,0 | [0; 0] | 0 / 0 |

Os danos se concentram em P01/P02 aplicados a git_diff (P02: Δ −46 pp em 26 casos) e mixed (P01: Δ −24 pp em 83 casos). Por tamanho: git_diff SMALL −32,8 pp, mixed LARGE −17,2 pp, SMALL −14,1 pp. O dano agregado em SMALL é −5,1 pp, no limite da margem.

Calibração: o P11 previu Δ ≈ 0 para git_diff (+0,002) e mixed (+0,003). Observado: −0,125 e −0,104. A probabilidade prevista em git_diff foi 0,871 contra 0,667 observado (−20 pp), e a faixa (0,95; 1] tem 0,994 previsto contra 0,955 observado (n = 849). O guarda de Mahalanobis (OOD = 0 em git_diff) não detectou o problema, porque o dano é de mapeamento, não de covariável. Brier de P11 = 0,083 contra 0,064 de M0.

Ponto de equilíbrio: se git_diff e mixed (média Δ ≈ −11,5 pp) tivessem peso w na carga real e os demais 6 arquétipos Δ ≈ +0,5 pp, a margem de −5 pp se esgotaria em w ≈ 0,46 (estimativa pontual, sem incerteza). No desenho balanceado, w = 0,25.

Achados:

| # | Gravidade | Categoria | Evidência | Correção mínima |
|---|---|---|---|---|
| 4.1 | **CRÍTICO** (para promoção) | METODOLÓGICO | ARCHETYPE_HARM (Δ ≤ −0,10) disparou em dois de oito arquétipos, com ICs de 95 % que excluem Δ = 0 (git_diff [−19,8; −5,7]; mixed [−14,6; −6,8]) e que, no caso de mixed, ficam em grande parte além de −5 pp. O 08B.1-R e o PROTOCOL_08B1S usavam "sem ARCHETYPE_HARM" como critério de elegibilidade (c5). O SAP do 08B.2 rebaixou-o a descritivo. Pelas regras anteriores o P11 seria inelegível. Além disso, a robustez do P11 no DEV (pior arquétipo −4,2 pp) não se reproduziu (−12,5 pp). | Não promover o P11 como política geral. Promoção só condicional: nos arquétipos com Δ ≥ −5 pp e fora de git_diff e mixed, ou com roteamento que force M0 nesses dois. |
| 4.2 | MAIOR | METODOLÓGICO | Qualquer regra "bloquear só git_diff/mixed" é pós-hoc, formulada depois de ver o CONF. Ela deve ser tratada como hipótese a testar no 09-MIX/novo CONF, não como resultado confirmado. A autorização proíbe CONF_TUNING e SILENT_CRITERIA_CHANGE. | Registrar a restrição como NOVA hipótese, com critério e corpus novos. Não retunar o P11 com estes dados. |
| 4.3 | MAIOR | METODOLÓGICO | Comparações por arquétipo são 8 testes sem controle de multiplicidade. Os p do Wilcoxon por arquétipo (git_diff 0,005; mixed 0,0003; code 0,06) são descritivos. Mesmo com Bonferroni (8), git_diff e mixed sobrevivem. | Declarar que são exploratórios; reportar IC, não p. |
| 4.4 | MENOR | METODOLÓGICO | Os IC por arquétipo usam 32 famílias, e resolução de 1 caso = 0,52 pp. Em logs, IC degenerado [0; 0]. | Não interpretar "0 dano" em logs como evidência de equivalência. |

Recomendação sobre o item 4: **condicionar, e bloquear a promoção irrestrita**. O estado correto é "PASS agregado; promoção NÃO autorizada; uso condicional com M0 forçado em git_diff e mixed, a ser reconfirmado".

## 5. Ameaças à validade (item 5)
| # | Gravidade | Categoria | Evidência | Correção mínima |
|---|---|---|---|---|
| 5.1 | MAIOR | METODOLÓGICO | Validade externa: corpus sintético, 8 arquétipos, um LLM de 7B quantizado, um prompt de sistema, contexto de até ~14 mil tokens. Nenhum dado real. | Manter no escopo; não generalizar. |
| 5.2 | MAIOR | METODOLÓGICO | Classificação de arquétipo: o P11 decide a ação com o tipo detectado (`kind_detected`, concordância 1,0 no corpus sintético). Em dados reais o detector errará, e o "mixed" é o caso mais próximo. O dano em mixed (−10,4 pp) é então um indício do risco real. | Medir a taxa de erro do detector em dados reais antes de qualquer uso. |
| 5.3 | MAIOR | METODOLÓGICO | Contabilidade de tokens: T = T_in lógico (tokenizador Qwen 1,5B congelado) + T_out. A metrologia exigia ≥ 0,99 de concordância com o runtime. Aceitável, mas a economia (52,5 %) conta tokens, não latência ou custo. A latência não foi usada como desfecho. | Chamar de "economia de tokens", não de "economia" geral. |
| 5.4 | MENOR | METODOLÓGICO | Seleção do champion (P11 contra P12) foi declarada indistinguível no 08B.1-R (desempate por economia dentro do ruído). O CONF testou só P11 contra M0, sem P12 nem M1. Não há contraste com baselines fortes alternativos (por exemplo, compressão mais simples). | Reconhecer que P11 não foi comparado com P12 nem com M1 no CONF. |
| 5.5 | MENOR | METODOLÓGICO | Distribuição de d: 78,5 % de zeros, cauda esquerda longa (mín. −0,67). O t com crítico simulado é razoável, e o bootstrap confirma (LCB −3,65 pp). Sem sensibilidade. A margem é folgada em t, apertada em pp (1,4 pp). | Relatar o IC bootstrap como estimativa principal. |
| 5.6 | MENOR | EDITORIAL | Poder: o gate de G = 250 foi dimensionado com τ = 3 e delta_obs ≈ +0,5 pp. Com Δ real de −2,5 pp o poder era menor. A conclusão do PASS tem t = 3,69, mas um resultado quase-limite teria sido ambíguo. | Registrar. |

## 6. A conclusão se sustenta sem os resultados mais frágeis?
Perguntas de refutação:
- Sem git_diff, Δ = −1,0 pp (t vs −5 pp = 7,4). Sem git_diff e mixed, Δ = +0,5 pp. O PASS agregado é robusto à remoção dos dois arquétipos. A conclusão "não inferior em média" independe deles. A conclusão "seguro por arquétipo" não.
- Vantagem sobre o baseline mais forte: economia de tokens de 52,5 % ao custo de −2,5 pp. Não há vantagem em qualidade, e o baseline M0 é o teto. Não foi testado contra baselines intermediários (P12, M1).
- Replicação: o desenho (família, seed, ordem, hashes) é replicável. Uma replicação com outro seed de corpus deve dar o mesmo sinal agregado. A reprodutibilidade bit a bit entre hardware/versões do Ollama não é garantida (RTX 5070 Laptop, Ollama 0.40.24).

## 7. Recomendações para o 09-MIX
1. **Tratar o resultado como "PASS agregado com dano localizado"**. Não promover P11 como política geral. Marcar `PROMOTION = NOT_AUTHORIZED` e `AUTO_PRODUCTION_PROMOTION = FALSE`.
2. Usar a mistura como fator de desenho: variar a proporção de git_diff/mixed (por exemplo 0, 25, 50 %) e medir Δ. O ponto de equilíbrio estimado (w ≈ 0,46) é uma hipótese a testar, não um resultado.
3. Pré-registrar, antes do 09-MIX, o critério por arquétipo: Δ_a com LCB 95 % ≥ −0,05 por arquétipo (ou por mistura-alvo), e o tratamento da multiplicidade. Não reutilizar o corpus CONF nem retunar P11 com ele (CONF_TUNING = FALSE).
4. Se for testar o roteador "M0 forçado em git_diff/mixed" (P11-R), declarar que é pós-hoc, derivado do CONF, e confirmar em corpus novo (seeds novas) antes de qualquer afirmação.
5. Investigar a causa do dano antes de mexer na política: P01/P02 em git_diff removem linhas necessárias? Verificar `FR` (retenção de fatos) por ação e arquétipo no `CONF_OUTCOMES_08B2.csv`. NÃO VERIFICADO neste parecer.
6. Corrigir a calibração: o P11 supõe p ≈ 0,87 em git_diff e observa 0,67. Usar a calibração por arquétipo, ou um limiar de risco, no roteador. O guarda de Mahalanobis só detecta deslocamento de covariável.
7. Incluir no 09-MIX baselines intermediários (P12, M1, compressão sem aprendizado) com o mesmo orçamento, e um segundo LLM, se o escopo permitir (Cross-LLM). Sem isso, nenhuma generalização.
8. Documentar a margem δ = 0,05 e o limite de dano 0,10 como convenções do projeto, sem base externa, e dar a sensibilidade (por exemplo δ = 0,03).
9. Relatar tamanho de efeito com IC (Δ, economia, razão de médias, por arquétipo) em vez de p-valores. O texto final deve trazer a frase de escopo item 3 e a lista de limitações dos itens 2.1, 3.2, 3.3, 4.1, 5.1 e 5.2.

## 8. Veredito
**CONFIRMED_WITH_CAVEAT.**
- O que se confirma: o pipeline seguiu o SAP congelado (sem desvio detectável), sem contato CONF ↔ treino, com IUT C1, C2 e C3 todos rejeitados. A não inferioridade agregada (margem de 5 pp) e a economia de tokens (> 20 %) valem para o corpus sintético, nos 8 arquétipos balanceados, com um único LLM.
- O que não se confirma: ausência de perda (há perda real de 2,5 pp), segurança por arquétipo (dano de 12,5 pp em git_diff e 10,4 pp em mixed, calibração falha) e generalização.
- Gravidade global: um CRÍTICO (4.1, para promoção, não para o PASS); MAIORES: 2.1, 3.1, 3.2, 3.3, 3.4, 4.2, 4.3, 5.1, 5.2; os demais são MENORES. Nenhum bloqueante para registrar o estado 08B2_CONF_PASS.
