# OOD / Mahalanobis (descritivo)

Modo `DESCRIPTIVE_ONLY`, como o §27 pede. Nada no B_HYBRID usa OOD.

- Features por turno (3: contexto ativo no início do turno, tokens do turno, número de passos do agente), referência = os próprios turnos de cada estágio (64 no PILOT curto e 48 no longo; sem agrupar os dois), covariância regularizada (encolhimento 0,2). Resultado em `05_PILOT/PILOT_RESULTS.json` e `PILOT_LONG_RESULTS.json` (`ood_descriptive`).
- **Não há calibração por grupo, nem família fora da distribuição, nem sinal de erro** (a qualidade não varia). Mahalanobis não pode ser tratado como preditor de falha. H8 NÃO TESTADA.
- A variável de escala (`active_context_tokens`) foi mantida; ao contrário do 15LH, não foi removida por colinearidade.
- Próximo passo (se alguém quiser testar H8): reunir turnos de outra família (outro repositório, outra linguagem), calibrar leave-one-task-out e testar contra falhas reais, que só aparecerão com tarefas mais difíceis.
