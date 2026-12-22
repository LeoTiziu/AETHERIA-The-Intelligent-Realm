# MORSM-AI 11-CROSS-LLM — relato para revisor externo
O llama3.1:8b (local) recebeu os mesmos 120 casos e prompts do qwen (10-ROBUST Z0, 40 famílias).
- P11: Δ = 0,000 (LCB99 −0,042) e economia física de 0,547 (LCB99 0,430).
- P11G: Δ = +0,008 e economia de 0,394.
- Os dois são UNIVERSAL pela regra. Estado `11CROSSLLM_PASS`.

Ressalvas: a decisão é a mesma nos dois modelos (corte fixo), não há baseline ingênuo de mesma economia e os casos são reutilizados.

Perguntas:
1. Que baseline ingênuo de mesma economia seria o contrafactual mais justo?
2. Vale refazer o orçamento nos tokens do próprio llama?
