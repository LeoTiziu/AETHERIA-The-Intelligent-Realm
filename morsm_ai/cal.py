"""CLI entrypoint: python -m morsm_ai.cal --stage [all|cal01|cal2|cal3|cal4|cal5|dry-run] --no-llm"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LOC = Path(__file__).resolve().parents[1]
CAL_SRC = LOC / "runs" / "03RSM_CAL_v1" / "src"
if str(CAL_SRC) not in sys.path:
    sys.path.insert(0, str(CAL_SRC))


def main() -> int:
    ap = argparse.ArgumentParser(description="MORSM-AI CAL CLI (offline, --no-llm)")
    ap.add_argument("--stage", default="dry-run", choices=["dry-run", "cal01", "cal2", "cal3", "cal4", "cal5", "all"])
    ap.add_argument("--source", default="runs/03RSM_UNION_v1")
    ap.add_argument("--no-llm", action="store_true", default=True)
    args = ap.parse_args()

    if args.stage == "dry-run":
        print(json.dumps({
            "module": "morsm_ai.cal", "stage": "dry-run", "no_llm": True,
            "source_dir": str(LOC / args.source), "cal_dir": str(LOC / "runs" / "03RSM_CAL_v1"),
            "conf_plan_dir": str(LOC / "planning" / "03RSM_CONF_v1"),
            "llm_inference_blocked": True,
        }, indent=2, ensure_ascii=False))
        return 0

    results = {}
    if args.stage in ("cal01", "all"):
        import cal0_cal1_audit as m01
        results["CAL0_CAL1"] = m01.run_cal0_cal1()
    if args.stage in ("cal2", "all"):
        import cal2_metrics_info as m2
        results["CAL2"] = m2.run_cal2()
    if args.stage in ("cal3", "all"):
        import cal3_calibration_models as m3
        results["CAL3"] = m3.run_cal3()
    if args.stage in ("cal4", "all"):
        import cal4_robust_opt_3d as m4
        results["CAL4"] = m4.run_cal4()
    if args.stage in ("cal5", "all"):
        import cal5_power_budget_conf_info as m5
        results["CAL5"] = m5.run_cal5()
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
