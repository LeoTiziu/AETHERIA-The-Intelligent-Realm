# 13-ADAPTIVE — Revisão científica e adversarial (interna)

**Achado.** O mecanismo funciona: detecta drift, treina um challenger sem tocar no Static, valida em famílias separadas, aplica os gates e decide. A rejeição veio de um gate pré-definido (calibração), não de uma escolha ad hoc.

**Pontos adversariais**, verificados por leitura do script e dos registros:
- **Sem vazamento entre treino e validação:** os lotes são disjuntos por família.
- **Sem seleção por oráculo:** o challenger tem hiperparâmetros fixos, iguais aos do champion.
- **Champion intocado:** a promoção forçada existe só no registro de teste. O registro principal mostra champion_v1 = CHAMPION e challenger_v2 = REJECTED.
- **Fragilidade:** o replay não mede a qualidade das ações inéditas do challenger. A equivalência observada (Friedman p = 1) diz que, onde foi possível medir, champion e challenger não diferem. Não diz que o challenger seria igual em produção.
- **Revisão independente:** não foi feita por subagente neste passo, porque não há conclusão científica nova (o passo é de engenharia de ciclo com resultado negativo). Isso está declarado.

**Veredito interno:** CONFIRMED_WITH_CAVEAT (mecanismo demonstrado; nenhum ganho adaptativo demonstrado).
