"""Leitura e validação de `15-LONG-HORIZON/09_CONFIG/long_horizon.yaml`."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "15-LONG-HORIZON"
DEFAULT = MODULE / "09_CONFIG" / "long_horizon.yaml"
MODES = ("economy", "balanced", "quality", "conservative")
REQUIRED = {"provider": ("name", "endpoint", "model", "num_ctx", "output_cap", "safety_margin_tokens"),
            "context": ("mode", "checkpoint_interval", "retrieval_budget", "retrieval_chunks", "warm_budget", "qa_keep", "dedup", "compress_lossless"),
            "safety": ("preserve_critical_facts", "conservative_on_ood", "ood_quantile"), "telemetry": ("enabled",), "session": ("target_tokens",)}


class ConfigError(ValueError):
    pass


def validate(cfg: dict) -> dict:
    for sec, keys in REQUIRED.items():
        if sec not in cfg or not isinstance(cfg[sec], dict):
            raise ConfigError(f"seção ausente: {sec}")
        miss = [k for k in keys if k not in cfg[sec]]
        if miss:
            raise ConfigError(f"{sec}: campos ausentes {miss}")
    if cfg["context"]["mode"] not in MODES:
        raise ConfigError(f"context.mode inválido: {cfg['context']['mode']}")
    for m in MODES:
        mb = cfg.get("modes", {}).get(m)
        if not mb or any(k not in mb for k in ("hot_budget", "retrieval_budget", "warm_budget")):
            raise ConfigError(f"modes.{m} incompleto")
    p = cfg["provider"]
    ceiling = int(p["num_ctx"]) - int(p["output_cap"]) - int(p["safety_margin_tokens"])
    if ceiling <= 0:
        raise ConfigError("num_ctx menor que output_cap + margem")
    big = max(cfg["modes"][m]["hot_budget"] + cfg["modes"][m]["retrieval_budget"] + cfg["modes"][m]["warm_budget"] for m in MODES)
    if big > ceiling:
        raise ConfigError(f"orçamento de modo ({big}) excede o teto do provedor ({ceiling})")
    if not 0.5 < float(cfg["safety"]["ood_quantile"]) < 1:
        raise ConfigError("safety.ood_quantile fora de (0,5; 1)")
    return cfg


def load(path: str | Path | None = None, overrides: dict | None = None) -> dict:
    cfg = yaml.safe_load(Path(path or DEFAULT).read_text(encoding="utf-8"))
    if overrides:
        cfg = merge(cfg, overrides)
    return validate(cfg)


def merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def sha(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prompt_ceiling(cfg: dict) -> int:
    p = cfg["provider"]
    return int(p["num_ctx"]) - int(p["output_cap"]) - int(p["safety_margin_tokens"])
