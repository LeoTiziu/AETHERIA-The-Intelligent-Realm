# Região de transição FULL × tiering

**Conclusão: o ponto de transição NÃO é estimável com este PILOT.** Os limiares do B_HYBRID 1.0.0 (30k, 60k e 100k de contexto de conversa) foram congelados **sem ajuste**.

## Por que não dá para estimar
1. **Qualidade sem variação.** A transição ótima seria o ponto em que manter o contexto integral deixa de ser melhor em qualidade. Como os dois braços acertam tudo, não existe curva de qualidade contra o contexto.
2. **Só 3 trocas de sessão** (P09 em 118k de conversa, zona PRESSURE; P11 em 67k e P12 em 61k, zona SELECTIVE). Todas ocorreram em contextos grandes. Não há troca em contexto pequeno ou médio, então não existe contraste de posição.
3. **A política só age entre turnos.** O contexto de conversa antes da troca (118k, 67k, 61k) é o que o turno anterior deixou. Se o limiar fosse mais baixo, a troca seria antes, mas o turno gigante (ler módulos inteiros) cresce de qualquer forma.

## O que os dados mostram (descritivo)
| Fato | Evidência |
|---|---|
| Depois da troca, o contexto de conversa cai de 118k, 67k e 61k para 15k, 12k e 11k | `05_PILOT/PILOT_LONG_TURNS.csv` |
| No P10, sem troca, o B ficou em ≤ 38,6k de conversa (zona FULL/PREPARE) e custou 0,91 do A, **dentro do ruído A/A** | `PAIR_TABLES.md` |
| O A fez 54 chamadas com contexto ativo ≥ 100k e o B fez 9, todas no turno que lê os módulos | `ACTIVE_CONTEXT_RESULTS.md` |
| Por faixa de contexto, o `cache_read` médio por chamada é praticamente igual nos dois braços (38–39k, 57–59k, 75k, 130k) | idem |

Ou seja, **as diferenças de uso aparecem porque o B evita ficar relendo 100k+ por 3 a 4 turnos seguintes**, e não porque cada chamada seja mais barata.

## H3 e H4
- **H3 (a vantagem cresce com o contexto):** **sem suporte**. Nos 3 pares tratados a razão de tokens não segue o contexto máximo do A (P09, 171k: 0,60; P11, 146k: 0,42; P12, 113k: 0,74), e com 3 pontos não há teste possível.
- **H4 (FULL preferível em contexto pequeno):** não testada. Nos pares curtos o B se manteve em FULL por construção e não é possível separar "FULL melhor" de "indiferente".

## Para estimar a transição
Seria preciso: tarefas em que a qualidade varie com o contexto, vários limiares (ex.: 20k, 40k, 80k) como fatores de um DOE e, por isso, medidas repetidas por tarefa. Isso só vale a pena depois que existir qualidade com variância.
