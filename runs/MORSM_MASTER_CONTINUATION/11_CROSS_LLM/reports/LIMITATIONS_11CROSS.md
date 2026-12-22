# 11-CROSS-LLM — Limitações
1. A decisão da P11 é calculada no qwen (template e features) e reaplicada. O llama não influencia a decisão. Não se testa transferência de aprendizado.
2. Não há baseline ingênuo de mesma economia (corte aleatório ou truncamento). Não se sabe quanto do Δ ≈ 0 vem da P11 e quanto da tolerância da tarefa a cortes.
3. Os casos e prompts são os do 10-ROBUST Z0, onde os braços foram escolhidos. Não há generalização entre dados.
4. A folga é de ~1 caso de 120 no LCB99 da P11 no llama. Resposta discreta, bootstrap de percentil com 40 famílias.
5. Os rótulos MODEL_SPECIFIC e UNRESOLVED vêm de regra pontual, sem teste de interação significativo.
6. Perfil misto GPU/CPU (0,838) e num_ctx 16 384 no llama, contra 100 % GPU e 24 576 no qwen. As latências não são comparáveis.
7. São dois modelos de 7–8B com Q4_K_M. Nada se afirma para modelos maiores ou proprietários.
8. Multiplicidade sem correção entre braços, modelos e critérios.
