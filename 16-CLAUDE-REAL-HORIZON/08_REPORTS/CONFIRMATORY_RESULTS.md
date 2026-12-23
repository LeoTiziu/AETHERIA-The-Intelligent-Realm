# Fase confirmatória — NOT_EXECUTED

**Status: NOT_EXECUTED (limite de orçamento e de poder; sem resultado fabricado).**

Motivos:
1. **A qualidade saturou.** Nas 12 tarefas os dois braços acertaram tudo, exceto um critério de cobertura literal que atingiu os dois braços igualmente. Com 0 pares discordantes, o PILOT só limita a taxa discordante a ≤ 22 % (95 %, exato). O n para provar não inferioridade com δ = 0,10 e poder de 80 % vai de ≈ 40 (taxa discordante 5 %) a ≈ 173 pares (taxa 22 %): ver `01_PROTOCOL/POWER_ANALYSIS_CLAUDE.md`.
2. **Cota e tempo, mais que dinheiro.** Corrigido o custo (D-CRH1), um par longo custa em média ≈ US$ 1,7 a preço de tabela (40 pares ≈ US$ 70; 173 pares ≈ US$ 290), mas consome ≈ 4 M tokens do provedor por par (160 M a 700 M no total). A janela de 5 horas da assinatura já foi atingida uma vez, com ≈ 9 M tokens do PILOT somados ao uso da conversa principal. Isso transforma a confirmação em dias de execução em fila, com retomadas, e não em uma única rodada.
3. **Tarefas novas.** A confirmação exige tarefas **não usadas** para calibrar, e hoje só existem 12. Tarefas mais difíceis, onde a qualidade varie, precisam ser construídas e ter o gabarito congelado antes.

O B_HYBRID 1.0.0 está congelado (`10_MODELS/HYBRID_FROZEN.json`) e pronto para essa fase, sem mudança de limiares. A decisão de investir nela é do responsável.
