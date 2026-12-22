# MORSM-AI — Como reproduzir

## Ambiente

- Windows 11, RTX 5070 Laptop 8 GB.
- venv `%LOCALAPPDATA%/morsm_ai/venv` (Python 3.11), `PYTHONIOENCODING=utf-8`.
- Ollama local com qwen2.5-coder:7b (digest dae161e2…) e llama3.1:8b (46e0c10c…).
- Inferência real só com `MORSM_NO_REAL_LLM=0`. O padrão bloqueia.

## Por etapa (planos e freezes write-once; o executor confere o bundle antes de cada fase)

| Etapa | Plano / análise | Executor e análise |
|---|---|---|
| 08B.2 | `planning/08B2M_CONF/` | `runs/MORSM_MASTER_CONTINUATION/08B2_CONFIRMATORY/scripts/` |
| 09-MIX | `planning/09MIX/scripts/c1_corpus.py → c2_plan.py → c4_freeze.py` | `runs/.../09_MIXTURE/scripts/run_09mix.py`, depois `analysis_09mix*.py` |
| 10-ROBUST | `planning/10ROBUST/scripts/c1_corpus.py → c2_plan.py → c4_freeze.py` | `runs/.../10_ROBUST/scripts/run_10rob.py --phase PILOT --auto-dev`, depois `analysis_10rob.py` |
| 11-CROSS | `planning/11CROSS/scripts/c0_vram_probe.py → c2_plan.py → c4_freeze.py` | `runs/.../11_CROSS_LLM/scripts/run_11cross.py --phase CROSS`, depois `analysis_11cross.py` |
| 12-STATIC | `runs/.../12_STATIC/scripts/freeze_static.py` (write-once) | `equivalence_static.py`; `python -m morsm_ai.static verify` |
| 13-ADAPTIVE | — | `runs/.../13_ADAPTIVE/scripts/run_adaptive_cycle.py` (offline) |

## Testes sem LLM

```
python -m pytest -q planning/09MIX/tests planning/10ROBUST/tests planning/11CROSS/tests morsm_ai/static/tests
```

## Integridade

`SHA256SUMS.txt` e `MORSM_AI_MASTER_ARTIFACT_MANIFEST.json` nesta pasta.

## Reprodutibilidade

A saída greedy do Ollama em GPU é estável na mesma máquina e versão. Não se promete igualdade bit a bit entre versões, hardware ou perfis de offload.
