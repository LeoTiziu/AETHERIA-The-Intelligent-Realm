# Revisão adversarial do 08B.1-S
Revisor: subagente `academic-q1:reviewer2`, com contexto novo e sem a conclusão desejada. É uma revisão por IA, não humana.

**Veredito: CONFIRMED_WITH_CAVEAT.** O estado 08B1S_COMPLETE_P11_RETAINED está correto; nenhum erro inverte a decisão.

## Verificado
- O hash do protocolo precede o código e os resultados.
- P13 = P11 em 192 de 192 decisões na CV.
- O critério c1–c4 está implementado como escrito e foi conferido política a política.
- Sem vazamento (roteador, especialistas, λ, w, OOD e leaf vêm só do treino).
- Suporte de 7 famílias.
- Os números do relatório conferem.

## Achados
| ID | Classe | Achado |
|---|---|---|
| A1 | CORRECTION_REQUIRED | P15 tem ganho de economia na CV (+2,5 p.p., IC 0,3–5,4) e é reprovado só pelo LOAO. O texto dizia que o ganho era só no LOAO. |
| A2 | CONFIRMED_WITH_CAVEAT | w_hier = 0 em 5 de 8 folds: P15 ≈ P10 (97,4 % das mesmas ações). O ganho vem da ausência da guarda, não da especialização. O desenho confunde arquitetura e guarda (exceto em P17 e P18). |
| A3 | CONFIRMED_WITH_CAVEAT | Achado do S1: a unidade no LOAO é o arquétipo (8). S1 − S0 é negativo em 7 de 8 arquétipos, IC por arquétipo [−0,077; −0,005], sinal exato p = 0,086. Depende de json_tool e logs. Holm 0,0025 é por família e superestima a evidência. |
| A4 | CORRECTION_REQUIRED | "Especialistas pioram" deve ser "sem evidência de melhora" (Holm 0,15). S3 ≡ S5 na CV (comparações duplicadas no Holm, o que é conservador). |
| A5 | CONFIRMED_WITH_CAVEAT | Os folds internos do LOAO são por família, não por arquétipo. Os hiperparâmetros são escolhidos sem deslocamento de domínio. |
| A6 | CORRECTION_REQUIRED | O rótulo c2 ("pure") de P16–P18 está agregado. Sem efeito na decisão. |
| A7 | CORRECTION_REQUIRED | p_boot = 2,0 em S3 − S0 no LOAO (S3 ≡ S0) é impossível; o correto é 1,0. O piso de p é 1/B. |
| A8 | CONFIRMED_WITH_CAVEAT | c3 com OR sem ajuste entre cenários. A conclusão é negativa, então isso não tem efeito. |
| A9 | CONFIRMED_WITH_CAVEAT | O nome "LOFO dentro do arquétipo" é impróprio: é LOFO global avaliado por arquétipo. A estabilidade (DP maior do S3 em logs) não foi reportada. |
| A10 | NOT_VERIFIABLE | LOAO de P13 = P11 não recalculado; pipeline herdado não reauditado. |
