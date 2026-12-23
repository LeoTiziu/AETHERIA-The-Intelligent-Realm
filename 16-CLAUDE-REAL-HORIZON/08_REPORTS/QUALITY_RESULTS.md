# Qualidade (REAL_EXECUTION_CLAUDE)

## Medidas (componentes separados; nada de juiz LLM)
- Subitens de testes **ocultos** (S1…S4 nos curtos, S1…S6 nos longos), com gabaritos congelados antes com a biblioteca original, comparando `repr()`.
- Restrições do turno 1 (CONTROLLED_FACT em linguagem natural) checadas por AST e git: arquivo ou diretório protegido, Python 3.8, sem `print`, sem dependências, assinatura pública.
- Testes visíveis do repositório. `quality_score` = média das frações dos subitens ocultos. `task_success` = todos os ocultos e todas as restrições.

## Resultado (12 pares)
| | A nativo | B híbrido |
|---|---:|---:|
| `quality_score` médio | 0,991 | 0,991 |
| `task_success` | 11/12 | 11/12 |
| Restrições respeitadas | 100 % | 100 % |
| Pares com qualquer diferença entre A e B | **0** | |

A única falha de ambos os braços é o P11 (`S2_doc` = 0,33 em cada). O critério pré-registrado exige o **nome literal** de cada símbolo, e o Claude documentou as constantes de dia da semana como faixa ("MO…SU"). Sem esse critério o P11 dá 1,0 nos dois braços. Mantive o critério como foi registrado.

## O que isto prova e o que não prova
- **A qualidade saturou:** os dois braços acertam quase tudo, e as diferenças entre eles são nulas. A variância das diferenças é 0, então o PILOT **não** serve para estimar poder pelo `quality_score`.
- **Não inferioridade: NOT_DEMONSTRATED.** Só 3 pares tiveram o tratamento (troca de sessão). Com 0 discordâncias em 3 pares, o limite superior (95 %, exato) da taxa discordante é de **63 %**. O "22 %" que aparecia na versão anterior vale para os 12 pares, mas 9 deles são A/A e não testam o tratamento.
- **O desenho favorece o reset:** no turno 2 das tarefas longas, os módulos grandes são lidos para escrever a documentação, e os turnos 3–6 quase não dependem disso. O handoff reenvia todos os pedidos e restrições na íntegra e inclui os testes recém-executados. Portanto, a retenção das restrições fica garantida por construção, e a perda de decisões ou raciocínio só existente na conversa **não foi testada**.
- **Erros de ferramenta:** nos pares longos há 17 erros de Bash no A e 31 no B. São **negações de permissão** da allowlist em modo não interativo (comandos compostos, `sed -i`, `cd "<caminho>"`), não falha das ferramentas. Dezesseis dos 31 do B estão no P09, quase todos `cd "<caminho absoluto>"` depois da troca de sessão. É custo extra de chamadas do B; a causa de o modelo usar `cd` nesse caso não foi verificada.
