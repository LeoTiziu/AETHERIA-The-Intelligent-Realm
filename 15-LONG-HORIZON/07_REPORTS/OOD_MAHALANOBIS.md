# OOD — Mahalanobis do estado da sessão

## Método (`morsm_ai/long_horizon/ood.py`, freeze 1.0.1)
- Referência: 96 estados do B_STATIC no PILOT (4 sessões × 24 passos), com 13 features observáveis em tempo de execução.
- Limpeza:
  - colunas constantes descartadas;
  - padronização pela média e pelo desvio da referência;
  - colinearidade |r| > 0,95 removida, o que eliminou `session_tokens_cumulative`, `n_events` e `files_read` (redundantes com `step`);
  - 10 features restantes;
  - covariância Ledoit–Wolf.
- Limiar empírico: quantil 0,99 das distâncias **leave-one-session-out** (cada sessão pontuada por um modelo ajustado sem ela). Resultado: **D = 16,16**, na escala de D, não de D².
- Regra congelada: D > limiar leva a CONSERVATIVE (orçamento grande, sem economia agressiva).

## Resultado (DEV, REAL_EXECUTION)
| Medida | Valor |
|---|---|
| Chamadas B_STATIC sinalizadas OOD | **0 de 288** |
| Modo CONSERVATIVE acionado | 0 vezes (todas as chamadas em `balanced`) |
| Faixa das distâncias no DEV | centros dos quintis de 1,9 a 6,3; todas abaixo do limiar |
| Relação distância × erro | não monotônica (erro por quintil: 0,15; 0,33; 0,17; 0,11; 0,17), figura `ood_distance_vs_error` |

## Interpretação
- O DEV usou o mesmo gerador de sessões do PILOT (pool de arquivos disjunto, mesma família de tarefa). Mesmo com sessões de 48 passos, o dobro das do PILOT, os estados ficaram dentro da distribuição. Isso ocorre porque as features de escala foram descartadas por colinearidade e `step` sozinho não basta para afastar o ponto.
- Com só 4 sessões de referência, o limiar leave-one-session-out é largo (16,2). A trava praticamente não tem como disparar dentro desta família de tarefas.
- **H4 (OOD reduz falhas de políticas agressivas fora da distribuição) não foi testada**: não houve estado OOD no DEV. Testar exige sessões de outra família (outro tipo de arquivo, outra tarefa, outro modelo) e mais sessões de referência.
- No Static P11 por chamada, ao contrário, o mesmo tipo de trava deu 100 % de OOD em saídas reais de ferramentas (9k a 31k tokens; auditoria L2). Com uma referência pequena e homogênea, o Mahalanobis tende a aceitar tudo dentro da família e a recusar tudo fora dela.
