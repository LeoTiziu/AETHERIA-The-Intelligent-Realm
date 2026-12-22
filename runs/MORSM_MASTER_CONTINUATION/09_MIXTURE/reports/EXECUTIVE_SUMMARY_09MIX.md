# Sumário executivo — 09-MIX

- **Execução:** 2 392 chamadas locais (PILOT 184 + DEV 2 208), 7,0 M tokens, 0,8 h, gates técnicos PASS.
- **Desenho:** 23 braços por caso em 32 famílias novas, com mistura A/R/N realizada e β ∈ {0,20; 0,40}.
- **Estado pela regra:** 09MIX_COMPLETE_REGION_FOUND e COMPOSITION_MATTERS.
- **Triagem por LCB:** 4 braços passam. O MX_b20_AX_N tem q 0,823 contra 0,802 do M0 e economia de 78 %.
- **Multiplicidade:** com Holm, a não inferioridade não é significativa. Não há superioridade, por winner's curse.
- **Padrão real:** sinergia relevância × vizinhança. Estrutura pura ou vizinhança pura falham (q ≈ 0,44).
- **Modelos:** Scheffé sem habilidade preditiva fora da amostra. O ET vence por usar arquétipo e tamanho. Analisador nas células: q com R² de predição 0,62 e log T com 0,93, ambos APTO COM RESSALVAS para triagem.
- **git_diff:** a mistura R×N não repete o dano da âncora 08B (0,83 contra 0,58).
- **Próximo passo:** 10-ROBUST, com MX_b20_AX_N e MX_b40_E_RN como desafiantes exploratórios.
