"""Pipeline instrumentado do MORSM-AI (Static ativo + telemetria + Adaptive em SHADOW).

A decisão usa os componentes do `MorsmStatic` da versão ativa (mesmo tokenizador, features, roteador, renderização e regra da P11) e
`ops.candidates.evaluate` (regra idêntica à de `p11_runtime.decide`, com motivos por ação). A equivalência exata com as decisões congeladas
é verificada em UPGRADE/STATIC_EQUIVALENCE_POST_UPGRADE.*. O challenger em SHADOW é só registrado; nunca altera a saída.
Falha de telemetria nunca derruba a decisão nem a chamada ao LLM.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import time
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

from morsm_ai.context.policy import CAP, SYSTEM_D1, user_prompt
from morsm_ai.ops import candidates as CD
from morsm_ai.ops import config as C
from morsm_ai.ops import llm as LLM
from morsm_ai.ops.versions import StaticVersions
from morsm_ai.static import p11_runtime as PR
from morsm_ai.telemetry import redact as RD

FEATURE_SCHEMA = "rsm.features.f1/08B1"
ADAPTIVE_VERSION = "morsm_ai.adaptive-2.0.0"
SIZE_EDGES = (math.sqrt(4096 * 8192), math.sqrt(8192 * 16384))


def ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def size_bucket(t: int | None) -> str | None:
    if t is None:
        return None
    return "SMALL" if t < SIZE_EDGES[0] else ("MEDIUM" if t < SIZE_EDGES[1] else "LARGE")


def hardware_profile() -> str:
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:  # noqa: BLE001
        g = ""
    import os
    return f"gpu={g or 'none'}; cpus={os.cpu_count()}"


def gpu_sample() -> dict | None:
    try:
        s = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.strip()
        u, m, p = [x.strip() for x in s.split(",")[:3]]
        return {"gpu_util_pct": float(u), "vram_used_mib": float(m), "power_w": float(p)}
    except Exception:  # noqa: BLE001
        return None


class Optimizer:
    def __init__(self, cfg: dict | None = None, store="default", version: str | None = None, load_shadow: bool = True, hw: str | None = None):
        self.cfg = cfg or C.load()
        troot = Path(self.cfg["telemetry"]["root_path"])
        self.versions = StaticVersions(self.cfg["static"]["versions_path"], troot / "registry")
        self.version = version or self.versions.active()
        v = self.versions.verify(self.version)
        if not v["ok"]:
            raise RuntimeError(f"Static {self.version} não íntegro: {v}")
        self.static_cfg = self.versions.config(self.version)
        if store == "default":
            from morsm_ai.telemetry.store import open_store
            store = open_store(self.cfg) if self.cfg["telemetry"].get("enabled", True) else None
        self.store = store
        self.degraded = None
        try:
            from morsm_ai.static.engine import MorsmStatic
            self.static = MorsmStatic(config=self.versions.config_path(self.version), telemetry=None, verify=True)
        except Exception as e:  # noqa: BLE001  ex.: tokenizador ausente → modo degradado (M0 sem compressão)
            self.static, self.degraded = None, f"{type(e).__name__}: {e}"
        self.hw = hw or hardware_profile()
        self.adaptive_state = self._adaptive_state(troot)
        self.shadow = self._load_shadow(troot) if load_shadow else None

    # ------------------------------------------------------------ Adaptive (somente leitura aqui)
    def _adaptive_state(self, troot: Path) -> dict:
        p = troot / "registry" / "adaptive" / "state.json"
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {"mode": str(self.cfg["adaptive"].get("mode", "shadow")).upper(), "champion": "champion_v1", "shadow_challenger": None}

    def _load_shadow(self, troot: Path):
        st = self.adaptive_state
        if st.get("mode") not in ("SHADOW", "EVALUATION", "CANDIDATE_READY", "PROMOTION_RECOMMENDED") or not st.get("shadow_challenger"):
            return None
        try:
            import joblib
            sc = st["shadow_challenger"]
            p = Path(sc["path"])
            p = p if p.is_absolute() else C.ROOT / p
            if hashlib.sha256(p.read_bytes()).hexdigest() != sc["sha256"]:
                raise RuntimeError("challenger alterado")
            PR._install_stub()
            obj = joblib.load(p)
            return {"id": sc["version_id"], "obj": obj, "cal": obj.get("calibrator")}
        except Exception as e:  # noqa: BLE001
            self._safe_emit("shadow_decision", "system", {}, {"challenger": None, "action": None, "error": f"{type(e).__name__}: {e}"[:300]})
            return None

    # ------------------------------------------------------------ telemetria tolerante a falhas
    def _safe_emit(self, et, rid, ctx, payload):
        if self.store is None:
            return 0.0
        t0 = time.perf_counter()
        try:
            self.store.emit(et, rid, ctx, payload)
        except Exception:  # noqa: BLE001
            pass
        return ms(t0)

    def _ctx(self, policy, origin, run_id, project, session, model):
        st = self.static_cfg
        return {"run_id": run_id, "origin": origin, "provider": "ollama" if model else "none", "model": model,
                "model_digest": st.get("model_target", {}).get("digest") if model == st.get("model_target", {}).get("model") else None,
                "runtime": None, "tokenizer": st.get("tokenizer"), "policy": policy, "static_version": st["version"],
                "adaptive_version": f"{ADAPTIVE_VERSION}:{self.adaptive_state.get('mode')}", "feature_schema_version": FEATURE_SCHEMA,
                "predictor_version": st.get("p11_sha256"), "ood_version": f"maha-LW thr={self.static.ood.thr if self.static else None} sha={st.get('p11_sha256', '')[:12]}",
                "hardware_profile": self.hw,
                "session_hash": self.store.pseudo(session) if (self.store and session is not None) else None,
                "project_hash": self.store.pseudo(project) if (self.store and project is not None) else None}

    # ------------------------------------------------------------ decisão
    def optimize(self, context: str, question: str, policy: str | None = None, origin: str = "synthetic", run_id: str | None = None, project=None, session=None,
                 case_meta: dict | None = None, run_llm: bool = False, model: str | None = None, seed: int | None = None, label=None, label_source: str | None = None,
                 post=None, model_label: str | None = None) -> dict:
        t_all = time.perf_counter()
        rid = str(uuid.uuid4())
        policy = policy or self.static_cfg["robust_control_policy"]
        lm = self.cfg.get("llm", {})
        model_run = (model or lm.get("default_model")) if run_llm else None
        ctx = self._ctx(policy, origin, run_id or f"optimize-{time.strftime('%Y%m%d')}", project, session, model_run or model_label)
        cm = case_meta or {}
        tel = 0.0
        nsec = RD.count(context) + RD.count(question)
        S = self.static
        tl = S.tae.length if S else None
        rr = {"context_chars": len(context), "context_lines": context.count("\n") + 1, "context_words": len(context.split()), "question_chars": len(question),
              "question_words": len(question.split()), "context_tokens_original_logical": tl(context) if tl else None, "question_tokens_logical": tl(question) if tl else None,
              "system_tokens_logical": tl(SYSTEM_D1) if tl else None, "tool_schema_tokens": None, "history_tokens": None,
              "context_sha256": hashlib.sha256(context.encode()).hexdigest(), "question_sha256": hashlib.sha256(question.encode()).hexdigest(), "n_secrets_redacted": nsec,
              "case_id": cm.get("case_id"), "family_id": cm.get("family_id"), "archetype": cm.get("archetype"), "confirmatory": bool(cm.get("confirmatory", False)),
              "train_eligible": bool(cm.get("train_eligible", origin in ("replay", "real_world") and not cm.get("confirmatory", False)))}
        if self.cfg["telemetry"].get("store_raw_context"):
            rr["raw_context_redacted"] = RD.redact(context)[0]
            rr["raw_question_redacted"] = RD.redact(question)[0]
        tel += self._safe_emit("request_received", rid, ctx, rr)
        out = {"request_id": rid, "static_version": self.static_cfg["version"], "policy": policy, "degraded": self.degraded}
        t_dec = time.perf_counter()
        if S is None:   # ---------------- modo degradado: passa o prompt original (M0), sem contagem lógica
            system, user = SYSTEM_D1, user_prompt(context, question)
            sel = {"selected_action": "M0", "selection_reason": "degraded: Static indisponível", "fallback_used": True, "fallback_type": "degraded_m0",
                   "fallback_reason": self.degraded, "recovery_enabled": False, "recovery_tokens_logical": None, "prompt_sha256": hashlib.sha256((system + "\x00" + user).encode()).hexdigest(),
                   "logical_input_tokens": None, "M0_counterfactual_input_tokens": None, "M0_counterfactual_total_tokens_est": None, "counterfactual": True,
                   "tokens_saved_absolute_cf": None, "tokens_saved_relative_cf": None, "context_reduction_absolute": None, "context_reduction_relative": None,
                   "recovery_overhead_tokens": None, "net_token_saving_cf": None, "estimated_cost_without_morsm": None, "estimated_cost_with_morsm": None,
                   "estimated_cost_avoided": None, "decision_time_ms": ms(t_dec), "p_selected": None, "shadow": None}
            out.update({"action": "M0", "system": system, "user": user, "T_in": None, "T_in_baseline": None, "kind": None, "ood": None})
        else:
            t0 = time.perf_counter()
            feats = S.fx.extract(context, question)
            F1 = pd.DataFrame([{"case_id": "q", **feats}])
            tel += self._safe_emit("features_extracted", rid, ctx, {"feature_schema_version": FEATURE_SCHEMA, "features": feats, "feature_time_ms": ms(t0)})
            t0 = time.perf_counter()
            kind = S.router.route(context)
            tel += self._safe_emit("routing_completed", rid, ctx, {"kind": kind, "size_bucket": size_bucket(rr["context_tokens_original_logical"]), "routing_time_ms": ms(t0)})
            t0 = time.perf_counter()
            builds, A = {}, []
            for a in PR.ACTIONS:
                b = S._render(a, context, question, kind)
                builds[a] = b
                A.append({"case_id": "q", "action": a, "T_in": S.tae.chat(b["system"], b["user"])})
            t_comp = ms(t0)
            A = pd.DataFrame(A)
            t0 = time.perf_counter()
            dist = S.ood.score(F1)
            t_ood = ms(t0)
            thr = S.ood.thr
            zone = "OOD" if dist > thr else ("NEAR" if dist > 0.75 * thr else "IN")
            tel += self._safe_emit("ood_scored", rid, ctx, {"mahalanobis_distance": dist, "threshold": thr, "ood_flag": dist > thr, "ood_zone": zone,
                                                           "ood_reason": "D² acima do limiar congelado → M1" if dist > thr else None,
                                                           "covariance_version": self.static_cfg.get("p11_sha256"), "ood_time_ms": t_ood})
            t0 = time.perf_counter()
            H, D = CD.evaluate(S.p11["obj"], F1, A)
            t_pred = ms(t0)
            d = D.iloc[0]
            tel += self._safe_emit("candidate_actions_evaluated", rid, ctx, {"candidates": CD.candidates_payload(H, "q"), "n_feasible": int(d.n_viaveis),
                                                                            "prediction_time_ms": t_pred, "compression_time_ms": t_comp})
            fb_type = fb_reason = None
            if policy in ("P11", "P11G"):
                action = d.acao_P11
                if d.ood_flag:
                    fb_type, fb_reason = "ood_m1", "OOD → M1"
                elif d.fallback_M0:
                    fb_type, fb_reason = "infeasible_m0", "nenhuma ação viável → M0"
                if policy == "P11G":
                    a2, why = S.fallback.apply(action, kind, bool(d.ood_flag))
                    if a2 != action:
                        action, fb_type, fb_reason = a2, "kind_m0", why
                reason = fb_reason or f"menor T previsto entre {int(d.n_viaveis)} ações viáveis"
            elif policy in ("M0", "M1") or policy.startswith("MX"):
                action, reason = policy, "política fixa"
            else:
                raise ValueError(f"política desconhecida: {policy}")
            b = builds.get(action) or S._render(action, context, question, kind)
            t_in = int(A[A.action == action].T_in.iloc[0]) if action in builds else S.tae.chat(b["system"], b["user"])
            t0in = int(A[A.action == "M0"].T_in.iloc[0])
            m = b["meta"]
            t_out_est = float(S.p11["obj"]["t_out"])
            p_sel = float(H[(H.action == action)].p.iloc[0]) if action in builds else None
            shadow = None
            if self.shadow is not None:
                try:
                    Hs, Ds = CD.evaluate(self.shadow["obj"], F1, A, calibrator=self.shadow["cal"])
                    sa = Ds.iloc[0].acao_P11
                    shadow = {"challenger": self.shadow["id"], "action": sa, "p": float(Hs[Hs.action == sa].p.iloc[0]), "agrees_with_champion": sa == action}
                    tel += self._safe_emit("shadow_decision", rid, ctx, shadow)
                except Exception as e:  # noqa: BLE001
                    shadow = {"challenger": self.shadow["id"], "error": f"{type(e).__name__}: {e}"[:200]}
            sel = {"selected_action": action, "selection_reason": reason, "fallback_used": fb_type is not None, "fallback_type": fb_type, "fallback_reason": fb_reason,
                   "recovery_enabled": bool(m.get("T_recovery", 0) or (m.get("recovery") or {}).get("triggered")), "recovery_tokens_logical": int(m.get("T_recovery", 0) or 0),
                   "prompt_sha256": b["prompt_sha256"], "logical_input_tokens": t_in, "M0_counterfactual_input_tokens": t0in,
                   "M0_counterfactual_total_tokens_est": t0in + t_out_est, "counterfactual": True, "tokens_saved_absolute_cf": t0in - t_in,
                   "tokens_saved_relative_cf": 1 - t_in / t0in if t0in else None, "context_reduction_absolute": m["T_context_original"] - m["T_context_delivered"],
                   "context_reduction_relative": 1 - m["T_context_delivered"] / m["T_context_original"] if m["T_context_original"] else None,
                   "recovery_overhead_tokens": int(m.get("T_recovery", 0) or 0), "net_token_saving_cf": t0in - t_in,
                   "estimated_cost_without_morsm": None, "estimated_cost_with_morsm": None, "estimated_cost_avoided": None,
                   "decision_time_ms": ms(t_dec), "p_selected": p_sel, "shadow": shadow}
            pr = self.cfg.get("pricing")
            if pr and pr.get("input_per_1k") is not None:   # só com tabela configurada (fonte/versão no config)
                k = float(pr["input_per_1k"]) / 1000
                sel.update({"estimated_cost_without_morsm": t0in * k, "estimated_cost_with_morsm": t_in * k, "estimated_cost_avoided": (t0in - t_in) * k,
                            "pricing_source": pr.get("source"), "pricing_version": pr.get("version")})
            tel += self._safe_emit("compression_completed", rid, ctx, {"action": action, "T_context_original": m["T_context_original"], "T_context_delivered": m["T_context_delivered"],
                                                                       "compression_ratio": m["T_context_delivered"] / m["T_context_original"] if m["T_context_original"] else None,
                                                                       "L0_verified": m.get("L0_verified")})
            if sel["recovery_tokens_logical"]:
                tel += self._safe_emit("recovery_used", rid, ctx, {"recovery_tokens_logical": sel["recovery_tokens_logical"], "n_chunks": len((m.get("recovery") or {}).get("chunks", []))})
            system, user = b["system"], b["user"]
            out.update({"action": action, "system": system, "user": user, "T_in": t_in, "T_in_baseline": t0in, "saving_pct": 100 * (1 - t_in / t0in), "kind": kind,
                        "ood": bool(d.ood_flag), "mahalanobis": float(d.mahalanobis), "p_pred": p_sel, "fallback": fb_reason, "prompt_sha256": b["prompt_sha256"], "shadow": shadow})
        sel["total_pipeline_ms"] = ms(t_all)
        sel["telemetry_overhead_ms_before_selection"] = tel
        tel += self._safe_emit("action_selected", rid, ctx, sel)
        out["decision_time_ms"] = sel["decision_time_ms"]
        # ---------------- LLM local (opcional)
        if run_llm:
            num_ctx, cap = int(self.static_cfg.get("model_target", {}).get("num_ctx", 24576)), CAP
            tel += self._safe_emit("llm_started", rid, ctx, {"model": model_run, "num_ctx": num_ctx, "cap": cap})
            seed = seed if seed is not None else int(hashlib.sha256(out.get("prompt_sha256", rid).encode()).hexdigest()[:8], 16) % 2_000_000_000 + 1
            res = {"status": "ok", "error": None}
            try:
                LLM.check(lm.get("endpoint", "http://127.0.0.1:11434"), model_run, tuple(lm.get("forbidden_model_suffixes", [":cloud"])))
                r = LLM.chat(system, user, model_run, lm.get("endpoint", "http://127.0.0.1:11434"), num_ctx, cap, seed, float(lm.get("timeout_s", 600)), post=post)
                res.update(r)
            except TimeoutError as e:
                res.update({"status": "timeout", "error": str(e)[:300], "response": None})
            except Exception as e:  # noqa: BLE001  ex.: GPU/servidor indisponível, bloqueio de inferência
                res.update({"status": "error", "error": f"{type(e).__name__}: {e}"[:300], "response": None})
            resp = res.get("response")
            lo = S.tae.length(resp) if (S and resp) else None
            gs = gpu_sample() if (self.cfg["telemetry"].get("sample_gpu") and res["status"] == "ok") else None
            try:
                import psutil
                cpu, ram = psutil.cpu_percent(interval=None), psutil.virtual_memory().used / 2**30
            except Exception:  # noqa: BLE001
                cpu = ram = None
            payload = {k: res.get(k) for k in ("status", "error", "provider_input_tokens", "provider_output_tokens", "provider_total_tokens", "llm_prefill_ms",
                                               "llm_generation_ms", "llm_total_ms", "wall_ms", "tokens_per_second", "finish_reason", "unexpected_provider_fields")}
            payload.update({"physical_input_tokens": None, "physical_output_tokens": None, "physical_total_tokens": None, "logical_output_tokens": lo,
                            "logical_total_tokens": (out.get("T_in") + lo) if (lo is not None and out.get("T_in") is not None) else None,
                            "response_sha256": hashlib.sha256(resp.encode()).hexdigest() if resp else None, "gpu_sample": gs, "cpu_percent": cpu, "ram_used_gb": ram,
                            "energy_wh_est": (gs["power_w"] * res["llm_total_ms"] / 3.6e6) if (gs and res.get("llm_total_ms")) else None})
            if self.cfg["telemetry"].get("store_raw_responses") and resp:
                payload["raw_response_redacted"] = RD.redact(resp)[0]
            tel += self._safe_emit("llm_completed", rid, ctx, payload)
            out["llm"] = {**payload, "response": resp}
        if label is not None:
            tel += self._safe_emit("quality_observed", rid, ctx, {"quality_value": label, "quality_source": label_source or "external", "label_reliable": True})
        out["telemetry_overhead_ms"] = tel
        out["total_ms"] = ms(t_all)
        return out

    def observe(self, request_id: str, value, source: str, reliable: bool = True, origin: str = "real_world") -> None:
        """Rótulo de qualidade observado depois (exact_match, testes, humano…). Probabilidade prevista nunca entra aqui."""
        ev = "user_feedback" if source == "user_feedback" else "quality_observed"
        self._safe_emit(ev, request_id, {**self._ctx(None, origin, "feedback", None, None, None)},
                        {"quality_value": value, "quality_source": source, "label_reliable": reliable})
