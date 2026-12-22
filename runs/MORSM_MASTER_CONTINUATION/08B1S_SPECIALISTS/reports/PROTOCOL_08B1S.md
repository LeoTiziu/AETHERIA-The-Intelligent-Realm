# Protocolo do 08B.1-S: especialistas e Mixture-of-Experts (pré-especificado; offline; 0 chamadas)

- **Dados.** Os mesmos do 08B.1 e do 08B.1-R (64 famílias, 192 casos, 11 ações). As linhas de ajuste são todas as ações, com a réplica 1 fora do ajuste.
- **Validação.**
  - CV externa de família (8 folds do 08B.1);
  - LOAO (8 arquétipos);
  - LOFO dentro do arquétipo, só para S0 e S3: 64 folds, família a família;
  - tuning e λ escolhidos em CV interna;
  - bootstrap de famílias com B = 2000 e seed 20280201.

## Modelos de qualidade (todos action-conditional, p(Y | z, a), Extra Trees com 200 árvores, max_features "sqrt", random_state 0)

| Modelo | Definição |
|---|---|
| S0 | Global com KIND, idêntico ao modelo do P11; S2 é o mesmo modelo |
| S1 | Global sem kind_* |
| S3 | Um especialista por arquétipo, treinado só com o próprio domínio. Usa o roteador hard. |
| S4 | Hierárquico: p = w·p_esp + (1 − w)·p_global. w ∈ {0; 0,25; 0,5; 0,75; 1} é único, escolhido por log-loss interno. |
| S5 | MoE hard: roteador argmax → especialista |
| S6 | MoE soft: Σ_k π_k(z)·p_k |
| S7 | S5 ou S6, a que tiver menor log-loss interno, com guarda Mahalanobis (usado em P17 e P18) |

- **Roteador.** ExtraTreesClassifier multiclasse (200 árvores, random_state 0) sobre F1 completo (inclui kind_*, que é pré-chamada), treinado só com os arquétipos do treino. No LOAO, o arquétipo excluído não tem especialista e é roteado aos especialistas existentes.
- **Incerteza U.** Dispersão entre árvores, alinhadas por índice: no MoE soft e no hierárquico, pela combinação por árvore.
- **Tuning.** min_samples_leaf ∈ {5, 20}, escolhido por CV interna. No global vale para todas as linhas; nos especialistas, um único leaf para todos.

## Suporte amostral
- SPECIALIST_SAMPLE_SUPPORT = número de famílias por arquétipo no treino, que é 7 na CV.
- Se < 20 famílias por especialista: PURE_SPECIALIST_PROMOTION = FALSE. S3 e S5 puros não podem ser campeões, só S4, S6 ou S7.
- Estabilidade: DP, entre 20 bootstraps de famílias do treino (fold 0), da previsão média por ação.

## Políticas
P13–P18 usam a mesma regra do P10/P11 do 08B.1-R: LCB_p ≥ 0,65 e LCB_Δ ≥ −0,05 com λ da CV interna; ação de menor T exato; sem ação factível, M0.

| Política | Modelo e guarda |
|---|---|
| P13 | S0 com OOD → M1. Controle: deve reproduzir o P11. |
| P14 | S3, sem guarda |
| P15 | S4, sem guarda |
| P16 | MoE (S5 ou S6), sem guarda |
| P17 | MoE com OOD → M1 |
| P18 | MoE com zonas A/B/C (A → MoE, B → M1, C → M0), limiares do treino como no P12 |

## Critério de decisão (pré-especificado)
Uma alternativa A, entre P14 e P18, substitui o P11 (P13) somente se atender a todos os itens:
1. Elegível pelos critérios c1–c6 do 08B.1-R (qualidade ≥ 0,65; limite inferior do IC95 de Δ contra M0 ≥ −0,05; economia ≥ 0,20 com limite inferior ≥ 0,15; sem ARCHETYPE_HARM; no LOAO, Δ ≥ −0,05 e sem dano).
2. Respeitar a regra de suporte amostral.
3. Ser melhor que o P11 de forma convincente: IC95 pareado por bootstrap de famílias de (economia_A − economia_P11) > 0, na CV OU no LOAO.
4. Limite inferior do IC95 pareado de (qualidade_A − qualidade_P11) ≥ −0,02, nos dois cenários.

Se mais de uma passar, fica a de maior limite inferior de ganho de economia; depois, a mais simples. Se nenhuma passar: 08B1S_COMPLETE_P11_RETAINED.
