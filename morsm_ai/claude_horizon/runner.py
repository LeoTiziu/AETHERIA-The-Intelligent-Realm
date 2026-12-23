"""Driver do 16CRH: executa uma tarefa de vários turnos no Claude Code real, num clone isolado, em um dos braços.

A_CLAUDE_NATIVE: turno 1 abre uma sessão; os demais usam `--resume` (o Claude Code gere o próprio contexto, inclusive compactação).
B_HYBRID: igual enquanto a zona for FULL/PREPARE; em SELECTIVE/PRESSURE troca de sessão com o handoff de `hybrid.handoff`.
O mesmo ambiente limpo, modelo, ferramentas e limites valem para os dois braços. O prompt vai por stdin (sem limite de argv do Windows).
Paradas: erro de telemetria, limite de uso/taxa, custo/tokens acima do teto, erro do runtime.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from morsm_ai.claude_horizon import NA, VERSION
from morsm_ai.claude_horizon import hybrid as HY
from morsm_ai.claude_horizon import transcript as TR
from morsm_ai.claude_horizon.usage import SessionLedger2, cost_view, normalize, prefix_consistency

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "16-CLAUDE-REAL-HORIZON"
ANALYSIS = MODULE / "07_ANALYSIS"
HIDDEN = MODULE / "04_TASKS" / "hidden"
CLAUDE = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
SYS_PY = sys.executable


class StopCampaign(RuntimeError):
    pass


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_env() -> dict:
    """Sem proxy, sem modelo dinâmico e sem variáveis da sessão-mãe do Claude Code (o filho usa o login OAuth já existente)."""
    return {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "_CLAUDE"))}


def claude_cmd(cfg: dict, session_id: str | None, resume: str | None) -> list[str]:
    r = cfg["runtime"]
    cmd = [CLAUDE, "-p", "--output-format", "json", "--model", r["model"], "--setting-sources", "project", "--strict-mcp-config",
           "--permission-mode", r["permission_mode"], "--max-turns", str(r["max_agent_turns"])]
    cmd += ["--resume", resume] if resume else ["--session-id", session_id]
    cmd += ["--allowedTools", ",".join(r["allowed_tools"]), "--disallowedTools", ",".join(r["disallowed_tools"])]
    return cmd


def call_claude(cfg: dict, prompt: str, cwd: Path, session_id: str | None = None, resume: str | None = None) -> dict:
    cmd = claude_cmd(cfg, session_id, resume)
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, input=prompt, cwd=cwd, env=clean_env(), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=cfg["runtime"]["turn_timeout_s"])
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = None, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""), "TIMEOUT"
    wall = (time.perf_counter() - t0) * 1000
    try:
        res = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    except Exception:  # noqa: BLE001
        res = {}
    return {"returncode": rc, "result": res, "stderr_tail": (err or "")[-1500:], "wall_ms": wall, "cmd": [c if len(c) < 200 else c[:200] for c in cmd]}


def limit_hit(r: dict) -> bool:
    res = r["result"]
    txt = json.dumps({k: res.get(k) for k in ("result", "api_error_status", "subtype", "terminal_reason")}, default=str).lower() + r["stderr_tail"].lower()
    return bool(res.get("api_error_status") in (429, 529) or ("usage limit" in txt) or ("rate limit" in txt) or ("limit reached" in txt))


def run_checks(repo: Path, task: dict, base_commit: str, out: Path) -> dict:
    tj, gj = HIDDEN / f"TASK_{task['id']}.json", HIDDEN / f"GOLDEN_{task['id']}.json"
    for p in repo.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    h = subprocess.run([SYS_PY, "-I", str(ANALYSIS / "hidden_checker.py"), str(repo), str(tj), str(gj)], cwd=repo, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    try:
        hidden = json.loads(h.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        hidden = {"fatal": (h.stdout + h.stderr)[-1500:]}
    cj = out / "constraints.json"
    cj.write_text(json.dumps(task.get("constraints", {})), encoding="utf-8")
    c = subprocess.run([SYS_PY, str(ANALYSIS / "constraint_checker.py"), str(repo), base_commit, str(cj), task["lib"]], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    try:
        cons = json.loads(c.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        cons = {"fatal": (c.stdout + c.stderr)[-1500:]}
    v = subprocess.run([SYS_PY, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=repo, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=600)
    for p in repo.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    return {"hidden": hidden, "constraints": cons, "visible_tests_returncode": v.returncode, "visible_tests_tail": (v.stdout + v.stderr)[-800:]}


def run_arm(task: dict, arm: str, cfg: dict, stage_dir: Path, pair_id: str, base: dict, log=print, spent: dict | None = None) -> dict:
    work = Path(cfg["paths"]["work"]) / stage_dir.name / pair_id / arm
    prev_out = stage_dir / "arms" / f"{pair_id}__{arm}"
    if (prev_out / "summary.json").exists():
        raise StopCampaign(f"braço já concluído: {prev_out}")
    if work.exists() or prev_out.exists():     # tentativa anterior interrompida: preservar como evidência (nunca apagar) e refazer o braço do início
        n = 1
        while (work.parent / f"{arm}_INTERRUPTED_{n}").exists() or (prev_out.parent / f"{prev_out.name}_INTERRUPTED_{n}").exists():
            n += 1
        if work.exists():
            work.rename(work.parent / f"{arm}_INTERRUPTED_{n}")
        if prev_out.exists():
            prev_out.rename(prev_out.parent / f"{prev_out.name}_INTERRUPTED_{n}")
    work.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", base["base_dir"], str(work)], check=True, capture_output=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=work, capture_output=True, text=True).stdout.strip()
    if head != base["base_commit"]:
        raise StopCampaign(f"commit inicial diferente: {head}")
    out = stage_dir / "arms" / f"{pair_id}__{arm}"
    out.mkdir(parents=True, exist_ok=True)
    th = cfg["hybrid"]
    ledger, sessions, turns, rows = [], [], [], []
    led = SessionLedger2()
    cur, floor0, n_seen, ck_count = None, None, {}, 0
    for k, prompt in enumerate(task["turns"], 1):
        if spent is not None and (spent["cost_usd_list"] >= cfg["ceilings"]["max_cost_usd_list"] or spent["session_tokens"] >= cfg["ceilings"]["max_session_tokens"]):
            raise StopCampaign(f"teto atingido antes do turno: {spent}")
        ledger.append({"turn": k, "text": prompt, "source": "user_turn"})
        z, act, eff_prompt, conv, t_over = None, "NEW_SESSION" if cur is None else "RESUME", prompt, None, 0.0
        new_sid = None
        if cur is not None and arm == "B_HYBRID":
            last = TR.parse(TR.find(cur))["calls"][-1]
            conv = (last["active_context_tokens_call"] - floor0) if last["active_context_tokens_call"] != NA else None
            z = HY.zone(conv, th)
            act = HY.action_for(z)
            t0 = time.perf_counter()
            if z in ("PREPARE", "SELECTIVE", "PRESSURE"):
                ck = HY.checkpoint(work, base["base_commit"], cfg["runtime"]["visible_tests"], out / f"checkpoint_turn{k}.json", k)
                ck_count += 1
            if z in ("SELECTIVE", "PRESSURE"):
                files = TR.files_read(TR.parse(TR.find(cur)))
                eff_prompt = HY.handoff(z, ledger[:-1], ck, turns[-1]["result_text"], files, prompt, work, th["max_summary_chars"])
                new_sid = str(uuid.uuid4())
            t_over = (time.perf_counter() - t0) * 1000
        elif cur is not None and arm == "A_CLAUDE_NATIVE":
            z, act = "NATIVE", "RESUME"
        if cur is None:
            new_sid = str(uuid.uuid4())
        r = call_claude(cfg, eff_prompt, work, session_id=new_sid, resume=None if new_sid else cur)
        res = r["result"]
        sid = res.get("session_id") or new_sid or cur
        if limit_hit(r):
            (out / f"turn{k}_raw.json").write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
            raise StopCampaign(f"limite de uso/taxa do provedor no turno {k}: {res.get('result')!r:.200}")
        tp = TR.find(sid) if sid else None
        if r["returncode"] is None or not res or tp is None:
            (out / f"turn{k}_raw.json").write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
            raise StopCampaign(f"falha de execução/telemetria no turno {k}: rc={r['returncode']} transcript={tp} stderr={r['stderr_tail'][-300:]}")
        if new_sid:
            sessions.append(sid)
        cur = sid
        parsed = TR.parse(tp)
        if floor0 is None and parsed["calls"]:
            floor0 = parsed["calls"][0]["active_context_tokens_call"]
        new_calls = parsed["calls"][n_seen.get(sid, 0):]
        n_seen[sid] = len(parsed["calls"])
        for c in new_calls:
            led.add(c)
            rows.append({"pair_id": pair_id, "task_id": task["id"], "arm": arm, "session_id": sid, "call_id": c["msg_id"], "timestamp": c["ts"], "model": c["model"],
                         "turn": k, "step": len(rows) + 1, "tools": c["tools"], "input_tokens": c["input_tokens"], "cache_read_input_tokens": c["cache_read_input_tokens"],
                         "cache_creation_input_tokens": c["cache_creation_input_tokens"], "output_tokens": c["output_tokens"],
                         "active_context_tokens_call": c["active_context_tokens_call"], "cache_creation_1h": c["cache_creation_1h"], "thinking_tokens": c["thinking_tokens"],
                         "context_window": next((v.get("contextWindow") for v in (res.get("modelUsage") or {}).values()), None),
                         "session_tokens_cumulative": led.session_tokens_cumulative, "hybrid_zone": z, "context_policy": arm, "critical_fact_count": len(ledger),
                         "checkpoint_count": ck_count, "morsm_overhead_tokens": 0})
        cv = cost_view(res.get("modelUsage"))
        tu = res.get("usage") or {}
        turns.append({"turn": k, "zone": z, "action": act, "conv_tokens_before": conv, "floor0": floor0, "session_id": sid, "new_session": bool(new_sid),
                      "prompt_chars": len(eff_prompt), "handoff_chars": len(eff_prompt) - len(prompt) if eff_prompt is not prompt else 0,
                      "morsm_overhead_latency_ms": t_over, "returncode": r["returncode"], "subtype": res.get("subtype"), "is_error": res.get("is_error"),
                      "num_turns": res.get("num_turns"), "duration_ms": res.get("duration_ms"), "wall_ms": r["wall_ms"], "permission_denials": res.get("permission_denials"),
                      "result_usage": {k2: tu.get(k2) for k2 in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")},
                      "model_usage": res.get("modelUsage"), **cv, "result_text": (res.get("result") or "")[:4000]})
        if spent is not None:
            spent["cost_usd_list"] += cv["cost_usd_list"]
            spent["session_tokens"] += sum(int(tu.get(x) or 0) for x in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
        log(f"  [{pair_id} {arm}] turno {k}: zona={z} ação={act} sid={sid[:8]} calls+={len(new_calls)} pico={led.active_peak_physical} "
            f"cum={led.session_tokens_cumulative} US$lista={cv['cost_usd_list']:.2f} {res.get('subtype')}")
    checks = run_checks(work, task, base["base_commit"], out)
    parsed_all = [TR.parse(TR.find(s)) for s in sessions]
    rw = TR.rework(parsed_all)
    tdir = out / "transcripts"
    tdir.mkdir(exist_ok=True)
    for s in sessions:
        shutil.copy2(TR.find(s), tdir / f"{s}.jsonl")
    diff = subprocess.run(["git", "diff", base["base_commit"]], cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    (out / "final.diff").write_text(diff, encoding="utf-8")
    summary = {"lh_version": VERSION, "pair_id": pair_id, "task_id": task["id"], "arm": arm, "utc_end": utc(), "base_commit": base["base_commit"], "work": str(work),
               "sessions": sessions, "n_sessions": len(sessions), "turns": turns, "ledger": led.as_dict(), "floor0": floor0,
               "prefix_consistency": [prefix_consistency(p["calls"]) for p in parsed_all], "compactions": sum(p["compactions"] for p in parsed_all),
               "rework": rw, "checks": checks, "cost_usd_list": sum(t["cost_usd_list"] for t in turns),
               "files_modified": checks.get("constraints", {}).get("changed_files")}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    with open(stage_dir / "calls.jsonl", "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    return summary
