"""Campanhas do Long Horizon (SMOKE → PILOT → DEV), com trava de execução, retomada por (sessão, braço) e freeze.

Cada (sessão, braço) concluído grava `done/<sessão>__<braço>.json`; uma retomada pula os concluídos e repete os incompletos do início.
As linhas de uma tentativa interrompida continuam em `session_events.jsonl` (nada é apagado); a análise usa só (sessão, braço) com `done/`
e, para cada call_id, a última ocorrência.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import time
from pathlib import Path

from morsm_ai.long_horizon import VERSION
from morsm_ai.long_horizon import config as CFG
from morsm_ai.long_horizon.harness import ARMS, SessionRunner, build_pool, generate_session
from morsm_ai.long_horizon.telemetry import SessionTelemetry

ROOT = CFG.ROOT
PKG = Path(__file__).resolve().parent


def code_hashes() -> dict:
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(PKG.glob("*.py"))}


def split_pool(pool: list[dict]) -> dict:
    """Pools disjuntos por arquivo: PILOT (SHA par) e DEV (SHA ímpar) — evita reutilizar o mesmo arquivo entre calibração e avaliação."""
    return {"PILOT": [f for f in pool if int(f["sha"][-1], 16) % 2 == 0], "DEV": [f for f in pool if int(f["sha"][-1], 16) % 2 == 1]}


class Lock:
    def __init__(self, d: Path):
        self.p = Path(d) / "RUN.lock"

    def __enter__(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        if self.p.exists():
            raise RuntimeError(f"execução em andamento ou interrompida: {self.p} (remova à mão após conferir)")
        self.p.write_text(json.dumps({"pid": os.getpid(), "t": time.time()}), encoding="utf-8")
        return self

    def __exit__(self, *a):
        self.p.unlink(missing_ok=True)


def run_stage(stage: str, spec: list[dict], cfg: dict, out_dir: Path, adapter, counter, ood=None, shadow=None, arms=ARMS, pool=None, log=print) -> list[dict]:
    out_dir = Path(out_dir)
    pool = pool if pool is not None else split_pool(build_pool(ROOT))[spec[0].get("pool", stage)]
    tel = SessionTelemetry(out_dir)
    runner = SessionRunner(cfg, counter, adapter=adapter, ood=ood, shadow=shadow, run_dir=out_dir, telemetry=tel)
    done_dir = out_dir / "done"
    done_dir.mkdir(parents=True, exist_ok=True)
    summaries = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(done_dir.glob("*.json"))]
    with Lock(out_dir):
        for s in spec:
            steps = generate_session(pool, s["n_steps"], s["seed"])
            order = list(arms)
            random.Random(s["seed"] * 7 + 1).shuffle(order)
            for arm in order:
                key = f"{s['session_id']}__{arm}"
                if (done_dir / f"{key}.json").exists():
                    continue
                t0 = time.time()
                res = runner.run(steps, arm, s["session_id"], f"{stage}-{VERSION}", s["seed"], stage, len(pool))
                summ = {**res["summary"], "wall_s": round(time.time() - t0, 1), "n_steps_planned": s["n_steps"], "seed": s["seed"]}
                (done_dir / f"{key}.json").write_text(json.dumps(summ, ensure_ascii=False), encoding="utf-8")
                summaries.append(summ)
                acc = [r["task_success"] for r in res["rows"] if r["task_success"] is not None]
                log(f"[{stage}] {key}: {len(res['rows'])} chamadas, acc={sum(acc) / max(1, len(acc)):.2f}, cum={summ['session_tokens_cumulative']}, "
                    f"peak={summ['context_tokens_peak']}, trunc={summ['truncations_detected']}, {summ['wall_s']} s")
    tel.summary(summaries)
    return summaries
