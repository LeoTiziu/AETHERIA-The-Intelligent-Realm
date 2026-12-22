# 12-STATIC — Limitações
1. A política padrão (P11G) foi escolhida por uma regra que decide por ~2 casos (ver 10-ROBUST). P11 é alternativa equivalente em qualidade e mais econômica.
2. Os limiares e o modelo valem para o qwen2.5-coder:7b e para o corpus sintético do projeto. Fora dessa distribuição, só o OOD protege (taxa de 1–2,5 % nos dados vistos).
3. A latência da decisão inclui renderizar e tokenizar 10 ações candidatas. Não foi feito benchmark de latência formal.
4. O painel só mostra telemetria local. Preço por token só entra se o usuário fornecer.
5. A equivalência foi testada no 10-ROBUST DEV. Não houve teste em tráfego real.
