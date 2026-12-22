# 14-CONF — Revisão adversarial

- Revisor: `academic-q1:reviewer2`, contexto novo, 2026-12-21.
- **Veredito: CONFIRMED_WITH_CAVEAT.**
- Nenhum ponto CRITICAL.

## MAJOR

1. O ganho da P11G sobre a P11 é construtivo. Só git_diff e mixed contribuem (somas de Δq por família +1,0 e +0,83). Sem esses dois arquétipos, Δq ≈ 0,007–0,009.
2. A P11 passa tudo e é 14,8 pp mais econômica. O rótulo CONFIRMED não diz que a P11G tem melhor custo-benefício.
3. A P11G foi desenhada post hoc sobre o 08B.2, então o ganho era esperado.

## MINOR

- Determinismo de 0,994: o viés possível é de no máximo 1 caso.
- A derivação reduz a variância de Δ.
- A calibração da P11G usa p_pred_M0 nos casos trocados, sem validação.
- E14 é benigno.
- O desempate secundário não tem correção nem limiar de relevância; o LCB de 0,0039 é pequeno.
- C4 usa estimativa pontual, e o IC de code toca −0,10.
- Exploratório: o dano da P11 concentra-se em SMALL.

## Tratamento

Tudo foi incorporado ao relatório. O champion não foi trocado.