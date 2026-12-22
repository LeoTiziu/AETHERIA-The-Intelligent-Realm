# Revisão científica — 08B.2 CONF

Revisão do autor-orquestrador, complementar à adversarial independente (CONFIRMED_WITH_CAVEAT).

| Critério | Avaliação |
|---|---|
| Pré-registro | SAP, valores críticos, corpus e decisão do 08B.1-S congelados antes da 1ª chamada (freeze 6d2ab9b8…). O freeze anterior foi invalidado antes de qualquer chamada e está preservado. |
| Integridade | Gate técnico 11/11. 3 072/3 072 chamadas, sem abandono, ordem igual ao plano, T_in igual ao `prompt_eval_count` do runtime. |
| Vazamento | Corpus novo, 0 sobreposições, oculto lido só após `COLLECTION_CLOSED`, P11 sem reajuste. |
| Estatística | IUT com críticos simulados na fronteira. Analisador obrigatório: exit 0 nos dois relatórios. Unidade: família. |
| Validade de construto | Avaliadores determinísticos herdados do 08B, sem revalidação aqui. |
| Validade externa | Baixa: gerador sintético único, um LLM, um prompt, uma réplica por caso. |
| Heterogeneidade | Dano relevante em git_diff e mixed, não previsto pelo modelo nem pelo OOD. Isso impede a promoção. |

**Conclusão.** O estado 08B2_CONF_PASS é legítimo como não inferioridade agregada no escopo do corpus balanceado. A política troca cerca de 2,5 pp de acerto por cerca de 52 % menos tokens. A promoção a produção não está autorizada.

**Recomendações para os passos seguintes:**
- tratar git_diff e mixed como estratos com critério próprio pré-registrado;
- recalibrar o topo da escala de probabilidade;
- testar a transferência para outro LLM local no 11-CROSS-LLM.
