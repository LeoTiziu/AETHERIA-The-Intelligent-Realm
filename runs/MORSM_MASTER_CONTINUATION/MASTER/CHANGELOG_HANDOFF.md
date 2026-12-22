# CHANGELOG_HANDOFF (2026-12-21 UTC)

- 10-ROBUST: coleta, análise, revisão e relatórios.
- 11-CROSS-LLM:
  - sonda de VRAM;
  - Emenda 1 (perfil misto GPU/CPU, antes dos dados);
  - freeze 51b01bfe…, coleta de 600 chamadas, análise, revisão e relatórios.
- 12-STATIC:
  - `freeze_static.py` → STATIC_CONFIG.json (write-once);
  - equivalência 480/480;
  - correção no teste da CLI: o ambiente agora herda o do processo. Nenhum código congelado mudou.
- 13-ADAPTIVE: ciclo offline e relatórios.
- Master: relatórios, fluxograma (q1fig, auditado), manifesto e SHA256SUMS.
- `decisions/MORSM_MASTER_CONTINUATION.md`: nota técnica do 10-ROBUST e da Emenda 1 (anexada; bloco literal intacto).
