# Limitações

## Validade externa
1. **Não é Claude Code.** As sessões reais rodaram no `qwen2.5-coder:7b` local (Ollama, `num_ctx` 24576, RTX 5070 Laptop de 8 GB). Nada aqui se transfere a Claude, a outro modelo ou a outro runtime sem teste. O A/B no Claude Code está `BLOCKED_EXTERNAL`, por falta de autorização de orçamento.
2. **Tarefa sintética e roteirizada.** A trajetória é fixa e igual entre braços: não há decisões do agente, ferramentas reais, edição de código nem testes executados (o projeto proíbe executar código candidato). As perguntas têm resposta curta, com gabarito gerado por AST (ORDER, DETAIL), e os fatos seguem um molde fixo ("Decision: …", "Update: …"). Por isso **retrabalho** (`rework_*`) não é aplicável no harness. Ele só foi medido de forma observacional nos transcripts reais.
3. **Um repositório e 67 arquivos** (35 PILOT e 32 DEV, disjuntos). As 9 sessões do DEV sorteiam do mesmo pool de 32 arquivos, então não são plenamente independentes.
4. **Contexto de pico ≤ 24.576 por chamada.** Os gates de 30k a 256k valem para o **acumulado** da sessão. O pico do B_STATIC ficou em ≤ 6,8k. Isso não é evidência de janela de contexto longa.

## Construção que favorece o B_STATIC (revisão adversarial)
5. **WARM lista as definições em ordem**, e isso responde diretamente perguntas ORDER. Verificado por replay: em 33 das 110 perguntas ORDER do B, a resposta só existia no WARM, e o modelo acertou 12 (36 %). Sem esses acertos, o B cairia de 0,812 para ≈ 0,77 por chamada (limite de sensibilidade, não contrafactual rodado).
6. **A recuperação é restrita ao arquivo citado** na pergunta, e o BM25 recebe o identificador exato. Isso é realista para perguntas que nomeiam arquivo, mas otimista para perguntas vagas.
7. **O ledger de fatos casa 100 % do molde do gerador.** O acerto de 1,00 em FACT do B é em grande parte **por construção**. A heurística não foi testada com fatos parafraseados ou implícitos.
8. **O Static foi ajustado conhecendo os tipos de pergunta**: a RSM usou o oráculo de disponibilidade desses mesmos tipos, no pool PILOT.

## Baselines
9. **A_FULL é o comportamento padrão do Ollama**, não "histórico integral visto pelo modelo". Acima de `num_ctx` o runtime guarda 12.290 tokens e, pelo indício (estrito 0/113 e respostas longas), descarta também o system prompt. Isso é inferência: o prompt efetivo não foi registrado. Por isso o A_SAFE foi acrescentado na Emenda 1, como análise secundária e pós-hoc.
10. Não foram testados "janela + ledger" nem "BM25 sem WARM". A vantagem sobre o melhor baseline possível **não está estabelecida**.
11. Cada braço alimenta o próprio histórico com as próprias respostas, inclusive as erradas, o que é realista mas acrescenta variância entre braços.

## Estatística
12. **n = 9 sessões.** A não inferioridade com margem de 0,05 não foi demonstrada, nem contra o A_FULL nem contra o A_SAFE (−0,030, IC95 −0,108 a +0,056). "Não demonstrada" não significa inferioridade. Pela variância observada (DP das diferenças de sessão 0,12), seriam necessárias ≈ 47 sessões (aproximação normal, poder 80 %). O bootstrap percentil com 9 sessões é estreito; o IC t está em `RESULTS_15LH_EXTRA.json`.
13. A média de sessões (0,830 vs 0,818) difere da média por chamada (0,812 vs 0,805). A diferença pareada (+0,014) exclui a chamada com erro do A_FULL; a diferença das médias é +0,012.
14. Os recortes antes e depois do truncamento, por tipo e por idade do fato são **exploratórios**, sem correção de multiplicidade. A composição de tipos muda entre as fases. H2 não estava no protocolo.
15. A RSM é **SIMULATED**: a resposta é o oráculo de disponibilidade, não o acerto. Os modelos de disponibilidade têm ERRO de falta de ajuste (mantido com justificativa), e o ponto do Static foi escolhido empiricamente, o que é desvio registrado. O ponto escolhido está na fronteira inferior de HOT.
16. **OOD não testado.** Nenhum estado do DEV foi OOD (distância máxima ≈ 8 contra limiar 16,2). O limiar veio de só 4 sessões de referência. H4 segue aberta.
17. **Adaptive só em shadow**, com 96 linhas de treino. AUC 0,47 no DEV: sem sinal e nunca promovível.

## Engenharia
18. Defeito D-LH2 (pico cai para a contagem lógica em chamada com erro) ainda está no runtime; a análise o contorna.
19. O pool é lido da árvore de trabalho. Há um snapshot com hashes em `08_DATA/POOL_SNAPSHOT/`, e o replay reconstruiu 288/288 prompts do B com `logical_in` idêntico. Nada deste módulo está versionado no git (pendente de decisão do usuário).
20. Latência é só descritiva: o cache de prefixo do Ollama favorece o A_FULL enquanto não há truncamento. A mediana do B (1,84 s) é maior que a do A_FULL (0,94 s), e a média é menor (1,79 s contra 2,52 s). Não há ganho de tempo a afirmar.
21. Custo monetário: NA (LLM local; sem tabela de preço verificada).
