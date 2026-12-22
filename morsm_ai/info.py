"""CLI entrypoint:
  python -m morsm_ai.info --stage plan --no-llm
  python -m morsm_ai.info --stage run-all --authorization <arquivo_real> --frozen <hash>
  python -m morsm_ai.info --stage analyze --source <union_run> --frozen <hash>
Status padrão: PLANNED (STOP pré-experimental até autorização humana explícita).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

LOC = Path(__file__).resolve().parents[1]
CONF_PLAN_V2 = LOC / "planning" / "03RSM_CONF_v2"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="MORSM-AI INFO CLI (ablação informacional)")
    ap.add_argument("--stage", default="plan", choices=["plan", "run-all", "analyze"])
    ap.add_argument("--no-llm", action="store_true", default=True)
    ap.add_argument("--authorization", default=None)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--source", default=None)
    ap.add_argument("--plan-root", default=str(CONF_PLAN_V2))
    args = ap.parse_args()
    plan_root = Path(args.plan_root)

    if args.stage == "plan":
        files = {
            "INFO_PROTOCOL_PROPOSED_v2.md": plan_root / "protocols" / "INFO_PROTOCOL_PROPOSED_v2.md",
            "INFO_LENGTH_MATCH_AUDIT.csv": plan_root / "corpus" / "INFO_LENGTH_MATCH_AUDIT.csv",
            "INFO_FACT_INVENTORY.csv": plan_root / "corpus" / "INFO_FACT_INVENTORY.csv",
            "DEDUP_AUDIT.json": plan_root / "plan" / "DEDUP_AUDIT.json",
        }
        print(json.dumps({
            "module": "morsm_ai.info", "stage": "plan", "status": "PLANNED_STOP_PRE_EXPERIMENTAL",
            "llm_called": False,
            "files_sha256": {k: (_sha(p) if p.exists() else None) for k, p in files.items()},
        }, indent=2, ensure_ascii=False))
        return 0

    if args.stage == "analyze":
        if not args.source or not Path(args.source).exists():
            print(json.dumps({"module": "morsm_ai.info", "stage": "analyze", "blocked": True, "reason": "Fonte --source ausente."}, indent=2, ensure_ascii=False))
            return 2
        from morsm_ai import runner_conf as rc
        recs = list(rc.load_jsonl_map(Path(args.source)).values())
        res = rc.analyze_info_bridge(pd.DataFrame(recs))
        print(json.dumps({"module": "morsm_ai.info", "stage": "analyze", "result": res}, indent=2, ensure_ascii=False))
        return 0

    frz = plan_root / "protocols" / "FROZEN_INFO_PROTOCOL.json"
    ap_f = Path(args.authorization) if args.authorization else None
    auth_ok = bool(
        ap_f and ap_f.exists() and ap_f.stat().st_size >= 40
        and args.frozen and len(args.frozen) == 64
        and frz.exists() and args.frozen == _sha(frz)
        and args.frozen in ap_f.read_text(encoding="utf-8", errors="replace")
    )
    if not auth_ok:
        print(json.dumps({
            "module": "morsm_ai.info", "stage": "run-all", "blocked": True,
            "reason": "STOP_PRE_EXPERIMENTAL: INFO está em PLANNED e exige autorização humana literal contendo o SHA-256 de FROZEN_INFO_PROTOCOL.json.",
        }, indent=2, ensure_ascii=False))
        return 2
    print(json.dumps({"module": "morsm_ai.info", "stage": "run-all", "blocked": False, "status": "AUTHORIZED_AND_VERIFIED"}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
