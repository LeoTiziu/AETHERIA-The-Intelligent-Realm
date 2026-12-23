# Adaptive / ExtraTrees — SHADOW

Estado: `SHADOW_NOT_TRAINED`. Nenhum modelo foi treinado, nenhum prompt foi alterado, e o B_HYBRID não usa Adaptive.

- Dados rotulados: 112 turnos de 12 tarefas, praticamente **todos com sucesso** (a única falha é o critério literal do P11, nos dois braços). Não há alvo para aprender nem validação agrupada possível.
- A AUC do ExtraTrees do 15LH (Qwen, 0,47 no DEV) **não** é justificativa para Claude, e não foi usada.
- Os dados reais do Claude (`05_PILOT/*_CALLS.csv`, `*_TURNS.csv`) ficam registrados para treino futuro, quando existirem falhas.
- H9 NÃO TESTADA. Condição para sair do shadow: dados suficientes, validação agrupada por tarefa, calibração, desafiante rodando como braço próprio e promotion gate.
