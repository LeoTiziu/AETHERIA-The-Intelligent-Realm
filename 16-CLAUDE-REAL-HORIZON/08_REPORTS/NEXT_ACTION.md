# Próxima ação

## Decisões que cabem ao responsável (nada disto foi feito)
1. **Investir ou não na fase confirmatória.** O que ela exige está em `CONFIRMATORY_RESULTS.md` e em `01_PROTOCOL/POWER_ANALYSIS_CLAUDE.md`: tarefas novas e mais difíceis, mais pares e muitas janelas de 5 horas da assinatura.
2. **Aceitar as Emendas 1 e 2** do PILOT (interrupção por cota; tarefas longas pós-hoc).
3. **Commit** (nada do 16CRH foi versionado; sem push).

## O que eu faria antes de gastar cota na confirmação
1. **Versão 1.0.1 do runtime** (nova versão, mantendo a 1.0.0 reprodutível):
   - corrigir D-CRH1, usando incrementos de custo por sessão;
   - copiar os arquivos novos no fim de cada braço (D-CRH2);
   - registrar o `cwd` e as permissões do Bash no handoff, para reduzir as negações `cd "<caminho>"`.
2. **Tarefas em que a qualidade varie e dependam do passado da conversa:**
   - decisões tomadas no turno 3 que o turno 7 precisa respeitar, ditas **só** em conversa (sem estar no repositório);
   - restrições longas ou parafraseadas;
   - ao menos metade das tarefas com o contexto crescendo **entre** turnos, e não só dentro de um turno.
   Gabaritos congelados antes.
3. **Comparadores adicionais:** Claude Code com `/clear` + resumo escrito pelo próprio usuário, e com `/compact`. Sem eles, a economia do B só se compara a uma sessão que cresce sem limite.
4. **Mecanismo dentro do turno** (opcional): hook PreCompact/PostToolUse para checkpoint antes de ler módulos grandes. Exige instalar hooks fora do projeto, o que não foi feito.
5. **DOE para os limiares** (RSM) só depois de haver qualidade com variância: fatores `full_below` e `selective_until`, com medidas repetidas por tarefa.
6. **Poder:** recalcular com os pares tratados do novo piloto; o `p_d` observado é que dita o n.

## Não fazer
- Treinar Adaptive ou usar Mahalanobis como preditor com os dados atuais (todos com sucesso).
- Usar a AUC do ExtraTrees do 15LH (Qwen) para decidir qualquer coisa no Claude.
