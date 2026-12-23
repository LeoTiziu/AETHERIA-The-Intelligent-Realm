"""CLI do MORSM-AI Long Horizon.

  python -m morsm_ai.long_horizon run --stage SMOKE|PILOT|DEV [--arms A_FULL,A_WINDOW,B_STATIC]
  python -m morsm_ai.long_horizon freeze            # congela o Static (config + OOD + código) depois do PILOT
  python -m morsm_ai.long_horizon claude-telemetry  # telemetria REAL dos transcripts locais do Claude Code (só contagens)
  python -m morsm_ai.long_horizon info              # limites do provedor e hardware

Inferência real só com MORSM_NO_REAL_LLM=0 (trava do projeto). Saídas em 15-LONG-HORIZON/.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import urllib.request
from pathlib import Path

from morsm_ai.long_horizon import VERSION
from morsm_ai.long_horizon import config as CFG
from morsm_ai.long_horizon.adapters import OllamaAdapter
from morsm_ai.long_horizon.campaign import code_hashes, run_stage
from morsm_ai.long_horizon.tokens import Counter

M = CFG.MODULE
PROTOCOL = M / "06_EXPERIMENTS" / "PROTOCOL_15LH.json"
FROZEN = M / "05_MODELS" / "STATIC_LH_FROZEN.json"


def sha_file(p: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def hardware() -> dict:
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:  # noqa: BLE001
        g = None
    try:
        import psutil
        ram = round(psutil.virtual_memory().total / 2**30, 1)
    except Exception:  # noqa: BLE001
        ram = None
    try:
        import torch
        cuda = bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001
        cuda = None
    return {"os": platform.platform(), "python": sys.version.split()[0], "cpu_count": __import__("os").cpu_count(), "ram_gb": ram, "gpu": g or "none", "torch_cuda": cuda,
            "note": "o LLM roda no Ollama (GPU se disponível); o Long Horizon em si usa só CPU (tokenizador, BM25, Mahalanobis)"}


def model_digest(cfg: dict) -> str | None:
    try:
        with urllib.request.urlopen(cfg["provider"]["endpoint"].rstrip("/") + "/api/tags", timeout=10) as r:   # noqa: S310 (loopback)
            for m in json.loads(r.read().decode())["models"]:
                if m["name"] == cfg["provider"]["model"]:
                    return m.get("digest")
    except Exception:  # noqa: BLE001
        return None
    return None


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=CFG.ROOT, timeout=10).stdout.strip() or None
    except Exception:  # noqa: BLE001
        return None


def cmd_run(a) -> int:
    proto = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    st = proto["stages"][a.stage]
    cfg = CFG.load(a.config) if a.config else CFG.load()
    ood = shadow = None
    if st.get("frozen_static_required"):
        fz = json.loads(FROZEN.read_text(encoding="utf-8"))
        bad = {p: h for p, h in fz["code"].items() if sha_file(CFG.ROOT / p) != h}
        if bad or sha_file(CFG.ROOT / fz["config_path"]) != fz["config_sha256"]:
            print(f"Static LH não íntegro: {list(bad)[:5]}", file=sys.stderr)
            return 3
        cfg = CFG.load(CFG.ROOT / fz["config_path"])
        from morsm_ai.long_horizon.ood import SessionOOD
        ood = SessionOOD.load(CFG.ROOT / fz["ood_path"]) if st.get("ood") else None
        if fz.get("shadow_path"):
            from morsm_ai.long_horizon.adaptive import ShadowPolicy
            shadow = ShadowPolicy.load(CFG.ROOT / fz["shadow_path"])
    dig = model_digest(cfg)
    expected = cfg["provider"].get("digest")
    if expected and dig != expected:
        print(f"digest do modelo diferente: {dig} != {expected}", file=sys.stderr)
        return 4
    cfg["provider"]["digest"] = dig
    counter = Counter()
    adapter = OllamaAdapter(cfg, counter)
    out = M / "08_DATA" / a.stage
    out.mkdir(parents=True, exist_ok=True)
    env = {"lh_version": VERSION, "stage": a.stage, "protocol": proto["protocol"], "protocol_sha256": sha_file(PROTOCOL), "config_sha256": CFG.sha(cfg),
           "model": cfg["provider"]["model"], "digest": dig, "limits": adapter.get_context_limit(), "tokenizer": counter.tokenizer_id, "hardware": hardware(),
           "git_commit": git_commit(), "code": code_hashes(), "frozen_static": str(FROZEN) if st.get("frozen_static_required") else None,
           "seeds": [s["seed"] for s in st["sessions"]], "nondeterminism": "Ollama: temperatura 0,1 com seed fixa por chamada; resultados reprodutíveis só no mesmo binário/GPU/driver"}
    (out / f"ENVIRONMENT_{a.stage}.json").write_text(json.dumps(env, indent=1, ensure_ascii=False), encoding="utf-8")
    arms = tuple(a.arms.split(",")) if a.arms else tuple(proto["arms"])
    run_stage(a.stage, st["sessions"], cfg, out, adapter, counter, ood=ood, shadow=shadow, arms=arms)
    return 0


def cmd_info(a) -> int:
    cfg = CFG.load()
    print(json.dumps({"limits": OllamaAdapter(cfg, Counter()).get_context_limit(), "hardware": hardware(), "digest": model_digest(cfg)}, indent=1, ensure_ascii=False))
    return 0


def cmd_claude(a) -> int:
    from morsm_ai.long_horizon import claude_transcripts as CT
    res = CT.analyze(Path(a.projects) if a.projects else None, M / "04_CLAUDE_CODE_VALIDATION")
    print(json.dumps(res["headline"], indent=1, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m morsm_ai.long_horizon")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--stage", required=True, choices=["SMOKE", "PILOT", "DEV"])
    r.add_argument("--arms")
    r.add_argument("--config", help="YAML (padrão: 09_CONFIG/long_horizon.yaml; o DEV usa o do freeze)")
    r.set_defaults(f=cmd_run)
    sub.add_parser("info").set_defaults(f=cmd_info)
    c = sub.add_parser("claude-telemetry")
    c.add_argument("--projects")
    c.set_defaults(f=cmd_claude)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
