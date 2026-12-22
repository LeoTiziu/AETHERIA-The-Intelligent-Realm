# 11-CROSS-LLM — Resumo executivo
- 600 chamadas ao llama3.1:8b (local, perfil misto GPU/CPU declarado na Emenda 1), gate PASS. Estado **`11CROSSLLM_PASS`**.
- **P11 e P11G: UNIVERSAL nos dois modelos testados.**
  - Δ vs M0 ≥ −0,05 por LCB99 (llama −0,042, qwen −0,025).
  - Economia física de ~54 % (P11) e ~39 % (P11G).
- Misturas: MX_b40 passa só no llama (sem interação significativa). MX_b20 falha nos LCB dos dois. M1 falha nos dois.
- **Ressalvas:**
  - a decisão é a mesma nos dois modelos, então o teste mostra robustez da *saída* do llama a um corte fixo, não transferência de aprendizado;
  - a folga é de ~1 caso;
  - os casos foram reutilizados do 10-ROBUST.
