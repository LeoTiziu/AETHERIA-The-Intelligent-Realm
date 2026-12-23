"""CLI do 16CRH (Python do sistema).

  python -m morsm_ai.claude_horizon run --stage SMOKE|PILOT [--pairs P01,P02] [--config <yaml>]
O estágio precisa estar pré-registrado em 01_PROTOCOL/PREREG_<STAGE>.json (config, tarefas, braços, tetos e hashes) — o run confere os hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import yaml

from morsm_ai.claude_horizon import VERSION
from morsm_ai.claude_horizon.runner import MODULE, StopCampaign, run_arm, utc

sys.path.insert(0, str(MODULE / "04_TASKS"))


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--stage", required=True, choices=["SMOKE", "PILOT", "PILOT_LONG", "CONFIRMATORY"])
    r.add_argument("--pairs")
    a = ap.parse_args(argv)
    pre = json.loads((MODULE / "01_PROTOCOL" / f"PREREG_{a.stage}.json").read_text(encoding="utf-8"))
    bad = {p: h for p, h in pre["hashes"].items() if sha(MODULE.parent / p) != h}
    if bad:
        print(f"pré-registro violado (arquivos mudaram): {list(bad)}", file=sys.stderr)
        return 3
    cfg = yaml.safe_load((MODULE.parent / pre["config"]).read_text(encoding="utf-8"))
    if cfg["ceilings"]["max_cost_usd_list"] <= 0 or cfg["ceilings"]["max_session_tokens"] <= 0:
        print("tetos não definidos (0): estágio bloqueado", file=sys.stderr)
        return 4
    import tasks_pilot as TP
    tasks = {t["id"]: t for t in TP.TASKS + [TP.SMOKE_TASK]}
    if a.stage == "PILOT_LONG":
        import tasks_long as TL
        tasks.update({t["id"]: t for t in TL.LONG_TASKS})
    build = {b["id"]: b for b in json.loads((MODULE / "04_TASKS" / "hidden" / pre["build_file"]).read_text(encoding="utf-8"))}
    stage_dir = MODULE / "09_DATA" / a.stage
    stage_dir.mkdir(parents=True, exist_ok=True)
    lock = stage_dir / "RUN.lock"
    if lock.exists():
        print(f"execução em andamento/interrompida: {lock}", file=sys.stderr)
        return 5
    lock.write_text(json.dumps({"pid": os.getpid(), "utc": utc()}), encoding="utf-8")
    logf = open(stage_dir / "campaign.log", "a", encoding="utf-8")

    def log(m):
        line = f"{utc()} {m}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    spent = {"cost_usd_list": 0.0, "session_tokens": 0}
    for p in (stage_dir / "arms").glob("*/summary.json") if (stage_dir / "arms").exists() else []:
        s = json.loads(p.read_text(encoding="utf-8"))
        spent["cost_usd_list"] += s["cost_usd_list"]
        spent["session_tokens"] += s["ledger"]["session_tokens_cumulative"]
    want = set(a.pairs.split(",")) if a.pairs else None
    status = "COMPLETED"
    try:
        log(f"início {a.stage} {VERSION} já gasto={spent}")
        for pr in pre["pairs"]:
            if want and pr["pair_id"] not in want:
                continue
            for arm in pr["order"]:
                if (stage_dir / "arms" / f"{pr['pair_id']}__{arm}" / "summary.json").exists():
                    continue
                log(f"{pr['pair_id']} {pr['task_id']} {arm} (ordem {pr['order']})")
                t0 = time.time()
                s = run_arm(tasks[pr["task_id"]], arm, cfg, stage_dir, pr["pair_id"], build[pr["task_id"]], log=log, spent=spent)
                hs = s["checks"]["hidden"].get("subtask_score")
                log(f"{pr['pair_id']} {arm} fim: {round(time.time() - t0)} s, sessões={s['n_sessions']}, pico={s['ledger']['active_peak_physical']}, "
                    f"cum={s['ledger']['session_tokens_cumulative']}, US$lista={s['cost_usd_list']:.2f}, oculto={hs}, restrições={s['checks']['constraints'].get('n_respected')}/{s['checks']['constraints'].get('n')}")
    except StopCampaign as e:
        status = f"STOPPED: {e}"
        log(status)
    finally:
        log(f"fim {a.stage}: {status}; gasto={spent}")
        lock.unlink(missing_ok=True)
        logf.close()
    return 0 if status == "COMPLETED" else 2


if __name__ == "__main__":
    sys.exit(main())
