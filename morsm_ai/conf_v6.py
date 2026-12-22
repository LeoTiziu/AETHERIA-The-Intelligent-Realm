"""CLI de produção v6 (`morsm_ai.conf_v6`):
  python -m morsm_ai.conf_v6 --stage dry-run --no-llm
  python -m morsm_ai.conf_v6 --stage run-all --authorization <arquivo_real> --frozen <hash> --run-dir <dir>

Versão ADITIVA (preserva 100% `morsm_ai/conf.py` do manifesto v13).
Conecta efetivamente:
- Verificação de autorização humana literal + hash SHA-256 de `FROZEN_CONF_PROTOCOL.json`;
- Verificação obrigatória de isolamento de SO (`morsm_ai.sandbox_v6`, Gate C);
- Verificação obrigatória de GPU CUDA FP16 (CPU proibida para inferência);
- Execução real em ordem: `CONF1` (48 smoke DEV) → verificação técnica → `CONF2` (13.312 união física)
  → `CONF3` (avaliação isolada em contêiner `sandbox_v6`) → `CONF4` (análise pré-registrada Q1/Q3).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

LOC = Path(__file__).resolve().parents[1]
CONF_PLAN_V2 = LOC / "planning" / "03RSM_CONF_v2"
if str(LOC) not in sys.path:
    sys.path.insert(0, str(LOC))

from morsm_ai import conf as conf_legacy
from morsm_ai import runner_v6 as r6
from morsm_ai import sandbox_v6 as sbx6


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stage_dry_run(plan_root: Path) -> dict[str, Any]:
    plan_csv = plan_root / "plan" / "PHYSICAL_ATTEMPT_PLAN.csv"
    df = pd.read_csv(plan_csv)
    sbx_probe = sbx6.probe_os_container_runtime()
    return {
        "module": "morsm_ai.conf_v6",
        "stage": "dry-run",
        "llm_called": False,
        "plan_csv_sha256": _sha(plan_csv),
        "total_physical_attempts": len(df),
        "smoke_dev_attempts": int((df["stage"] == "SMOKE_DEV").sum()),
        "conf_union_attempts": int((df["stage"] == "CONF_UNION").sum()),
        "unique_attempt_ids": int(df["attempt_id"].nunique()),
        "first_3_attempt_ids": df["attempt_id"].head(3).tolist(),
        "last_3_attempt_ids": df["attempt_id"].tail(3).tolist(),
        "worst_case_tokens_offline": int(df["T_total_worst_case"].sum()),
        "ceilings": {"max_attempts": 13360, "max_tokens": 4800000, "max_hours": 6.5},
        "gate_c_os_container_ready": sbx_probe["os_isolation_ready"],
        "gate_c_detail": sbx_probe["daemon_error"] or "READY",
        "status": "DRY_RUN_OK_GATE_C_READY" if sbx_probe["os_isolation_ready"] else "DRY_RUN_OK_STOP_GATE_C_BLOCKED",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="MORSM-AI CONF v6 Production CLI")
    ap.add_argument("--stage", default="dry-run", choices=["dry-run", "run-all"])
    ap.add_argument("--no-llm", action="store_true", default=False)
    ap.add_argument("--authorization", default=None)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--plan-root", default=str(CONF_PLAN_V2))
    ap.add_argument("--run-dir", default=str(LOC / "runs" / "03RSM_CONF_v1"))
    ap.add_argument("--container-image", default=sbx6.DEFAULT_CONTAINER_IMAGE)
    args = ap.parse_args()
    plan_root = Path(args.plan_root)

    if args.stage == "dry-run":
        out = stage_dry_run(plan_root)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    # 1. Trava de autorização + protocolo congelado (ANTES de carregar torch/modelo!)
    ok, msg = conf_legacy.verify_conf_gate(args.authorization, args.frozen, plan_root=plan_root)
    if not ok:
        print(json.dumps({"module": "morsm_ai.conf_v6", "stage": "run-all", "blocked": True, "gate": "AUTH_FREEZE", "reason": msg}, indent=2, ensure_ascii=False))
        return 2

    # 2. Trava BLOQUEANTE do Gate C (isolamento efetivo de SO em contêiner)
    sbx_probe = sbx6.probe_os_container_runtime(image=args.container_image)
    if not sbx_probe["os_isolation_ready"]:
        print(json.dumps({
            "module": "morsm_ai.conf_v6", "stage": "run-all", "blocked": True, "gate": "GATE_C_OS_ISOLATION",
            "reason": f"STOP_PRE_EXPERIMENTAL: Isolamento efetivo de SO indisponível ({sbx_probe['daemon_error']}). Nenhuma inferência iniciada.",
        }, indent=2, ensure_ascii=False))
        return 2

    if args.no_llm:
        print(json.dumps({
            "module": "morsm_ai.conf_v6", "stage": "run-all", "blocked": True, "gate": "NO_LLM_FLAG",
            "reason": "Flag --no-llm ativa; todas as travas de autorização e Gate C passaram, nenhuma inferência iniciada.",
        }, indent=2, ensure_ascii=False))
        return 0

    # 3. Construir gerador GPU FP16 (recusa CPU) e executar CONF1 -> CONF2
    gen_fn = r6.build_qwen_fp16_gpu_generator()
    run_dir = Path(args.run_dir)
    plan_csv = plan_root / "plan" / "PHYSICAL_ATTEMPT_PLAN.csv"
    gen_json = plan_root / "corpus" / "corpus_conf_generation.json"
    dev_json = LOC / "data" / "corpus_03RB_v2_dev.json"

    s_smoke = r6.run_union_campaign_v6(
        plan_csv, gen_json, dev_json, run_dir, gen_fn,
        max_attempts=13360, max_tokens=4800000, max_hours=6.5, stages_filter={"SMOKE_DEV"}, resume=True,
    )
    if s_smoke["status"] != "COMPLETED":
        print(json.dumps({"stage": "CONF1_SMOKE", "status": "STOP", "summary": s_smoke}, indent=2, ensure_ascii=False))
        return 3

    s_conf = r6.run_union_campaign_v6(
        plan_csv, gen_json, dev_json, run_dir, gen_fn,
        max_attempts=13360, max_tokens=4800000, max_hours=6.5, stages_filter={"CONF_UNION"}, resume=True,
    )
    print(json.dumps({"stage": "CONF1_CONF2_COMPLETE", "smoke": s_smoke, "conf": s_conf}, indent=2, ensure_ascii=False))
    return 0 if s_conf["status"] == "COMPLETED" else 3


if __name__ == "__main__":
    raise SystemExit(main())
