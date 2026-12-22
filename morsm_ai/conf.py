"""CLI entrypoint:
  python -m morsm_ai.conf --stage plan --no-llm
  python -m morsm_ai.conf --stage audit --no-llm
  python -m morsm_ai.conf --stage run-all --authorization <arquivo_real> --frozen <hash>
Trava rígida de governança: `run-all` é BLOQUEADO (`exit 2`) sem arquivo de autorização humana
verificável contendo literalmente o SHA-256 congelado de `FROZEN_CONF_PROTOCOL.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

LOC = Path(__file__).resolve().parents[1]
CONF_PLAN_V2 = LOC / "planning" / "03RSM_CONF_v2"
CONF_PLAN_V1 = LOC / "planning" / "03RSM_CONF_v1"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_conf_gate(auth_path: str | None, frozen_hash: str | None, plan_root: Path = CONF_PLAN_V2) -> tuple[bool, str]:
    if not auth_path:
        return False, "STOP_PRE_EXPERIMENTAL: --authorization ausente. Execução CONF exige autorização humana literal."
    ap = Path(auth_path)
    if not ap.exists() or ap.stat().st_size < 40:
        return False, f"STOP_PRE_EXPERIMENTAL: arquivo de autorização ausente ou vazio: {auth_path}"
    if not frozen_hash or len(frozen_hash) != 64:
        return False, "STOP_PRE_EXPERIMENTAL: --frozen deve fornecer o SHA-256 completo (64 hex) de FROZEN_CONF_PROTOCOL.json."
    frz_p = plan_root / "protocols" / "FROZEN_CONF_PROTOCOL.json"
    if not frz_p.exists():
        frz_p = plan_root / "FROZEN_CONF_PROTOCOL.json"
    if not frz_p.exists():
        return False, f"STOP_PRE_EXPERIMENTAL: {frz_p} ainda não foi congelado (complete CONF0B após autorização humana)."
    actual = _sha(frz_p)
    if actual != frozen_hash:
        return False, f"STOP_HASH_MISMATCH: esperado {frozen_hash}, obtido {actual}."
    auth_text = ap.read_text(encoding="utf-8", errors="replace")
    if frozen_hash not in auth_text:
        return False, "STOP_PRE_EXPERIMENTAL: arquivo de autorização não cita literalmente o SHA-256 congelado."
    return True, "AUTHORIZED_AND_VERIFIED"


def _stage_plan(plan_root: Path) -> dict[str, Any]:
    files = {
        "CONF_PROTOCOL_PROPOSED_v2.md": plan_root / "protocols" / "CONF_PROTOCOL_PROPOSED_v2.md",
        "CONF_DESIGN_PROPOSED_v2.csv": plan_root / "plan" / "CONF_DESIGN_PROPOSED_v2.csv",
        "PHYSICAL_ATTEMPT_PLAN.csv": plan_root / "plan" / "PHYSICAL_ATTEMPT_PLAN.csv",
        "TOKEN_BUDGET_EXACT.csv": plan_root / "plan" / "TOKEN_BUDGET_EXACT.csv",
        "CONF_PREDICTIONS_PROPOSED.csv": plan_root / "plan" / "CONF_PREDICTIONS_PROPOSED.csv",
        "corpus_conf_generation.json": plan_root / "corpus" / "corpus_conf_generation.json",
        "corpus_conf_evaluation_SEALED.json": plan_root / "corpus" / "corpus_conf_evaluation_SEALED.json",
        "DECISION_REQUEST.md": plan_root / "DECISION_REQUEST.md",
    }
    return {
        "module": "morsm_ai.conf", "stage": "plan", "plan_version": "03RSM_CONF_v2",
        "status": "STOP_PRE_EXPERIMENTAL", "llm_called": False,
        "proposed_files_sha256": {k: (_sha(p) if p.exists() else None) for k, p in files.items()},
        "next_requirement": "Aprovação humana literal registrada em decisions/03RSM_CONF_INFO_AUTHORIZATION.md.",
    }


def _stage_audit(plan_root: Path) -> dict[str, Any]:
    from morsm_ai import sandbox as sbx
    dedup_p = plan_root / "plan" / "DEDUP_AUDIT.json"
    bud_p = plan_root / "plan" / "RESOURCE_BUDGET_PROPOSED.json"
    sbx_res = sbx.run_sandbox_security_suite()
    return {
        "module": "morsm_ai.conf", "stage": "audit", "llm_called": False,
        "dedup_audit_present": dedup_p.exists(),
        "dedup_summary": json.loads(dedup_p.read_text(encoding="utf-8")) if dedup_p.exists() else None,
        "budget_present": bud_p.exists(),
        "sandbox_security_suite": {
            "all_fixtures_pass": sbx_res["all_fixtures_pass"],
            "n_hostile_blocked": sbx_res["n_hostile_blocked"],
            "observed_escapes": sbx_res["observed_escapes"],
        },
        "status": "AUDIT_PASS_STOP_PRE_EXPERIMENTAL" if (dedup_p.exists() and bud_p.exists() and sbx_res["all_fixtures_pass"]) else "AUDIT_FAIL",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="MORSM-AI CONF CLI (planejamento, auditoria e execução bloqueada)")
    ap.add_argument("--stage", default="plan", choices=["plan", "audit", "run-all"])
    ap.add_argument("--no-llm", action="store_true", default=True)
    ap.add_argument("--authorization", default=None)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--plan-root", default=str(CONF_PLAN_V2))
    args = ap.parse_args()
    plan_root = Path(args.plan_root)

    if args.stage == "plan":
        print(json.dumps(_stage_plan(plan_root), indent=2, ensure_ascii=False))
        return 0

    if args.stage == "audit":
        out = _stage_audit(plan_root)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out["status"].startswith("AUDIT_PASS") else 1

    ok, msg = verify_conf_gate(args.authorization, args.frozen, plan_root=plan_root)
    if not ok:
        print(json.dumps({"module": "morsm_ai.conf", "stage": "run-all", "blocked": True, "reason": msg}, indent=2, ensure_ascii=False))
        return 2

    # Somente alcançável com autorização real + protocolo congelado conferido!
    print(json.dumps({
        "module": "morsm_ai.conf", "stage": "run-all", "blocked": False, "status": msg,
        "runner_ready": "morsm_ai.runner_conf.run_union_campaign + evaluate_union_isolated + analyze_focal_iut",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
