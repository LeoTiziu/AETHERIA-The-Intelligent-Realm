"""CLI entrypoint: python -m morsm_ai.report --stage [cal|aggregate]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LOC = Path(__file__).resolve().parents[1]
CAL_SRC = LOC / "runs" / "03RSM_CAL_v1" / "src"
CONF2_DIR = LOC / "planning" / "03RSM_CONF_v2"
if str(CAL_SRC) not in sys.path:
    sys.path.insert(0, str(CAL_SRC))


def main() -> int:
    ap = argparse.ArgumentParser(description="MORSM-AI Report CLI")
    ap.add_argument("--stage", default="aggregate", choices=["cal", "aggregate"])
    args = ap.parse_args()

    if args.stage == "cal":
        import cal_figures_c01_c16 as cfig
        import cal_docs_and_manuscript as cdoc
        figs = cfig.generate_all_c_figures()
        docs = cdoc.build_all_cal_docs()
        print(json.dumps({"module": "morsm_ai.report", "stage": "cal", "figures": figs, "docs": docs}, indent=2, ensure_ascii=False))
        return 0

    summary = {
        "module": "morsm_ai.report", "stage": "aggregate", "llm_called": False,
        "cal_v1_report_exists": (LOC / "runs" / "03RSM_CAL_v1" / "reports" / "RELATORIO_03RSM_CAL_FINAL.md").exists(),
        "conf_v2_pre_report_exists": (CONF2_DIR / "reports" / "RELATORIO_03RSM_CONF_PRE_EXECUCAO.md").exists(),
        "decision_request_v2_exists": (CONF2_DIR / "DECISION_REQUEST.md").exists(),
        "status": "PRE_EXPERIMENTAL_STOP_ACTIVE",
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
