"""Harness de sessões longas (tarefa: compreensão de repositório ao longo de uma sessão com leituras, releituras, edições e decisões).

Unidade experimental: a sessão (agrupamento de todas as análises). Trajetória ROTEIRIZADA e idêntica entre braços
(mesmos eventos, mesmas perguntas, mesma seed por chamada); só muda o que entra no prompt.
Braços: A_FULL (histórico integral, como um agente sem gestão de contexto; o runtime trunca o que passar de num_ctx),
A_WINDOW (regra fixa: só os eventos mais recentes que cabem no mesmo orçamento do Static), B_STATIC (Long Horizon congelado).
O Adaptive só roda em shadow (registra o modo que escolheria; nunca altera o prompt).
Gabaritos derivados por AST do arquivo mostrado (sem LLM); fatos com valores aleatórios (não adivinháveis). Nada de código é executado.
"""
from __future__ import annotations

import ast
import builtins
import hashlib
import json
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from morsm_ai.long_horizon import NA, VERSION
from morsm_ai.long_horizon.controller import BudgetController
from morsm_ai.long_horizon.facts import retention_score
from morsm_ai.long_horizon.memory import PATHLIKE, SYSTEM, TieredMemory
from morsm_ai.long_horizon.tokens import SessionLedger, detect_truncation, scale_of
from morsm_ai.telemetry import redact as RD

ARMS = ("A_FULL", "A_WINDOW", "B_STATIC")
MAX_CHARS = 6000        # tamanho máximo de arquivo mostrado (corte numa fronteira de definição de topo; declarado, não oculto)
BUILTINS = set(dir(builtins)) | {"append", "extend", "get", "items", "keys", "values", "join", "split", "strip", "format", "replace", "update", "read_text",
                                 "write_text", "exists", "mkdir", "open", "dumps", "loads", "startswith", "endswith", "lower", "upper", "encode", "decode"}
SUBJECTS = [("release branch", lambda r: f"rel-{r.randint(1000, 9999)}"), ("database port", lambda r: str(r.randint(20000, 65000))),
            ("feature flag name", lambda r: f"FF_{r.choice(['ORION', 'VEGA', 'LYRA', 'DRACO', 'HYDRA', 'CETUS'])}_{r.randint(10, 99)}"),
            ("migration owner", lambda r: r.choice(["ana.souza", "bruno.lima", "carla.dias", "diego.reis", "elisa.melo", "fabio.cruz"]) + str(r.randint(1, 9))),
            ("max retry count", lambda r: str(r.randint(3, 17))), ("deploy region", lambda r: f"{r.choice(['sa', 'us', 'eu', 'ap'])}-{r.choice(['east', 'west', 'central'])}-{r.randint(2, 9)}"),
            ("cache TTL in seconds", lambda r: str(r.randint(61, 3599))), ("build tag", lambda r: f"b{r.randint(100, 999)}x{r.randint(10, 99)}"),
            ("log level", lambda r: r.choice(["TRACE", "DEBUG", "NOTICE", "WARN"]) + f"-{r.randint(2, 9)}"),
            ("queue name", lambda r: f"q_{r.choice(['alpha', 'beta', 'gamma', 'delta'])}_{r.randint(100, 999)}")]


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ====================================================================== pool de arquivos reais
def top_defs(content: str) -> list[ast.AST]:
    return [n for n in ast.parse(content).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]


def cut(content: str, max_chars: int = MAX_CHARS) -> str:
    lines = content.splitlines()
    end = 0
    for nd in ast.parse(content).body:
        e = getattr(nd, "end_lineno", nd.lineno)
        if len("\n".join(lines[:e])) > max_chars:
            break
        end = e
    return "\n".join(lines[:end])


def detail_items(content: str) -> list[tuple[str, str]]:
    """(callee, def) com callee chamado em exatamente UMA definição de topo."""
    calls = {}
    for nd in top_defs(content):
        names = set()
        for x in ast.walk(nd):
            if isinstance(x, ast.Call):
                f = x.func
                n = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
                if n and len(n) >= 5 and n not in BUILTINS:
                    names.add(n)
        calls[nd.name] = names
    defs = set(calls)
    owners = {}
    for d, ns in calls.items():
        for n in ns:
            owners.setdefault(n, []).append(d)
    return sorted((c, o[0]) for c, o in owners.items() if len(o) == 1 and c not in defs)


def build_pool(root: Path, globs=("morsm_ai/**/*.py", "AETHERIA/aetheria/*.py", "AETHERIA/scripts/*.py", "AETHERIA/tests/*.py", "*.py"),
               exclude=("long_horizon", "cascade", "corpus", "hidden", "oracle")) -> list[dict]:
    pool, seen = [], set()
    for g in globs:
        for p in sorted(root.glob(g)):
            rel = p.relative_to(root).as_posix()
            if rel in seen or any(e in rel for e in exclude) or "__pycache__" in rel:
                continue
            seen.add(rel)
            try:
                txt = p.read_text(encoding="utf-8")
                shown = cut(txt)
                names = [n.name for n in top_defs(shown)]
            except (SyntaxError, UnicodeDecodeError, ValueError):
                continue
            if len(shown) < 1500 or len(names) < 4 or len(set(names)) != len(names) or RD.count(shown):
                continue
            pool.append({"path": rel, "content": shown, "sha": hashlib.sha256(shown.encode()).hexdigest()})
    return pool


# ====================================================================== gerador de sessões
def make_question(path: str, content: str, r: random.Random, prefer: str | None = None) -> dict | None:
    names = [n.name for n in top_defs(content)]
    det = detail_items(content)
    kinds = [k for k in ([prefer] if prefer else []) + ["ORDER", "DETAIL"] if k == "ORDER" and len(names) >= 2 or k == "DETAIL" and det]
    if not kinds:
        return None
    k = kinds[0] if prefer and prefer in kinds else r.choice(kinds)
    if k == "ORDER":
        i = r.randrange(len(names) - 1)
        return {"qtype": "ORDER", "path": path, "question": f"In `{path}`, which top-level function or class is defined immediately after `{names[i]}`?",
                "gold": names[i + 1], "anchor": names[i]}
    c, d = r.choice(det)
    return {"qtype": "DETAIL", "path": path, "question": f"In `{path}`, which top-level function or class contains a call to `{c}`?", "gold": d, "anchor": c}


def rename(content: str, r: random.Random) -> tuple[str, str, str]:
    names = [n.name for n in top_defs(content)]
    old = r.choice(names)
    new = f"{old}_v{r.randint(2, 9)}"
    out = re.sub(rf"\b{re.escape(old)}\b", new, content)
    return out, old, new


def generate_session(pool: list[dict], n_steps: int, seed: int) -> list[dict]:
    """Roteiro determinístico: cada passo tem um evento e uma pergunta (com gabarito)."""
    r = random.Random(seed)
    order = r.sample(range(len(pool)), len(pool))
    cur: dict[str, str] = {}
    read_at: dict[str, int] = {}
    facts: dict[str, dict] = {}
    due: list[tuple[int, str]] = []
    subj = r.sample(SUBJECTS, len(SUBJECTS))
    steps = []
    for i in range(1, n_steps + 1):
        u = r.random()
        ev = None
        if i == 1 or (u < 0.55 and order):
            f = pool[order.pop()]
            cur[f["path"]], read_at[f["path"]] = f["content"], i
            ev = {"kind": "file", "path": f["path"], "content": f["content"], "event": "read_new"}
        elif u < 0.65 and cur:
            p = r.choice(sorted(cur))
            read_at[p] = i
            ev = {"kind": "file", "path": p, "content": cur[p], "event": "reread_same"}
        elif u < 0.70 and cur:
            p = r.choice(sorted(cur))
            new, old, nn = rename(cur[p], r)
            cur[p], read_at[p] = new, i
            ev = {"kind": "file", "path": p, "content": new, "event": "reread_modified", "renamed": [old, nn]}
        if ev is None:
            if facts and r.random() < 0.3:
                s = r.choice(sorted(facts))
                v = SUBJECTS_GEN[s](r)
                old = facts[s]["value"]
                facts[s] = {"value": v, "step": i}
                text = f"Update: the {s} is now {v} (it replaces {old}). Remember this decision."
                ev = {"kind": "user", "content": text, "event": "fact_update", "subject": s, "value": v}
            elif subj:
                s, gen = subj.pop()
                v = gen(r)
                facts[s] = {"value": v, "step": i}
                text = f"Decision: the {s} for this task is {v}. Remember it; it will be needed later."
                ev = {"kind": "user", "content": text, "event": "fact_new", "subject": s, "value": v}
            else:
                p = r.choice(sorted(cur))
                read_at[p] = i
                ev = {"kind": "file", "path": p, "content": cur[p], "event": "reread_same"}
            if ev["kind"] == "user":
                due.append((min(i + r.randint(4, 12), n_steps), ev["subject"]))
        q = None
        ready = sorted(d for d in due if d[0] <= i)
        if ready:
            d = ready[0]
            due.remove(d)
            s = d[1]
            q = {"qtype": "FACT", "question": f"What is the current {s} for this task?", "gold": facts[s]["value"], "subject": s, "path": None,
                 "fact_age": i - facts[s]["step"]}
            if r.random() < 0.5 and i + 6 <= n_steps:            # segunda sonda, mais distante (retenção de longo prazo)
                due.append((min(i + r.randint(6, 16), n_steps), s))
        if q is None:
            recent = ev["kind"] == "file" and r.random() < 0.4
            olds = [p for p in cur if i - read_at[p] >= 3]
            p = ev["path"] if (recent or not olds) and ev["kind"] == "file" else (r.choice(sorted(olds)) if olds else r.choice(sorted(cur)))
            q = make_question(p, cur[p], r)
            if q:
                q["evidence_age"] = i - read_at[p]
        steps.append({"step": i, "event": ev, "q": q})
    return steps


SUBJECTS_GEN = dict(SUBJECTS)


# ====================================================================== avaliação (sem LLM)
def norm(s: str) -> str:
    s = (s or "").strip().splitlines()[0] if (s or "").strip() else ""
    return s.strip().strip("`'\".,:; ")


def score(resp: str, gold: str) -> dict:
    n = norm(resp)
    lenient = bool(re.search(rf"(?<![\w\-.]){re.escape(gold)}(?![\w\-])", resp or "")) and len((resp or "").split()) <= 30
    return {"correct_strict": n == gold, "correct": lenient}


def available(q: dict, prompt: str) -> bool:
    """Evidência presente no prompt (oráculo determinístico)."""
    g = q["gold"]
    if q["qtype"] == "FACT":
        return g in prompt
    if q["qtype"] == "ORDER":
        a = q["anchor"]
        if f"{a}, {g}" in prompt:
            return True
        return bool(re.search(rf"(def|class) {re.escape(a)}\b", prompt) and re.search(rf"(def|class) {re.escape(g)}\b", prompt))
    return bool(re.search(rf"(def|class) {re.escape(g)}\b", prompt) and f"{q['anchor']}(" in prompt)


# ====================================================================== renderização dos baselines
def render_event(e: dict) -> str:
    if e["kind"] == "file":
        return f"[step {e['step']}] read_file `{e['path']}`:\n{e['content']}"
    if e["kind"] == "user":
        return f"[step {e['step']}] user: {e['content']}"
    return f"[step {e['step']}] Q: {e['question']}\nA: {e['content']}"


def baseline_prompt(events: list[dict], question: str, counter, window: int | None = None) -> tuple[str, int, int]:
    """(user, logical_in, n_eventos_omitidos). window=None → histórico integral."""
    rendered = [render_event(e) for e in events]
    k = 0
    while True:
        body = "\n\n".join(rendered[k:])
        user = f"## Session transcript (oldest first)\n{body}\n\n## Question\n{question}"
        n = counter.chat(SYSTEM, user)
        if window is None or n <= window or k >= len(rendered) - 1:
            return user, n, k
        excess = n - window
        drop, acc = k, 0
        while drop < len(rendered) - 1 and acc < excess:
            acc += counter.count(rendered[drop]) + 2
            drop += 1
        k = max(drop, k + 1)


# ====================================================================== executor
class SessionRunner:
    def __init__(self, cfg: dict, counter, adapter=None, ood=None, shadow=None, run_dir: Path | None = None, telemetry=None):
        self.cfg, self.c, self.adapter, self.ood, self.shadow = cfg, counter, adapter, ood, shadow
        self.run_dir, self.tel = run_dir, telemetry

    def run(self, steps: list[dict], arm: str, session_id: str, run_id: str, seed: int, stage: str, repo_size: int) -> dict:
        sdir = (self.run_dir / "sessions" / f"{session_id}__{arm}") if self.run_dir else None
        mem = TieredMemory(self.c, self.cfg, session_id, sdir if arm == "B_STATIC" else None)
        ctl = BudgetController(self.cfg, ood=self.ood if arm == "B_STATIC" else None)
        led = SessionLedger()
        window = None
        if arm == "A_WINDOW":
            b = self.cfg["modes"][self.cfg["context"]["mode"]]
            window = b["hot_budget"] + b["warm_budget"] + b["retrieval_budget"]
        rows, prev_hot, last_ckpt, files_read, files_mod, prev_churn = [], set(), 0, 0, 0, 0.0
        prev = {"logical_in": 0, "retrieval_tokens": 0}
        file_tokens = 0
        for st in steps:
            i, ev, q = st["step"], st["event"], st["q"]
            if ev["kind"] == "file":
                files_read += 1
                files_mod += int(ev["event"] == "reread_modified")
                mem.add_file(ev["path"], ev["content"], i)
                file_tokens += self.c.count(ev["content"])
            else:
                mem.add_user(ev["content"], i)
            if q is None:
                continue
            hot_paths = {s["path"] for s in mem.segments if s["sid"] in mem.prev_hot and s["kind"] == "file"}
            named = set(PATHLIKE.findall(q["question"]))
            cum = led.session_tokens_cumulative if (led.physical_complete and led.calls) else led.logical_tokens_cumulative
            state = {"step": i, "context_tokens_current": prev["logical_in"], "session_tokens_cumulative": cum,
                     "n_events": len(mem.events), "n_files_live": len({s["path"] for s in mem.segments if s["kind"] == "file" and not s["superseded"]}),
                     "files_read": files_read, "dedup_ratio": mem.stats["dedup_tokens_saved"] / file_tokens if file_tokens else 0.0,
                     "compression_ratio": mem.stats["compress_tokens_saved"] / file_tokens if file_tokens else 0.0,
                     "critical_fact_count": len(mem.ledger.pinned()), "context_churn": prev_churn, "checkpoint_age": i - last_ckpt,
                     "retrieval_tokens_prev": prev["retrieval_tokens"], "q_recent": float(bool(named & hot_paths))}
            decs, mode, ctl_out, built = [], None, None, None
            t0 = time.perf_counter()
            if arm == "B_STATIC":
                ctl_out = ctl.decide(state)
                mode = ctl_out["policy_mode"]
                if ctl_out["checkpoint_action"]:
                    mem.checkpoint(i)
                    last_ckpt = i
                built = mem.build(q["question"], ctl_out, i)
                system, user, logical_in = built["system"], built["user"], built["logical_in"]
                decs = [ctl_out["decision"]] + built["decisions"]
                hot = set(built["hot_ids"])
                prev_churn = len(hot ^ prev_hot) / max(1, len(hot | prev_hot))   # churn desta montagem; vira feature da PRÓXIMA decisão (observável antes)
                prev_hot = hot
                omitted = None
            else:
                user, logical_in, omitted = baseline_prompt(mem.events, q["question"], self.c, window)
                system = SYSTEM
                decs = [{"action": "KEEP", "reason": "baseline: histórico integral" if window is None else f"baseline: janela de {window} tokens", "features": {"omitted_events": omitted},
                         "predicted_gain": 0, "predicted_risk": None, "confidence": None, "risk_source": None}]
            build_ms = (time.perf_counter() - t0) * 1000
            shadow = self.shadow(state) if (self.shadow and arm == "B_STATIC") else None
            seed_call = int(hashlib.sha256(f"{seed}|{i}".encode()).hexdigest()[:8], 16) % 2_000_000_000 + 1
            res, attempts = {"response": "", "usage": {"input_tokens": NA, "output_tokens": NA}, "status": "simulated"}, 0
            if self.adapter is not None:
                while attempts < 2:
                    attempts += 1
                    try:
                        res = self.adapter.execute(system, user, seed_call)
                        res["status"] = "ok"
                        break
                    except Exception as e:  # noqa: BLE001  infraestrutura; a lógica do método não é reexecutada
                        res = {"response": "", "usage": {"input_tokens": NA, "output_tokens": NA}, "status": "error", "error": f"{type(e).__name__}: {e}"[:300]}
            resp = res.get("response") or ""
            lo = self.c.count(resp)
            trunc = detect_truncation(logical_in, res["usage"].get("input_tokens"))
            sc = score(resp, q["gold"]) if res["status"] == "ok" else {"correct_strict": None, "correct": None}
            avail = available(q, user)
            req = [q["gold"]] if q["qtype"] == "FACT" else []
            ret, ok_f, n_f = retention_score(req, user)
            saved = (mem.stats["dedup_tokens_saved"] + mem.stats["compress_tokens_saved"]) if arm == "B_STATIC" else 0
            snap = led.add(res["usage"], logical_in, lo, retrieved=(built or {}).get("retrieval_tokens", 0), summarized=(built or {}).get("warm_tokens", 0),
                           truncated=trunc is True)
            pin = res["usage"].get("input_tokens")
            row = {"run_id": run_id, "stage": stage, "session_id": session_id, "task_id": session_id, "arm": arm, "call_id": f"{session_id}|{arm}|{i:03d}",
                   "timestamp": utc(), "provider": self.adapter.name if self.adapter else "none", "model": self.cfg["provider"]["model"] if self.adapter else None,
                   "model_version": self.cfg["provider"].get("digest", NA), "agent": "scripted-harness", "task_family": "repo_comprehension_long_session",
                   "task_type": q["qtype"], "repo_id_anonymized": hashlib.sha256(b"MORSM_AI_LOCAL").hexdigest()[:12], "repo_size": repo_size,
                   "step": i, "event": ev["event"], "files_read": files_read, "files_modified": files_mod, "tool_calls": files_read, "tests_run": "NOT_APPLICABLE",
                   "tests_passed": "NOT_APPLICABLE", "tests_failed": "NOT_APPLICABLE", "input_tokens": pin, "output_tokens": res["usage"].get("output_tokens"),
                   "cached_input_tokens": NA, "cache_creation_tokens": NA, "tool_input_tokens": NA, "tool_output_tokens": NA,
                   "logical_input_tokens": logical_in, "logical_output_tokens": lo, "context_tokens_current": pin if pin != NA else logical_in,
                   "context_tokens_peak": snap["context_tokens_peak"], "session_tokens_cumulative": snap["session_tokens_cumulative"],
                   "logical_tokens_cumulative": snap["logical_tokens_cumulative"], "physical_complete": snap["physical_complete"],
                   "scale": scale_of(snap["session_tokens_cumulative"] if snap["physical_complete"] else snap["logical_tokens_cumulative"], self.cfg["scales"]),
                   "latency_ms": res.get("wall_ms"), "prefill_ms": res.get("llm_prefill_ms"), "estimated_cost": NA if not self.cfg.get("pricing") else None,
                   "context_action": sorted({d["action"] for d in decs}), "policy_mode": mode, "omitted_events": omitted,
                   "compression_ratio": state["compression_ratio"] if arm == "B_STATIC" else 0.0, "dedup_ratio": state["dedup_ratio"] if arm == "B_STATIC" else 0.0,
                   "retrieval_count": (built or {}).get("retrieval_count", 0), "retrieval_tokens": (built or {}).get("retrieval_tokens", 0),
                   "summary_tokens": (built or {}).get("warm_tokens", 0), "hot_tokens": (built or {}).get("hot_tokens"), "facts_tokens": (built or {}).get("facts_tokens", 0),
                   "checkpoint_count": mem.stats["checkpoints"], "retry_count": max(0, attempts - 1), "error_count": int(res["status"] == "error"),
                   "status": res["status"], "error": res.get("error"), "truncated_runtime": trunc, "task_success": sc["correct"], "correct_strict": sc["correct_strict"],
                   "quality_score": None if sc["correct"] is None else float(sc["correct"]), "evidence_available": avail, "retention_score": ret,
                   "critical_facts_available": ok_f, "critical_facts_required": n_f, "information_efficiency": (float(sc["correct"]) / (logical_in / 1000)) if sc["correct"] is not None else None,
                   "tokens_saved_cumulative_dedup_compress": saved, "dedup_tokens_saved": mem.stats["dedup_tokens_saved"] if arm == "B_STATIC" else 0,
                   "dedup_segments": mem.stats["dedup_segments"] if arm == "B_STATIC" else 0, "dedup_false_positive": mem.stats["dedup_false_positive"] if arm == "B_STATIC" else 0,
                   "evidence_age": q.get("evidence_age"), "fact_age": q.get("fact_age"), "build_ms": build_ms, "shadow_adaptive": shadow,
                   "ood_distance": (ctl_out or {}).get("ood", {}) and ctl_out["ood"]["mahalanobis_distance"], "ood_flag": (ctl_out or {}).get("ood", {}) and ctl_out["ood"]["ood_flag"],
                   "state": state, "gold": q["gold"], "response": RD.redact(resp)[0], "lh_version": VERSION}
            rows.append(row)
            if self.tel:
                self.tel.event(row, decs)
            prev = {"logical_in": logical_in, "retrieval_tokens": row["retrieval_tokens"]}
            mem.add_qa(q["question"], resp.strip()[:200] or "(no answer)", i)
        summary = {"session_id": session_id, "arm": arm, "stage": stage, "steps": len(steps), "calls": led.calls, "session_tokens_cumulative": led.session_tokens_cumulative,
                   "logical_tokens_cumulative": led.logical_tokens_cumulative, "context_tokens_peak": led.context_tokens_peak, "physical_complete": led.physical_complete,
                   "truncations_detected": led.truncations_detected, "stats": dict(mem.stats)}
        if sdir is not None and arm == "B_STATIC" and mem.stats["checkpoints"]:
            ck = sorted((sdir / "checkpoints").glob("ckpt_step*.json"))[-1]
            try:
                TieredMemory.restore(self.c, self.cfg, sdir, ck)
                summary["checkpoint_restore"] = "OK"
            except Exception as e:  # noqa: BLE001
                summary["checkpoint_restore"] = f"FAIL: {e}"
        return {"rows": rows, "summary": summary}
