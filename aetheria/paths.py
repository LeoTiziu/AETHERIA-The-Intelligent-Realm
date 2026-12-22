"""Localização do motor MORSM-AI (fonte única dos artefatos congelados). O AETHERIA nunca copia nem altera esses artefatos."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

AETH = Path(__file__).resolve().parents[1]
# no repositório publicado o motor está ao lado do pacote (AETH); na árvore de pesquisa ele está um nível acima
ENGINE_ROOT = Path(os.environ.get("AETHERIA_ENGINE_ROOT", AETH if (AETH / "morsm_ai").exists() else AETH.parent)).resolve()
WORKSPACE_ROOT = AETH.parents[1] if (AETH.parent / "morsm_ai").exists() else None   # pasta do projeto MORSM-AI (só na árvore de pesquisa)
RUNS = ENGINE_ROOT / "runs" / "MORSM_MASTER_CONTINUATION"

if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))


def jread(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def check_engine() -> dict:
    need = ["morsm_ai/ops/pipeline.py", "morsm_ai/static/versions/ACTIVE.json", "runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib", "config/morsm.yaml"]
    miss = [n for n in need if not (ENGINE_ROOT / n).exists()]
    return {"engine_root": str(ENGINE_ROOT), "ok": not miss, "missing": miss}
