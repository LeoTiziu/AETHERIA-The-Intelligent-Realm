# MORSM-AI — Métodos matemáticos e estatísticos

## Estimandos (unidade: família)

| Estimando | Definição |
|---|---|
| Qualidade | q_f = média por família do acerto exato da linha `ANSWER:` (Y ∈ {0, 1}) |
| Não inferioridade | Δ = q̄(braço) − q̄(M0); H0: Δ ≤ −δ, com δ = 0,05 |
| Economia | s = 1 − ΣT(braço) / ΣT(M0) (razão de somas); T = T_in lógico + T_out; recovery incluído em T_in, sem dupla contagem |

## Inferência

- 08B.2 CONF: interseção–união (C1 p̄ ≥ 0,65, C2 Δ ≥ −0,05, C3 s ≥ 0,20), t por família e α = 0,05.
- 09-MIX a 11-CROSS: bootstrap de famílias (B = 10 000), LCB unilateral com α = 0,01 (Bonferroni sobre os candidatos) no 10-ROBUST e no 11-CROSS. Holm no 09-MIX.
- Robustez: CVaR₀,₁₀ da perda 1 − q por célula família × ruído; enumeração exata do Pareto (E(Q)↑, E(T)↓, Var(Q)↓, CVaR↓, fallback↓); desejabilidade.

## Política P11

Para cada ação a, o modelo prediz p_a (qualidade) e U_a (incerteza), além de d_a e dU_a contra o M0:

a* = argmin T_a sujeito a p_a − λU_a ≥ 0,65 e d_a − λ dU_a ≥ −0,05 (λ = 0).

- Se nenhuma ação for viável: M0.
- Se D²_Mahalanobis > 4,6715: M1.

## Misturas (09-MIX)

- Simplex de 3 componentes (A, R, N), com 10 pontos × β ∈ {0,20; 0,40}.
- Modelos LIN, QUAD e Scheffé especial cúbico, comparados por razão de verossimilhança e por log-loss em validação cruzada.
- O termo z² é inestimável com 2 níveis e foi removido.

## Adaptive

- Drift por PSI, KS e energia.
- Replay em lotes disjuntos por família.
- Gates do §67 com LCB por bootstrap de famílias; erro de calibração ≤ 0,05.

## Analisador

`analise_estatistica.py` (academic-q1), em modo grupos (Friedman com blocos de família) e regressão (R²pred por LOO).
