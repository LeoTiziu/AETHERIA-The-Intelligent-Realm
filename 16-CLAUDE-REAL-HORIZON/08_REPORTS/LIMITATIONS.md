# Limitações (16CRH, PILOT de 12 pares)

## Delineamento
1. **Exploratório.** Não é a fase confirmatória. Só **3 dos 12 pares receberam o tratamento** (troca de sessão: P09, P11, P12). Os outros 9 são A/A (B ≡ A) e servem só como estimativa do ruído entre execuções. Uma execução por braço e por tarefa.
2. **Emenda 2 pós-hoc.** As tarefas longas foram criadas depois de ver que o PILOT curto saturou e que o B nunca trocava de sessão. Os limiares não foram ajustados, mas a decisão de incluir esse tipo de tarefa não foi cega ao desfecho.
3. **As tarefas favorecem o reset.** O turno 2 carrega documentação grande e os turnos 3–6 quase não dependem dela. O handoff reenvia todos os pedidos e restrições na íntegra e inclui os testes recém-executados. Perda de decisões ou raciocínio que exista só na conversa **não foi testada**.
4. **Qualidade saturada.** Os dois braços acertam quase tudo, e todas as diferenças são nulas. Sem variância não há poder estimável nem região de transição. O critério `S2_doc` (nome literal) falhou nos dois braços do P11; mantido como pré-registrado.
5. **Tarefas sintéticas**: bugs injetados em 4 bibliotecas públicas (packaging, tabulate, python-dateutil, pyparsing) e PyYAML. O modelo pode conhecê-las.
6. **Um modelo (`claude-sonnet-5-6`), uma versão do Claude Code (2.1.356), uma máquina, janela de 1 M.** O baseline nativo **nunca compactou** (0 compactações), e não há braço com `/clear` nem com `/compact`. A conclusão vale apenas contra "sessão contínua sem `/clear` nem `/compact`".
7. **Ambiente limpo** (sem proxy, sem hooks, sem MCPs, sem o CLAUDE.md global do usuário), diferente do uso diário do responsável (que passa pelo caveman-proxy e por um modelo dinâmico).
8. **A política age só entre turnos** do usuário. Um turno que lê módulos enormes chega a 150k mesmo no B.

## Medidas
9. **Custo = preço de tabela** informado pelo Claude Code. A conta é de assinatura; **não é cobrança**.
10. **Tokens do provedor** somam, sem peso, sobretudo `cache_read` (≈ 95 %), o item mais barato. Por isso a razão de tokens (0,56 nos tratados) é bem menor que a de custo (0,90).
11. **F1 (contexto ativo)** é derivada e não oficial; validada por reuso de prefixo (100 %).
12. **Retrabalho:** classificação automática por hash do resultado; tokens estimados (caracteres ÷ 4); amostra manual de validação (§25) **não feita**.
13. **Erros de ferramenta** nos longos: 17 (A) e 31 (B), todos negações de permissão não interativas; 16 do B no P09 após a troca de sessão. A causa do padrão `cd "<caminho>"` não foi verificada.
14. **Ordem e cache de 1 h do servidor:** a ordem foi contrabalançada nos curtos, mas, nos longos, os dois pares de maior economia (P09, P11) foram A→B; e o P05 B foi repetido horas depois (Emenda 1). O efeito de cache entre braços **não é verificável**.

## Estatística
15. Com 3 pares tratados, qualquer IC é só descritivo. Com 0 discordâncias em 3 pares, o limite superior (95 %, exato) da taxa discordante é 63 %. Os testes de Wilcoxon e t agrupados foram **retirados** (misturavam A/A com tratados e usavam o custo inflado; ver `07_ANALYSIS/superseded_pooled_tests/`).
16. O poder foi calculado sobre `task_success` binário, e o protocolo fixara a margem em `quality_score`: mudança declarada. A taxa discordante usada é cenário, não observação.

## Engenharia
17. **D-CRH1** (custo acumulado somado a cada turno): o runtime congelado ainda tem o defeito; a análise corrige. **D-CRH2** (`final.diff` sem arquivos novos): corrigido por script posterior.
18. OOD só descritivo. Adaptive só em shadow e **não treinado**. RSM adiada. H3, H4, H5, H6, H8 e H9 **não foram testadas** ou ficaram sem sinal.
19. Nada deste módulo está versionado no git.
