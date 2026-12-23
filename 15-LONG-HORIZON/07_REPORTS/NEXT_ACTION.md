# Próxima ação

## Decisões que cabem ao responsável (nada disto foi feito)
1. **A/B no Claude Code**: autorizar ou não um orçamento (tokens ou US$, lista de tarefas, margem) em `decisions/15LH_CLAUDE_AB.md`. Sem isso, a validação no Claude Code continua `BLOCKED_EXTERNAL`.
2. **Commit**: nada do 15-LONG-HORIZON foi versionado. Decidir se entra no git; o pool tem snapshot em `08_DATA/POOL_SNAPSHOT/`.
3. **Aceitar ou não a Emenda 1** (A_SAFE pós-hoc) como parte do registro do 15LH.

## Experimento recomendado (15LH-2)
Objetivo: fechar a pergunta de não inferioridade contra o **melhor** baseline e testar a hipótese da fase (H2).
1. **Braço B_HYBRID**: histórico integral enquanto o prompt couber num limiar (por exemplo, 80 % do teto), passando a HOT/WARM/COLD + ledger só acima dele. Isso exige uma versão nova do Static (1.1.0) e um freeze novo.
2. **Comparadores**: A_SAFE (primário), B_STATIC 1.0.1 e janela + ledger.
3. **Ablações do B**, com a mesma trajetória:
   - sem WARM em ordem, para medir quanto do ORDER vem do resumo;
   - recuperação sem filtro de caminho;
   - fatos parafraseados que não casam a regex;
   - perguntas que não nomeiam o arquivo.
4. **Tamanho**: ≥ 47 sessões (DP das diferenças de sessão 0,12, margem 0,05, poder 80 %). Também é preciso um pool maior (≥ 150 arquivos) ou um segundo repositório, para reduzir a dependência entre sessões. Estimativa: ≈ 47 × 4 braços × 32 chamadas ≈ 6.000 chamadas, ≈ 6–8 h locais. Exige tetos novos registrados antes.
5. **OOD**: incluir uma família fora da distribuição (por exemplo arquivos Markdown/JSON, ou outro modelo como `llama3.1:8b`) para que H4 possa ser testada. Recalibrar o limiar com ≥ 10 sessões de referência.
6. **Adaptive**: só promover se um desafiante rodar como braço próprio e passar pelo promotion gate (`adaptive.promotion_gate`).

## Correções de engenharia pendentes (próxima versão do pacote)
- D-LH2: separar `context_tokens_peak` físico e lógico no `SessionLedger`.
- Registrar o prompt efetivo avaliado pelo runtime, ou ao menos um hash dele, quando houver truncamento.
