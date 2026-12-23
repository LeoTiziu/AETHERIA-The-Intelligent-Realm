# Resumo executivo — 16 Claude Real Horizon

**Status: PARTIAL.**

- **O que funcionou:** o MORSM-AI rodou de verdade sobre o Claude Code 2.1.356 (`claude-sonnet-5-6`), em 12 tarefas reais pareadas (24 braços, 30,8 M tokens do provedor, ≈ US$ 12,6 a preço de tabela). Há chamadas reais com **contexto ativo de até 171k** (nativo) e 152k (híbrido).
- **Tokens:** nos **3 pares** em que o B_HYBRID trocou de sessão, ele usou **0,56** dos tokens do provedor do nativo (0,42–0,74). A redução está toda no `cache_read`. `fresh_input` e `output` não mudaram, e o `cache_creation` subiu 6 %.
- **Custo:** a primeira análise dizia 0,44 do custo do nativo. **Estava errada** (custo somado em duplicidade, achado pela revisão independente). Corrigido: **0,90** nos tratados, igual ao que os pares sem tratamento já variam por acaso (0,93 ± 0,10). **Economia de custo não demonstrada.**
- **Qualidade:** idêntica nos 12 pares, e saturada. **Não inferioridade não demonstrada.** Com 3 pares tratados e 0 discordâncias, o limite superior da taxa discordante é de 63 %.
- **Cuidado com a leitura:** o efeito é o de *resetar o contexto*, e o desenho das tarefas favorece o reset (o handoff reenvia as restrições; as tarefas dos turnos finais quase não dependem do que foi lido antes). O baseline nunca compactou, e não há braço com `/clear` nem `/compact`.
- **Não testados ou sem sinal:** transição FULL × tiering, retenção entre braços (teto), retrabalho, OOD, Adaptive (nenhuma falha para aprender).
- **Fase confirmatória: NOT_EXECUTED.** Pedia ≈ 40 a 157 pares de tarefas novas e mais difíceis, ou seja, centenas de milhões de tokens: dias de execução em janelas de 5 horas.
- **B_HYBRID 1.0.0 congelado** (limiares 30k/60k/100k de conversa, sem ajuste). 15 testes passando.
- **Próximo passo recomendado:** versão 1.0.1 do runtime (corrigir D-CRH1/2) e novo piloto com tarefas cujo desfecho dependa do passado da conversa e com comparadores `/clear` e `/compact`, antes de gastar cota em confirmação.
