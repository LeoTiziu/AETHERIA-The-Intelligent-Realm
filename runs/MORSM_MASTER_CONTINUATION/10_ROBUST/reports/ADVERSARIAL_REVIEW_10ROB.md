# 10-ROBUST — Revisão adversarial

- Revisor: agente `academic-q1:reviewer2`, contexto novo, somente leitura, 2026-12-21.
- **Veredito: CONFIRMED_WITH_CAVEAT.**
  - Confirmado: P11 e P11G não são inferiores ao M0 e têm economia grande, em famílias novas e sob ruído benigno.
  - NÃO confirmado como achado: "P11G é o campeão robusto".

## Pontos

| Nível | Ponto | Evidência | Tratamento |
|---|---|---|---|
| MAJOR | Campeão decidido por CVaR com ~2 flips | Diferença de 0,042 × 16 células = 0,667 de perda, cerca de 2 casos de 480. Nos 16 piores, M0 e P11G coincidem (json_tool, logs, git_diff que o M0 também erra). n efetivo da cauda ≈ 5 famílias. Sem IC. | P11 e P11G reportados como empatados em qualidade. P11G é o campeão formal pela regra. P11 fica como alternativa declarada. |
| MAJOR | P11G pós-hoc sem a premissa replicada | git_diff: P11 = M0 = 0,817. mixed: 60/60 casos idênticos. Diferem só em 6 casos de git_diff (3 −1, 3 +1). | Rótulo "variante pós-hoc exploratória; fallback é garantia, não ganho". |
| MAJOR | Ruído benigno | Detecção de tipo inalterada em 0 % dos casos (c1_corpus.py:142). Z − Z0 entre −0,033 e +0,033. | Limitação declarada. A afirmação se restringe a "distrator de log de 25 %". |
| MAJOR | R1 e R4 pouco informativos | 6 de 8 arquétipos com q ≥ 0,98. json_tool e logs entre 0,47 e 0,58 até no M0. 5 famílias por arquétipo. | Limitação declarada. Pendência para o corpus. |
| MINOR | Friedman citado como superioridade; sem Holm | analise_estatistica INFO multiplicidade | Declarado no relatório. |
| MINOR | Bootstrap de q discreto (passos de 1/3) | LCB em grade grossa | Declarado. |
| MINOR | Z3 com sinal negativo em todos os braços | NOISE_MODEL | Declarado como efeito de seed. |
| MINOR | Custo do classificador e do OOD fora da chamada | NÃO VERIFICÁVEL COM O MATERIAL ATUAL | Declarado. |

## Verificado sem problema

- Integridade: gate PASS, 2 400 chamadas, sem lacunas.
- Vazamento: famílias inéditas, sobreposição 0. P11 não foi reajustado.
- Tokens: T = T_in lógico + T_out, com recovery dentro de T_in, sem dupla contagem.
- Unidade: família.
- A regra do campeão foi aplicada como escrita (analysis_10rob.py:116-117).

Não houve item CRITICAL.
