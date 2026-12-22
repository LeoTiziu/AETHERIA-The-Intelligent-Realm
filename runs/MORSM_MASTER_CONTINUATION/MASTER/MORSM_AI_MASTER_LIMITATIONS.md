# MORSM-AI — Limitações consolidadas

1. **Corpus sintético.** As famílias são geradas (8 arquétipos) e o desfecho é o acerto exato de uma linha. Não há validação em tarefas reais de agentes.
2. **Modelos.** Dois modelos locais de 7–8B, ambos Q4_K_M. Nada sobre modelos maiores ou proprietários.
3. **Só o 08B.2 é confirmatório.** 09-MIX, 10-ROBUST e 11-CROSS são DEV, sem reserva confirmatória nova. A CONF_CASCADE segue em quarentena.
4. **Ruído estreito** no 10-ROBUST: não perturba roteamento nem OOD.
5. **Campeão robusto frágil.** A escolha P11G contra P11 se decide por ~2 casos.
6. **Transferência entre LLMs** limitada a decisão fixa, casos reutilizados e folga de ~1 caso.
7. **ARCHETYPE_HARM.** No 08B.2 ficou descritivo (git_diff −12,5 pp) e não se repetiu no 10-ROBUST. É instável.
8. **Calibração.** O bin superior é sobreconfiante (0,994 contra 0,955 no 08B.2). O challenger adaptativo falhou na calibração.
9. **Arquétipos fracos.** json_tool e logs ficam abaixo de 0,65 até no M0.
10. **Perfil misto GPU/CPU no llama** (Emenda 1 do 11-CROSS).
11. **Decisões registradas.** `decisions/MORSM_MASTER_CONTINUATION.md` recebeu notas técnicas, então o SHA difere dos manifestos antigos (o bloco literal não mudou).
12. **Errata do 08B.2.** S = 5000 em vez de 20000 no C3 (E1, menor).
13. **Nenhum commit.** O estado só existe na árvore de trabalho local.
