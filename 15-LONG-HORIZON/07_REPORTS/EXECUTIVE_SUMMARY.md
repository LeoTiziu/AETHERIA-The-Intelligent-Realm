# Resumo executivo — MORSM-AI Long Horizon

**Status: PARTIAL.** A engenharia está validada com execução real no LLM local. O Claude Code está `BLOCKED_EXTERNAL`. A qualidade não inferior não foi demonstrada.

- **Origem do "limite de 8k":** não é um número no código. É a faixa do corpus de treino da P11 (4k a 16k), somada à trava OOD que desliga a economia fora dela e à arquitetura por chamada, sem sessão. O teto físico real é `num_ctx` 24.576 (8 GB de VRAM). Acima dele, o Ollama trunca **em silêncio** para 12.290 tokens.
- **O que foi feito:** uma camada de sessão nova (`morsm_ai/long_horizon`) com memória HOT/WARM/COLD, ledger de fatos críticos, recuperação BM25, checkpoints restauráveis, controlador de orçamento, OOD, telemetria completa e Static congelado 1.0.1. São 18 testes automatizados, todos passando.
- **Execução real:** 1.474 chamadas ao `qwen2.5-coder:7b` (SMOKE 66, PILOT 288, DEV 864, reprodução 16, A_SAFE 240), ≈ 13,6 M tokens físicos, 0 de custo monetário.
- **Sessões longas:** 9 de 9 sessões do Static acima de 30k acumulados, sem truncamento nem perda de fato. A maior teve **265k**. Gates de 30k, 64k, 128k e 256K: PASS (em acumulado; o pico por chamada fica ≤ 6,8k).
- **Economia:** o Static usou **≈ 30 % a 40 % dos tokens** dos baselines de histórico integral: 60 % de economia contra o A_FULL e 71 % contra o A_SAFE.
- **Qualidade:** Static 0,812, A_FULL 0,805, A_SAFE (melhor baseline) 0,868, janela fixa 0,476. Contra o A_SAFE a diferença é −0,03 (IC95 −0,11 a +0,06). **A não inferioridade não foi demonstrada**; seriam necessárias ≈ 47 sessões. Contra a janela fixa de mesmo custo, o Static é muito superior (+0,31).
- **Retenção de fatos:** o Static acertou 100 % das perguntas sobre decisões antigas; a janela fixa acertou 33 %. Esse 100 % é favorecido pelo formato fixo dos fatos no harness.
- **Claude Code real (observacional):** 109 de 114 sessões passam de 30k tokens acumulados, e 97,5 % deles são releitura de cache. Deduplicar resultados de ferramenta economizaria só 0,06 %, então não vale um hook. O A/B ao vivo depende de autorização de orçamento.
- **OOD e Adaptive:** não testados de fato. O OOD nunca disparou, e o shadow ExtraTrees não tem sinal (AUC 0,47).
- **Próximo passo recomendado:** política híbrida (histórico integral enquanto couber, camadas perto do teto) contra o A_SAFE em ≥ 47 sessões, com ablações. Em paralelo, decidir o orçamento do A/B no Claude Code.
