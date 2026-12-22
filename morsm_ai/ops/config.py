"""Configuração operacional do MORSM-AI (config/morsm.yaml). Caminhos relativos resolvidos na raiz do projeto.
Variável MORSM_CONFIG aponta para outro arquivo (testes usam diretórios temporários)."""
from __future__ import annotations

import copy
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "config" / "morsm.yaml"
ALLOWED_MODES = ("OFF", "SHADOW", "EVALUATION", "CANDIDATE_READY", "PROMOTION_RECOMMENDED", "REJECTED", "ROLLBACK_REQUIRED")


def load(path: str | Path | None = None) -> dict:
    p = Path(path or os.environ.get("MORSM_CONFIG") or DEFAULT)
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(cfg)
    t = cfg.setdefault("telemetry", {})
    root = Path(t.get("root", "telemetry"))
    t["root_path"] = str(root if root.is_absolute() else ROOT / root)
    st = cfg.setdefault("static", {})
    vd = Path(st.get("versions_dir", "morsm_ai/static/versions"))
    st["versions_path"] = str(vd if vd.is_absolute() else ROOT / vd)
    a = cfg.setdefault("adaptive", {})
    if a.get("auto_promote"):
        raise ValueError("adaptive.auto_promote=true é proibido pelo protocolo (promoção só com aprovação humana)")
    if str(a.get("mode", "shadow")).upper() not in ALLOWED_MODES:
        raise ValueError(f"modo adaptive inválido: {a.get('mode')}")
    if not t.get("local_only", True):
        raise ValueError("telemetry.local_only=false é proibido")
    return cfg
