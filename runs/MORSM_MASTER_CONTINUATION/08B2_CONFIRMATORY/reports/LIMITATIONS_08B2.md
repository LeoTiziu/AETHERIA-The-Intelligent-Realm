# Limitações — 08B.2 CONF

1. **Escopo sintético.** As famílias vêm do gerador do projeto, nos 8 arquétipos. O CONF-OOD (arquétipos novos) não foi executado, porque não há gerador independente. O resultado não se generaliza a contextos reais.
2. **Um único LLM**, qwen2.5-coder:7b no Ollama local, em decodificação determinística. A transferência para outros modelos fica para o 11-CROSS-LLM.
3. **Não inferioridade com perda real.** A perda é de 2,5 pp (Wilcoxon p < 0,001). A margem δ = 0,05 é uma escolha pré-registrada, não um limiar de irrelevância validado com usuários.
4. **Heterogeneidade.** Os danos em git_diff (−12,5 pp) e mixed (−10,4 pp) e o Δ da camada SMALL (−5,1 pp) são análises secundárias, sem poder próprio e sem correção de multiplicidade. Excluir esses arquétipos seria uma política nova, que exige confirmação nova.
5. **Teto da tarefa.** json_tool e logs têm qualidade de cerca de 0,44 já com o M0. O limite ali é a tarefa ou o modelo, e a P11 não piora nem melhora.
6. **Calibração.** A política é superconfiante no bin acima de 0,95 (previsto 0,994, observado 0,955). Isso afeta a regra LCB, que tende a aceitar compressões agressivas demais.
7. **Valores-p nominais.** Com inferência determinística, a variabilidade vem do sorteio das famílias e não de réplicas do modelo.
8. **Freeze invalidado.** O freeze 122b6968… foi invalidado por um bug de caminho antes de qualquer chamada e está preservado. O freeze válido é o 6d2ab9b8….
9. **Avaliadores.** São os do 08B, determinísticos e sem execução de código. A validade de construto deles para "utilidade" vem dos passos anteriores e não foi revalidada aqui.
