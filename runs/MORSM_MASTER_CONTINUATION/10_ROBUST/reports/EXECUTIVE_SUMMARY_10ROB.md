# 10-ROBUST — Resumo executivo

- **Estado: `10ROBUST_PASS`, com ressalvas.** 2 560 chamadas, sendo 160 do PILOT e 2 400 do DEV, num total de 13,63 M tokens. Gates técnicos PASS.
- **Aprovados em R1–R4** (α = 0,01, 40 famílias novas, 4 condições de ruído):
  - P11: economia de 53,4 % (LCB99 42,2 %), Δ = +0,002;
  - P11G: economia de 37,5 % (LCB99 24,4 %), Δ = +0,002.
- **Reprovados:**
  - MX_b20_AX_N, em json_tool (−0,25) e na não inferioridade;
  - MX_b40_E_RN, na não inferioridade;
  - M1, na economia e na não inferioridade.
- **Campeão pela regra (menor CVaR10): P11G.** A diferença para o P11 vem de ~2 casos. Os dois estão empatados em qualidade, e o P11 economiza mais.
  - O P11G é uma variante pós-hoc cujo motivo (dano em git_diff) não se repetiu aqui.
  - No Static, P11 fica como alternativa declarada.
- **Efeito do ruído:** todos os efeitos são pequenos (|Z − Z0| ≤ 0,033). O ruído testado não mexe no roteamento.
- **Estatística:** Friedman p = 0,563. Analisador sem problemas, exit 0.
- Nenhuma promoção a produção. Próximo passo: 11-CROSS-LLM.
