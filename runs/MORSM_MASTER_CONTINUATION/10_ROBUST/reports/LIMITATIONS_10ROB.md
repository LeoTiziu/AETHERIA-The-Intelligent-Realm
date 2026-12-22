# 10-ROBUST — Limitações

1. **Ruído estreito.**
   - Há um único tipo de distrator: um bloco de log de 25 %, no início ou no fim, filtrado para não conter resposta nem fato.
   - Mais uma seed.
   - O tipo detectado e o OOD não mudam, então a robustez do roteamento da P11 não foi testada.
   - Ficaram de fora: ruído de formato, truncamento, corrupção e deslocamento de distribuição.
2. **Campeão frágil.** O CVaR10 com n = 40 famílias e q discreto decide P11G contra P11 por ~2 casos. Não há IC para o CVaR.
3. **P11G é pós-hoc** (hipótese do 08B.2). Sua premissa não se repetiu. A comparação com o P11 não é um teste independente, porque ele é derivado das mesmas respostas.
4. **Gates pouco discriminantes.**
   - R1 é dominado por arquétipos fáceis.
   - R4 tem 5 famílias por arquétipo e baixa potência para detectar −0,10.
   - json_tool e logs ficam abaixo de 0,65 até no M0.
5. **Resposta discreta.** q varia em passos de 1/3, e o bootstrap gera LCBs em grade grossa.
6. **DEV, não confirmatório.** As misturas do 09-MIX falharam aqui, mas não houve confirmação independente de nenhum braço sob ruído.
7. **Custo de decisão** (extração de features, ET, Mahalanobis) não entra nos tokens. Isso é coerente com a métrica, mas sua latência não foi medida.
8. **Um modelo**: qwen2.5-coder:7b Q4_K_M, local. A transferência é tratada no 11-CROSS-LLM.
9. **O arquivo `decisions/MORSM_MASTER_CONTINUATION.md` recebeu notas técnicas.** O bloco literal de autorização não mudou, mas o SHA do arquivo difere dos manifestos anteriores.
