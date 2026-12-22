# Report for ChatGPT — MORSM-AI 09-MIX

**Pergunta.** Que composição do orçamento de contexto (estrutura A, relevância R, vizinhança N), com β ∈ {0,20; 0,40}, mantém a qualidade e reduz os tokens?

**Desenho.** Simplex-centróide aumentado (10 pontos) × 2 β, mais M0, M1 e a âncora 08B, em 32 famílias novas (DEV): 2 208 chamadas ao qwen2.5-coder:7b local.

**Resultados.**
- 4 braços passam a triagem por LCB95 contra o M0 (margem 0,05, economia ≥ 0,20).
- O melhor de economia é o MX_b20_AX_N: q 0,823 contra 0,802, economia 0,78.
- Com Holm em 20 braços, a não inferioridade não é significativa. O winner's curse foi demonstrado por permutação e por split-half.
- Os extremos puros falham (q ≈ 0,44). A sinergia R×N é o padrão.
- Os modelos de Scheffé não preveem fora da amostra.

**Perguntas ao revisor.**
1. Composição realizada ou nominal como regressor?
2. Como fixar a exclusão de sementes na vizinhança pura sem invalidar o DOE?
3. O 10-ROBUST deve testar só 2 desafiantes, para preservar o poder?
