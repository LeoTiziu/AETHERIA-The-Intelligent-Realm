"""MORSM-AI — Runner de Produção v6 com Travas Incrementais, WAL de Crash, Tempo Monotônico,
Backend GPU FP16 Exato (`engine.Backend` + `use_model_defaults=False` + `suppress_tokens`) e
Avaliador Isolado em Contêiner (`morsm_ai.sandbox_v6`, versão 1.1.0).

Versão ADITIVA (preserva 100% `morsm_ai/runner_conf.py` do manifesto v13).
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

LOC = Path(__file__).resolve().parents[1]
if str(LOC) not in sys.path:
    sys.path.insert(0, str(LOC))

import engine as eng
import step03r_eval as ev3
import step03rb_v2 as s3b
from morsm_ai import runner_conf as rc_legacy
from morsm_ai import sandbox_v6 as sbx_v6

MODEL_REV_FROZEN = "2e1fd397ee46e1388853d2af2c993145b0f1098a"
TEMPLATE_SHA_FROZEN = "cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f"
RUNNER_V6_VERSION = "morsm_ai.runner_v6-1.1.0"


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def reconcile_wal_and_attempts(events_jsonl: Path, attempts_jsonl: Path) -> dict[str, Any]:
    """Reconcilia `attempt_events.jsonl` (WAL) e `conf_attempts.jsonl`.
    Qualquer `attempt_id` com `ATTEMPT_STARTED` sem `ATTEMPT_FINISHED`/`ATTEMPT_ERROR` é contabilizado
    conservadoramente (tentativas iniciadas + pior caso de tokens) como `INFRA_CRASH_INDETERMINATE_ITT`."""
    finished = rc_legacy.load_jsonl_map(attempts_jsonl)
    started_meta: dict[str, dict[str, Any]] = {}
    if events_jsonl.exists():
        with events_jsonl.open("r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                ev = json.loads(s)
                if ev.get("event") == "ATTEMPT_STARTED":
                    started_meta[ev["attempt_id"]] = ev
                elif ev.get("event") in ("ATTEMPT_FINISHED", "ATTEMPT_ERROR"):
                    started_meta.pop(ev["attempt_id"], None)

    indeterminate: dict[str, dict[str, Any]] = {}
    for aid, ev in started_meta.items():
        if aid not in finished:
            indeterminate[aid] = ev

    actual_tokens = sum(int(r.get("T_total", 0)) for r in finished.values())
    indet_worst_tokens = sum(int(ev.get("T_total_worst_case", 0)) for ev in indeterminate.values())
    cum_gen_s = sum(float(r.get("gen_seconds", 0.0)) for r in finished.values())
    return {
        "finished_map": finished,
        "indeterminate_map": indeterminate,
        "started_attempts_total": len(finished) + len(indeterminate),
        "completed_attempts_total": len(finished),
        "indeterminate_attempts_total": len(indeterminate),
        "consumed_tokens_actual": actual_tokens,
        "indeterminate_worst_tokens": indet_worst_tokens,
        "conservative_tokens_total": actual_tokens + indet_worst_tokens,
        "cum_gen_seconds": cum_gen_s,
    }


def build_qwen_fp16_gpu_generator(
    model_rev: str = MODEL_REV_FROZEN,
    expected_template_sha: str = TEMPLATE_SHA_FROZEN,
    force_cuda_unavailable_for_test: bool = False,
) -> Callable[[str, float, float, int, int], dict[str, Any]]:
    """Constrói gerador real Qwen2.5-Coder-1.5B-Instruct FP16 exclusivamente em GPU CUDA (offline),
    100% bit-a-bit idêntico a `engine.Backend.generate()` e `union_cli.generate_fast_exact`:
    - `use_model_defaults=False` (impede injeção silenciosa de repetition_penalty=1.1!)
    - `suppress_tokens=be.unmapped` (271 IDs não mapeados suprimidos)
    - `eos_token_id=be.eos` ([151645, 151643]), `top_k=0`, `num_beams=1`, `do_sample=True`
    - PROIBIDO fallback silencioso para CPU.
    """
    import torch
    from transformers import GenerationConfig

    if force_cuda_unavailable_for_test or (not torch.cuda.is_available()):
        raise RuntimeError(
            "STOP_HARDWARE: CUDA GPU indisponível. Fallback CPU para inferência LLM é PROIBIDO nesta campanha."
        )
    if model_rev != eng.REVISION or expected_template_sha != eng.TEMPLATE_SHA:
        raise RuntimeError("STOP_IDENTITY: Revisão ou template diverge de engine.py congelado.")

    be = eng.Backend("cuda", local_only=True)
    if not be.profile["identity"]["ok"]:
        raise RuntimeError(f"STOP_IDENTITY: Identidade do modelo/tokenizador falhou: {be.profile['identity']}")

    prefix_cache: dict[str, list[int]] = {}
    t = be.torch

    def _gen(prompt_text: str, temp: float, top_p: float, cap: int, seed: int) -> dict[str, Any]:
        ids = prefix_cache.get(prompt_text)
        if ids is None:
            ids = be.prefix(prompt_text)
            prefix_cache[prompt_text] = ids
        if len(ids) + int(cap) > 4096:
            raise ValueError(f"Context cap exceeded: {len(ids)} + {cap}")

        x = t.tensor([ids], device=be.device)
        t.manual_seed(int(seed))
        t.cuda.manual_seed_all(int(seed))
        cfg = GenerationConfig(
            max_new_tokens=int(cap),
            do_sample=True,
            num_beams=1,
            temperature=float(temp),
            top_p=float(top_p),
            top_k=0,
            eos_token_id=be.eos,
            pad_token_id=be.pad,
            suppress_tokens=be.unmapped,
            use_cache=True,
            return_dict_in_generate=True,
            output_logits=False,
            output_scores=False,
        )
        be.sync()
        t0 = time.monotonic()
        with t.inference_mode():
            o = be.model.generate(
                input_ids=x,
                attention_mask=t.ones_like(x),
                generation_config=cfg,
                use_model_defaults=False,
            )
        be.sync()
        gs = time.monotonic() - t0
        y = o.sequences[0, len(ids):].tolist()
        if not y or len(y) > int(cap) or (set(y) & set(be.unmapped)):
            raise ValueError("Invalid output token IDs")
        eos = y[-1] in be.eos
        if not eos and len(y) != int(cap):
            raise ValueError("Unexpected stop before cap")
        resp = be.tok.decode(y[:-1] if eos else y, skip_special_tokens=False, clean_up_tokenization_spaces=False)
        return {
            "response": resp,
            "T_in": len(ids),
            "T_out": len(y),
            "truncated": bool(not eos),
            "eos": bool(eos),
            "finish_reason": "eos" if eos else "length",
            "gen_seconds": gs,
            "infra_status": "OK",
            "device": be.profile["device"],
            "dtype": be.profile["dtype"],
            "gpu": be.profile["gpu"],
        }

    _gen.backend_profile = be.profile  # type: ignore[attr-defined]
    return _gen


def run_union_campaign_v6(
    plan_csv: Path,
    corpus_gen_json: Path,
    corpus_dev_json: Path | None,
    out_dir: Path,
    generate_fn: Callable[[str, float, float, int, int], dict[str, Any]],
    max_attempts: int = 13360,
    max_tokens: int = 4800000,
    max_hours: float = 6.5,
    stages_filter: set[str] | None = None,
    resume: bool = True,
    clock_fn: Callable[[], float] = time.monotonic,
    progress_every: int = 200,
) -> dict[str, Any]:
    """Executa o plano físico com travas incrementais rigorosas, WAL e tempo monotônico acumulado entre sessões."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    attempts_p = raw_dir / "conf_attempts.jsonl"
    events_p = raw_dir / "attempt_events.jsonl"
    state_p = out_dir / "RUN_STATE.json"

    df_plan = pd.read_csv(plan_csv).sort_values("run_order").reset_index(drop=True)
    if stages_filter:
        df_plan = df_plan[df_plan["stage"].isin(stages_filter)].reset_index(drop=True)

    # Carregar SOMENTE corpus de geração (zero acesso a testes ocultos!)
    case_map: dict[str, dict[str, Any]] = {}
    g_raw = json.loads(corpus_gen_json.read_text(encoding="utf-8"))
    for c in (g_raw["cases"] if isinstance(g_raw, dict) and "cases" in g_raw else g_raw):
        case_map[c["case_id"]] = c
    if corpus_dev_json and corpus_dev_json.exists():
        d_raw = json.loads(corpus_dev_json.read_text(encoding="utf-8"))
        d_list = d_raw["generation"] if isinstance(d_raw, dict) and "generation" in d_raw else (d_raw["cases"] if isinstance(d_raw, dict) and "cases" in d_raw else d_raw)
        for c in d_list:
            case_map[c["case_id"]] = c

    prev_state = json.loads(state_p.read_text(encoding="utf-8")) if (resume and state_p.exists()) else {}
    prior_wall_s = float(prev_state.get("cum_wall_seconds", 0.0))
    sessions_count = int(prev_state.get("sessions_count", 0)) + 1

    rec_state = reconcile_wal_and_attempts(events_p, attempts_p) if resume else {
        "finished_map": {}, "indeterminate_map": {},
        "started_attempts_total": 0, "completed_attempts_total": 0, "indeterminate_attempts_total": 0,
        "consumed_tokens_actual": 0, "indeterminate_worst_tokens": 0, "conservative_tokens_total": 0,
        "cum_gen_seconds": 0.0,
    }
    finished_map = rec_state["finished_map"]
    indet_map = rec_state["indeterminate_map"]

    if indet_map:
        with attempts_p.open("a", encoding="utf-8") as afh, events_p.open("a", encoding="utf-8") as efh:
            for aid, ev in indet_map.items():
                itt_rec = {
                    "attempt_id": aid, "utc": utc(), "run_order": int(ev.get("run_order", -1)),
                    "stage": str(ev.get("stage", "")), "family_id": str(ev.get("family_id", "")),
                    "case_id": str(ev.get("case_id", "")), "config_id": str(ev.get("config_id", "")),
                    "I": str(ev.get("I", "")), "temp": float(ev.get("temp", 0.0)),
                    "top_p": float(ev.get("top_p", 0.0)), "cap": int(ev.get("cap", 0)),
                    "replica_slot": int(ev.get("replica_slot", 0)), "seed_gen": int(ev.get("seed_gen", 0)),
                    "prompt_sha256": str(ev.get("prompt_sha256", "")),
                    "T_in": int(ev.get("T_in_exact", 0)), "T_out": int(ev.get("cap", 0)),
                    "T_total": int(ev.get("T_total_worst_case", 0)),
                    "truncated": True, "eos": False, "finish_reason": "infra_crash_indeterminate",
                    "gen_seconds": 0.0, "infra_status": "INFRA_CRASH_INDETERMINATE_ITT",
                    "response_sha256": hashlib.sha256(b"").hexdigest(),
                    "response": "",
                }
                afh.write(json.dumps(itt_rec, ensure_ascii=False) + "\n")
                afh.flush()
                efh.write(json.dumps({"utc": utc(), "event": "ATTEMPT_ERROR", "attempt_id": aid, "reason": "reconciled_prior_crash_conservatively"}) + "\n")
                efh.flush()
                finished_map[aid] = itt_rec

    started_total = len(finished_map)
    cons_tokens = sum(int(r.get("T_total", 0)) for r in finished_map.values())
    cum_gen_s = sum(float(r.get("gen_seconds", 0.0)) for r in finished_map.values())

    sess_t0 = clock_fn()
    paused_reason = None
    newly_run = 0
    prompt_text_cache: dict[tuple[str, str], str] = {}
    pending_count = sum(1 for row in df_plan.itertuples() if str(row.attempt_id) not in finished_map)

    with attempts_p.open("a", encoding="utf-8") as afh, events_p.open("a", encoding="utf-8") as efh:
        for row in df_plan.itertuples():
            aid = str(row.attempt_id)
            if aid in finished_map:
                continue

            cur_wall_s = prior_wall_s + max(0.0, clock_fn() - sess_t0)
            worst_next = int(row.T_total_worst_case)

            if started_total + 1 > max_attempts:
                paused_reason = f"CEILING_MAX_ATTEMPTS ({started_total}/{max_attempts})"
                break
            if cons_tokens + worst_next > max_tokens:
                paused_reason = f"CEILING_MAX_TOKENS ({cons_tokens} + {worst_next} > {max_tokens})"
                break
            if (cur_wall_s / 3600.0) >= max_hours:
                paused_reason = f"CEILING_MAX_HOURS ({cur_wall_s / 3600.0:.4f} >= {max_hours})"
                break

            efh.write(json.dumps({
                "utc": utc(), "event": "ATTEMPT_STARTED", "attempt_id": aid,
                "run_order": int(row.run_order), "stage": str(row.stage),
                "family_id": str(row.family_id), "case_id": str(row.case_id),
                "config_id": str(row.config_id), "I": str(row.I),
                "temp": float(row.temp), "top_p": float(row.top_p), "cap": int(row.cap),
                "replica_slot": int(row.replica_slot), "seed_gen": int(row.seed_gen),
                "prompt_sha256": str(row.prompt_sha256),
                "T_in_exact": int(row.T_in_exact), "T_total_worst_case": worst_next,
            }, ensure_ascii=False) + "\n")
            efh.flush()

            pkey = (str(row.case_id), str(row.I))
            prompt_text = prompt_text_cache.get(pkey)
            if prompt_text is None:
                case = case_map[str(row.case_id)]
                prompt_text = s3b.build_prompt_03rb_v2(case, str(row.I))["prompt"]
                prompt_text_cache[pkey] = prompt_text

            gen = generate_fn(prompt_text, float(row.temp), float(row.top_p), int(row.cap), int(row.seed_gen))

            t_in = int(gen.get("T_in", int(row.T_in_exact)))
            t_out = int(gen.get("T_out", 0))
            t_tot = t_in + t_out
            gs = float(gen.get("gen_seconds", 0.0))
            resp_str = str(gen.get("response", ""))
            rec = {
                "attempt_id": aid, "utc": utc(), "run_order": int(row.run_order),
                "stage": str(row.stage), "family_id": str(row.family_id), "case_id": str(row.case_id),
                "archetype": str(row.archetype), "archetype_stratum": str(row.archetype_stratum),
                "difficulty": str(row.difficulty), "config_id": str(row.config_id), "role": str(row.role),
                "I": str(row.I), "temp": float(row.temp), "top_p": float(row.top_p), "cap": int(row.cap),
                "replica_slot": int(row.replica_slot), "seed_gen": int(row.seed_gen),
                "prompt_sha256": str(row.prompt_sha256),
                "response_sha256": hashlib.sha256(resp_str.encode("utf-8")).hexdigest(),
                "C_gen": "C0", "model_rev": MODEL_REV_FROZEN, "template_sha": TEMPLATE_SHA_FROZEN,
                "device": str(gen.get("device", "stub")), "dtype": str(gen.get("dtype", "stub")),
                "T_in": t_in, "T_out": t_out, "T_total": t_tot,
                "truncated": bool(gen.get("truncated", False)),
                "eos": bool(gen.get("eos", not gen.get("truncated", False))),
                "finish_reason": str(gen.get("finish_reason", "length" if gen.get("truncated") else "eos")),
                "gen_seconds": round(gs, 4),
                "infra_status": str(gen.get("infra_status", "OK")),
                "response": resp_str,
            }
            afh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            afh.flush()
            efh.write(json.dumps({"utc": utc(), "event": "ATTEMPT_FINISHED", "attempt_id": aid, "T_total": t_tot, "gen_seconds": round(gs, 4)}, ensure_ascii=False) + "\n")
            efh.flush()

            finished_map[aid] = rec
            started_total += 1
            cons_tokens += t_tot
            cum_gen_s += gs
            newly_run += 1

            if newly_run % 50 == 0 or newly_run == pending_count:
                total_wall_s = prior_wall_s + max(0.0, clock_fn() - sess_t0)
                sess_el = max(1e-6, clock_fn() - sess_t0)
                rate = newly_run / sess_el
                eta_min = ((pending_count - newly_run) / max(rate, 1e-6)) / 60.0
                atomic_write_json(state_p, {
                    "utc": utc(), "runner_version": RUNNER_V6_VERSION, "sessions_count": sessions_count,
                    "status": "RUNNING", "started_attempts_total": started_total,
                    "planned_in_scope": len(df_plan), "consumed_tokens_total": cons_tokens,
                    "cum_gen_seconds": round(cum_gen_s, 4),
                    "cum_wall_seconds": round(total_wall_s, 4),
                    "cum_wall_hours": round(total_wall_s / 3600.0, 5),
                    "overhead_seconds": round(max(0.0, total_wall_s - cum_gen_s), 4),
                    "session_rate_att_s": round(rate, 3),
                    "eta_min": round(eta_min, 2),
                })
                if progress_every and (newly_run % progress_every == 0 or newly_run == pending_count):
                    st_lbl = ",".join(sorted(stages_filter)) if stages_filter else "ALL"
                    print(f"[{st_lbl}] {newly_run}/{pending_count} (total={started_total}) | {rate:.2f} att/s | ETA {eta_min:.1f}m | tok={cons_tokens:,} | wall={total_wall_s/3600.0:.2f}h", flush=True)

    total_wall_s = prior_wall_s + max(0.0, clock_fn() - sess_t0)
    summary = {
        "utc": utc(),
        "runner_version": RUNNER_V6_VERSION,
        "sessions_count": sessions_count,
        "status": "PAUSED_CEILING" if paused_reason else "COMPLETED",
        "paused_reason": paused_reason,
        "newly_run": newly_run,
        "reconciled_prior_crashes": len(indet_map),
        "started_attempts_total": started_total,
        "planned_in_scope": len(df_plan),
        "consumed_tokens_total": cons_tokens,
        "cum_gen_seconds": round(cum_gen_s, 4),
        "cum_wall_seconds": round(total_wall_s, 4),
        "cum_wall_hours": round(total_wall_s / 3600.0, 5),
        "overhead_seconds": round(max(0.0, total_wall_s - cum_gen_s), 4),
        "ceilings": {"max_attempts": max_attempts, "max_tokens": max_tokens, "max_hours": max_hours},
        "attempts_jsonl": str(attempts_p),
        "events_jsonl": str(events_p),
    }
    atomic_write_json(state_p, summary)
    return summary


def evaluate_union_container_v6(
    raw_jsonl: Path,
    corpus_sealed_json: Path,
    out_eval_jsonl: Path,
    stage_filter: str = "CONF_UNION",
    batch_size: int = 512,
    container_image: str = sbx_v6.DEFAULT_CONTAINER_IMAGE,
) -> dict[str, Any]:
    """CONF3 — Avaliação estritamente isolada dentro de contêiner Linux (`morsm_ai.sandbox_v6`).
    Lê `corpus_conf_evaluation_SEALED.json` SOMENTE aqui; C_accept C0 e C1 paralelos sobre a mesma resposta."""
    sealed_raw = json.loads(corpus_sealed_json.read_text(encoding="utf-8"))
    if isinstance(sealed_raw, dict) and "evaluation" in sealed_raw:
        # Formato DEV (`corpus_03RB_v2_dev.json`)
        gen_map = {c["case_id"]: c for c in sealed_raw["generation"]}
        eval_cases = {}
        for ce in sealed_raw["evaluation"]:
            cg = gen_map[ce["case_id"]]
            bh = ev3.run_safe_ast_tests(cg["initial"], ce["confirmation_tests"])
            eval_cases[ce["case_id"]] = {
                "case_id": ce["case_id"],
                "public": {"tests": ce["public_tests"]},
                "confirmation_tests": ce["confirmation_tests"],
                "confirmation_base_passed": int(bh["tests_passed"] or 0),
            }
    else:
        eval_cases = {c["case_id"]: c for c in (sealed_raw["cases"] if isinstance(sealed_raw, dict) and "cases" in sealed_raw else sealed_raw)}

    raw_recs = [r for r in rc_legacy.load_jsonl_map(raw_jsonl).values() if r.get("stage") == stage_filter]
    raw_recs.sort(key=lambda r: int(r.get("run_order", 0)))

    # Extração determinística (não executa código) + montagem de jobs para o contêiner isolado
    extracted: dict[str, dict[str, Any]] = {}
    jobs: list[dict[str, Any]] = []
    for rec in raw_recs:
        aid = rec["attempt_id"]
        ce = eval_cases[rec["case_id"]]
        trunc = bool(rec["truncated"])
        ex = ev3.extract_03r_v1(rec["response"], eos=not trunc)
        extracted[aid] = ex
        if ex["extractable"]:
            jobs.append({"job_id": f"{aid}::pub", "code": ex["code"], "tests": ce["public"]["tests"]})
            jobs.append({"job_id": f"{aid}::hid", "code": ex["code"], "tests": ce["confirmation_tests"]})

    t0 = time.monotonic()
    cont_res: dict[str, dict[str, Any]] = {}
    for i in range(0, len(jobs), batch_size):
        chunk = jobs[i:i + batch_size]
        cont_res.update(sbx_v6.run_batch_in_os_container(chunk, image=container_image))
    eval_wall_s = time.monotonic() - t0

    out_eval_jsonl.parent.mkdir(parents=True, exist_ok=True)
    n_eval = 0
    n_sec = 0
    n_esc = 0
    n_to = 0

    def _reason(op_ok: int, c_ok: int, cname: str, syn: bool, sec: bool, det: bool, s_alg: int, pp: int, pt: int) -> str:
        if op_ok:
            return "none"
        if not syn:
            return "invalida_sintaxe"
        if sec:
            return "invalida_seguranca"
        if not det:
            return "ND_ast_nao_suportado"
        if s_alg == 1 and c_ok == 0:
            return f"invalida_contrato_{cname}"
        if pp < pt:
            return "falha_testes_publicos"
        return "falha_testes_ocultos_apenas"

    meta_keys = (
        "attempt_id", "run_order", "stage", "family_id", "case_id",
        "archetype", "archetype_stratum", "difficulty", "config_id", "role",
        "I", "temp", "top_p", "cap", "replica_slot", "seed_gen",
        "prompt_sha256", "response_sha256", "T_in", "T_out", "T_total",
        "truncated", "eos", "finish_reason", "gen_seconds", "infra_status",
    )

    with out_eval_jsonl.open("w", encoding="utf-8") as fh:
        for rec in raw_recs:
            aid = rec["attempt_id"]
            ce = eval_cases[rec["case_id"]]
            ex = extracted[aid]
            pt = len(ce["public"]["tests"])
            ht = len(ce["confirmation_tests"])
            base_h = int(ce["confirmation_base_passed"])
            trunc = bool(rec["truncated"])
            base_meta = {k: rec.get(k) for k in meta_keys}

            if not ex["extractable"]:
                fr = "ND_truncamento" if trunc else ("infra_crash_indeterminate" if rec.get("infra_status") != "OK" else "formato_nao_extraivel")
                ev_row = {
                    **base_meta,
                    "E_extraivel": 0, "F_formato": 0, "extraction_mode": ex["mode"],
                    "determined": False, "syntax_ok": False, "security_violation": False, "security_reason": "",
                    "C_estrutura_C0": 0, "C_estrutura_C1": 0,
                    "S_algoritmico_ITT": 0, "S_operacional_C0_ITT": 0, "S_operacional_C1_ITT": 0,
                    "public_passed": 0, "public_total": pt, "confirmation_passed": 0, "confirmation_total": ht,
                    "Q_public": 0.0, "Q_hidden": 0.0, "Q_partial": 0.0,
                    "reg_conf_base": base_h, "reg_conf_any": False,
                    "R_reg_at_risk": (0.0 if base_h > 0 else None),
                    "timeout_killed": False, "observed_escape": False,
                    "sandbox_mode": "not_invoked_unextractable",
                    "failure_reason": fr, "failure_reason_C0": fr, "failure_reason_C1": fr,
                }
            else:
                pub_r = cont_res[f"{aid}::pub"]
                hid_r = cont_res[f"{aid}::hid"]
                syn = bool(pub_r["syntax_ok"])
                sec = bool(pub_r["security_violation"] or hid_r["security_violation"])
                sup = bool(pub_r["supported"] and hid_r["supported"])
                det = syn and (not sec) and sup and bool(pub_r["signature_ok"])
                to_kill = bool(pub_r.get("timeout_killed") or hid_r.get("timeout_killed"))
                esc = (True if (pub_r.get("observed_escape") is True or hid_r.get("observed_escape") is True)
                       else (None if (pub_r.get("observed_escape") is None or hid_r.get("observed_escape") is None) else False))
                if sec:
                    n_sec += 1
                if to_kill:
                    n_to += 1
                if esc is True:
                    n_esc += 1
                c0 = int(bool(pub_r["c0_ok"])) if det else 0
                c1 = int(bool(pub_r["c1_ok"])) if det else 0
                pp = int(pub_r["tests_passed"] or 0) if det else 0
                hp = int(hid_r["tests_passed"] or 0) if det else 0
                s_alg = int(det and pp == pt and hp == ht)
                s_op0 = int(s_alg == 1 and c0 == 1)
                s_op1 = int(s_alg == 1 and c1 == 1)
                qp = pp / pt if pt > 0 else 0.0
                qh = hp / ht if ht > 0 else 0.0
                reg_any = bool(det and base_h > 0 and hp < base_h)
                ev_row = {
                    **base_meta,
                    "E_extraivel": 1, "F_formato": int(bool(ex.get("format_ok", False))), "extraction_mode": ex["mode"],
                    "determined": det, "syntax_ok": syn, "security_violation": sec,
                    "security_reason": pub_r.get("security_reason") or hid_r.get("security_reason") or "",
                    "C_estrutura_C0": c0, "C_estrutura_C1": c1,
                    "S_algoritmico_ITT": s_alg, "S_operacional_C0_ITT": s_op0, "S_operacional_C1_ITT": s_op1,
                    "public_passed": pp, "public_total": pt, "confirmation_passed": hp, "confirmation_total": ht,
                    "Q_public": round(qp, 5), "Q_hidden": round(qh, 5), "Q_partial": round(0.35 * qp + 0.65 * qh, 5),
                    "reg_conf_base": base_h, "reg_conf_any": reg_any,
                    "R_reg_at_risk": (float(int(reg_any)) if base_h > 0 else None),
                    "timeout_killed": to_kill, "observed_escape": esc,
                    "sandbox_mode": "docker_os_container",
                    "failure_reason": "none" if s_alg else _reason(0, 1, "alg", syn, sec, det, s_alg, pp, pt),
                    "failure_reason_C0": _reason(s_op0, c0, "C0", syn, sec, det, s_alg, pp, pt),
                    "failure_reason_C1": _reason(s_op1, c1, "C1", syn, sec, det, s_alg, pp, pt),
                }
            fh.write(json.dumps(ev_row, ensure_ascii=False) + "\n")
            n_eval += 1

    return {
        "utc": utc(), "stage": stage_filter, "sandbox_version": sbx_v6.SANDBOX_V6_VERSION,
        "container_image": container_image, "n_evaluated": n_eval, "n_container_jobs": len(jobs),
        "n_security_blocks": n_sec, "n_timeout_killed": n_to, "observed_escapes": n_esc,
        "eval_wall_seconds": round(eval_wall_s, 2), "eval_jsonl": str(out_eval_jsonl),
    }
