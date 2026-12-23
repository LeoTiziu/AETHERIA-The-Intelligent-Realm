# Retenção de fatos críticos (DEV; REAL_EXECUTION)

## Teste
Durante a sessão, decisões com valores aleatórios ("Decision: the release branch for this task is rel-4729…") são plantadas, às vezes atualizadas ("Update: … now …"), e cobradas 4 a 16 passos depois ("What is the current release branch?"). São 80 sondas FACT por braço no DEV.

## Duas medidas diferentes
| Braço | `retention_score` (valor presente no prompt **enviado**) | Acerto em FACT (LLM) |
|---|---:|---:|
| A_FULL | 1,00 (*não reflete o que o modelo viu depois do truncamento do runtime*) | 0,89 |
| A_SAFE (Emenda 1) | — (mesma regra de corte; não calculado separadamente) | **1,00** |
| A_WINDOW | 0,40 | 0,33 |
| **B_STATIC** | **1,00** | **1,00** |

## Por idade do fato (figura `retention_vs_fact_age`)
O acerto em FACT do A_FULL cai de 1,00 (até 6 passos) para 0,45 (mais de 16 passos). Todas as sondas com idade acima de 16 caem em chamadas truncadas pelo runtime, então essa queda se confunde com o truncamento e com a perda da instrução. O A_WINDOW perde tudo depois de 6 passos. O B fica em 1,00 em todas as idades.

## Interpretação e limites
- O ledger fixa no prompt todo fato detectado e garante disponibilidade de 1,0 com custo pequeno (`facts_tokens` médio de 168 tokens por chamada, máximo de 497).
- **Por construção**, a regex do ledger casa 100 % do molde do gerador. Com fatos parafraseados ou implícitos, a detecção não foi medida.
- O A_SAFE também acertou 100 %: nas sessões de até 48 passos, as decisões ainda cabiam numa janela de 24k. O ganho do ledger sobre um histórico integral bem cortado só deve aparecer em sessões maiores que a janela, e isso **não foi testado**.
- Checkpoints: 45 gravados no DEV; a restauração conferida por `state_hash` deu 9/9 OK. Nenhuma perda de fato não detectada.
