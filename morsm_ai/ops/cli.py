"""CLI `morsm` (python -m morsm_ai.ops …). Tudo local; inferência real só com --run-llm e MORSM_NO_REAL_LLM=0."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from morsm_ai.ops import config as C


def _p(o):
    print(json.dumps(o, indent=1, ensure_ascii=False, default=str))


def _ctx():
    cfg = C.load()
    from morsm_ai.ops.versions import StaticVersions
    from morsm_ai.telemetry.store import open_store
    store = open_store(cfg)
    vs = StaticVersions(cfg["static"]["versions_path"], store.root / "registry")
    return cfg, store, vs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="morsm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    o = sub.add_parser("optimize")
    o.add_argument("--json", help="arquivo JSON {context, question} ('-' = stdin)", default="-")
    o.add_argument("--policy")
    o.add_argument("--origin", default="real_world", choices=["synthetic", "benchmark", "replay", "real_world"])
    o.add_argument("--project")
    o.add_argument("--session")
    o.add_argument("--run-llm", action="store_true")
    o.add_argument("--model")
    o.add_argument("--show-prompt", action="store_true")
    fb = sub.add_parser("feedback")
    fb.add_argument("--request-id", required=True)
    fb.add_argument("--value", type=float, required=True)
    fb.add_argument("--source", default="user_feedback")
    t = sub.add_parser("telemetry")
    t.add_argument("action", choices=["status", "export", "rebuild-db", "report"])
    t.add_argument("--period", default="daily", choices=["daily", "weekly", "monthly"])
    sub.add_parser("dashboard")
    a = sub.add_parser("adaptive")
    a.add_argument("action", choices=["status", "init", "drift", "train-challenger", "replay", "evaluate", "recommend", "set-mode", "due"])
    a.add_argument("--version-id")
    a.add_argument("--mode")
    a.add_argument("--ref-origin", default="replay")
    a.add_argument("--cur-origin", default="benchmark")
    a.add_argument("--forbid-prefix", action="append", default=[])
    r = sub.add_parser("registry")
    r.add_argument("action", choices=["list"])
    rb = sub.add_parser("rollback")
    rb.add_argument("--to")
    rb.add_argument("--dry-run", action="store_true")
    rb.add_argument("--confirm", action="store_true")
    rb.add_argument("--reason", default="rollback manual")
    args = ap.parse_args(argv)
    cfg, store, vs = _ctx()
    from morsm_ai.adaptive.learner import Adaptive
    ad = Adaptive(store.root, store)
    if args.cmd == "status":
        act = vs.pointer()
        _p({"static_active": act, "verify": vs.verify(act["active"]), "versions": vs.list(), "champion": vs.config(act["active"])["robust_control_policy"],
            "robust_challenger": vs.config(act["active"]).get("robust_challenger"), "adaptive": ad.status(), "telemetry": store.status(),
            "config": str(C.DEFAULT)})
    elif args.cmd == "optimize":
        from morsm_ai.ops.pipeline import Optimizer
        req = json.load(sys.stdin if args.json == "-" else open(args.json, encoding="utf-8-sig"))
        opt = Optimizer(cfg, store)
        res = opt.optimize(req["context"], req["question"], policy=args.policy, origin=args.origin, project=args.project, session=args.session,
                           run_llm=args.run_llm, model=args.model)
        if not args.show_prompt:
            res = {k: v for k, v in res.items() if k not in ("system", "user")}
        _p(res)
    elif args.cmd == "feedback":
        from morsm_ai.ops.pipeline import Optimizer
        Optimizer(cfg, store, load_shadow=False).observe(args.request_id, args.value, args.source, reliable=args.source != "user_feedback")
        _p({"ok": True})
    elif args.cmd == "telemetry":
        from morsm_ai.telemetry import reports as RP
        if args.action == "status":
            _p(store.status())
        elif args.action == "export":
            from morsm_ai.adaptive import replay as RPL
            _p({"tables": store.export("parquet"), "replay_store": RPL.export(store)})
        elif args.action == "rebuild-db":
            _p(store.rebuild_db())
        else:
            _p({"report": str(RP.write(store, args.period, ad.state(), vs.active()))})
    elif args.cmd == "dashboard":
        dash = Path(C.ROOT) / "dashboard" / "app.py"
        py = Path(os.environ.get("LOCALAPPDATA", "")) / "morsm_ai" / "venv_dashboard" / "Scripts" / "python.exe"
        cmd = [str(py), "-m", "streamlit", "run", str(dash), "--server.address", "127.0.0.1", "--server.port", "8501", "--server.headless", "true",
               "--browser.gatherUsageStats", "false"]
        print("Dashboard local: http://127.0.0.1:8501  (Ctrl+C para sair)")
        return subprocess.call(cmd, cwd=C.ROOT, env={**os.environ, "MORSM_TELEMETRY_ROOT": str(store.root)})
    elif args.cmd == "adaptive":
        emit = store.emit
        if args.action == "status":
            _p(ad.status())
        elif args.action == "init":
            _p(ad.init())
        elif args.action == "drift":
            _p(ad.drift(args.ref_origin, args.cur_origin, emit=emit))
        elif args.action == "train-challenger":
            if not args.version_id:
                raise SystemExit("--version-id obrigatório (ex.: challenger_v4)")
            _p(ad.train_challenger(args.version_id, args.forbid_prefix, emit=emit))
        elif args.action == "replay":
            from morsm_ai.adaptive import replay as RPL
            _p(RPL.export(store))
        elif args.action == "evaluate":
            vid = args.version_id or ad.state().get("last_challenger")
            p = ad.dir / "cycles" / vid / "CYCLE_RESULT.json"
            _p(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"erro": f"sem ciclo para {vid}"})
        elif args.action == "recommend":
            _p({"recommendation": str(ad.recommend())})
        elif args.action == "set-mode":
            _p(ad.set_mode(args.mode, "manual via CLI"))
        else:
            from morsm_ai.adaptive import scheduler as SC
            _p(SC.due(store, ad.state(), cfg["adaptive"].get("min_new_labels_for_cycle", 200)))
    elif args.cmd == "registry":
        _p({"static": vs.events(), "adaptive": {k: {kk: v.get(kk) for kk in ("approval_state", "parent_version", "rollback_target", "timestamp", "model_hash")}
                                                for k, v in ad.reg.versions().items()}, "adaptive_champion": ad.reg.champion()})
    elif args.cmd == "rollback":
        from morsm_ai.adaptive.rollback import static_rollback
        cur = vs.pointer()
        to = args.to or cur.get("previous")
        dry = args.dry_run or not args.confirm
        _p({"static": static_rollback(vs, to, args.reason, dry_run=dry, emit=store.emit), "adaptive": ad.rollback_dry_run(),
            "nota": "sem --confirm é sempre dry-run"})
    return 0
