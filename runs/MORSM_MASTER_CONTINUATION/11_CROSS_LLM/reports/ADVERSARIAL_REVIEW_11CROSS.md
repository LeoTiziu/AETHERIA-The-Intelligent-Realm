# 11-CROSS-LLM — Revisão adversarial
- Revisor: `academic-q1:reviewer2`, contexto novo, 2026-12-21.
- **Veredito: CONFIRMED_WITH_CAVEAT.**
- Item CRITICAL: nenhum.

**MAJOR:**
1. A transferência é quase tautológica. A decisão e a economia são idênticas por construção. O M0 do llama é mais fraco (0,80), e falta um baseline ingênuo de mesma economia.
2. O pass é apertado: LCB99 do Δ da P11 no llama = −0,042, ~1 caso de folga. git_diff dá −0,067 nos dois modelos, sem critério por arquétipo.
3. Reuso dos casos Z0 do 10-ROBUST, onde os braços foram selecionados: o lado qwen é pós-seleção.
4. MODEL_SPECIFIC e UNRESOLVED não têm base inferencial (IC da interação inclui 0; LCBs do MX_b20 falham nos dois modelos).

**MINOR:**
5. A Emenda 1 é legítima: veio antes dos dados, com perfil fixo e comparador interno ao llama. Ficam declarados o num_ctx diferente e a possível diferença de bits com offload.
6. Não há TOKENIZER_SPECIFIC, mas o orçamento segue o template do qwen.
7. Escopo: dois modelos de 7–8B.
8. Multiplicidade: 5 × 2 × 2 sem correção. Um único UNIVERSAL basta para o PASS.

**Tratamento:** tudo isso está incorporado ao relatório e às limitações. A conclusão foi reescrita como "não inferioridade de uma decisão fixa em dois modelos, sobre casos reutilizados".

**Não verificado pelo revisor:** os scripts de execução e de análise (não abertos) e o recálculo.
