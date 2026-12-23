# Resultados científicos (DEV; REAL_EXECUTION, `qwen2.5-coder:7b` local)

**Pergunta:** o MORSM-AI consegue reduzir o consumo informacional de um agente LLM em sessões longas sem degradar a qualidade final, a retenção e a conclusão da tarefa?

**Resposta neste harness:**
- reduz os tokens em 60 % a 71 % contra baselines de histórico integral;
- preserva fatos críticos;
- mantém a qualidade **próxima**: −0,03 contra o melhor baseline, IC95 de −0,11 a +0,06;
- mas a não inferioridade com margem de 0,05 **não foi demonstrada** com 9 sessões.

## Desenho
- Unidade: a sessão. 9 sessões DEV de 16, 32 e 48 passos (3 de cada), 288 perguntas por braço.
- Pool de 32 arquivos `.py` reais, disjunto do PILOT. Trajetória roteirizada e idêntica entre braços, com seed fixa por chamada.
- Perguntas: ORDER (definição seguinte) e DETAIL (quem chama `x`), com gabarito por AST; FACT (decisão plantada, sondada 4 a 16 passos depois).
- Primário: acerto do B_STATIC contra o A_FULL, margem 0,05, bootstrap de sessões.
- Secundários: tokens, retenção, comparação com o A_WINDOW e, pela Emenda 1 (pós-hoc), com o A_SAFE.

## Achados (separados de interpretação)
1. **Tokens.**
   - Achado: o B usou 0,398 dos tokens físicos do A_FULL (totais) e 0,294 dos do A_SAFE; a razão por sessão contra o A_FULL foi 0,394 (IC95 0,360–0,425). Wilcoxon B − A_FULL nos tokens: Holm p = 0,012.
   - Interpretação: a economia é estrutural. O B mantém ≈ 5k tokens por chamada qualquer que seja o horizonte, enquanto o histórico integral cresce até o teto.
2. **Acerto.**
   - Achado:
     - por chamada: A_SAFE 0,868, B 0,812, A_FULL 0,805, A_WINDOW 0,476;
     - B − A_FULL = +0,014 (bootstrap −0,062 a +0,088; t −0,080 a +0,108);
     - B − A_SAFE = −0,030 (bootstrap −0,108 a +0,056; t −0,132 a +0,072);
     - B − A_WINDOW = +0,311 (Holm p = 0,012).
   - Interpretação: não há diferença detectável entre o B e os baselines integrais, e a amostra não exclui perda de até ≈ 0,1. Contra uma regra fixa de mesmo custo, a memória em camadas faz grande diferença.
3. **O baseline padrão do runtime é enganoso.**
   - Achado: nas 113 chamadas em que o Ollama truncou o A_FULL, o acerto estrito foi 0/113 e a resposta média teve 10,7 palavras (contra 1,0 fora do truncamento). Com o harness cortando o histórico e preservando o system (A_SAFE), o acerto nessas mesmas chamadas foi 0,823.
   - Interpretação: o truncamento do runtime provavelmente descarta a instrução junto com o histórico antigo. É inferência; o prompt efetivo não foi registrado. Qualquer comparação de sessão longa contra o "contexto padrão do Ollama" superestima o ganho.
4. **Fases (exploratório).**
   - Achado: antes do ponto de truncamento do A_FULL, A_SAFE 0,897 contra B 0,789; depois, 0,823 contra 0,850.
   - Interpretação: o orçamento fixo do B atrapalha quando todo o histórico ainda cabe. A composição de tipos de pergunta muda entre as fases (DETAIL/FACT/ORDER = 63/27/85 antes e 35/53/25 depois), e essa análise não estava no protocolo. É hipótese para a política híbrida, não conclusão.
5. **Por tipo.**
   - Achado: B / A_SAFE: DETAIL 0,786 / 0,745; ORDER 0,700 / 0,882; FACT 1,00 / 1,00.
   - Interpretação: o B perde em ORDER, onde 33 de 110 respostas dependiam do resumo WARM, com 36 % de acerto nelas. O resumo estrutural sozinho é pior que ver o código.
6. **Generalização de escala.**
   - Achado: calibrado com sessões de 24 passos, o B manteve 0,79 de acerto nos passos 41–48, sem estado OOD.

## Comparação com o MORSM-AI anterior
O Static P11 (por chamada) não se aplicava a esta tarefa, porque a trava OOD fazia contextos de mais de 14k virarem M1. O Long Horizon é a primeira camada do projeto que economiza tokens em sessões acima de 30k. É uma comparação de escopo, não de desempenho no mesmo conjunto.

## Estatística obrigatória (`analise_estatistica.py`)
| Análise | Veredito | Código de saída |
|---|---|---:|
| `grupos` acerto por sessão × braço (bloco = sessão) | SEM PROBLEMAS (Friedman χ² = 14,1, p < 0,001) | 0 |
| `grupos` tokens por sessão × braço | COM RESSALVAS (Levene p = 0,038 → teste não paramétrico usado) | 0 |
| pós-testes Wilcoxon + Holm | `analise_estatistica/posthoc_wilcoxon_holm.json` | — |
| RSM tokens (otimização) | APTO COM RESSALVAS; externos dentro do PI95 | 0 |
| RSM disponibilidade (otimização) | INAPTO (falta de ajuste); justificado, sem uso para otimizar | 1 (justificativa anexada) |
| ML AUC por fold | SEM PROBLEMAS (Friedman p = 0,009 e 0,031; sem poder para pares) | 0 |
