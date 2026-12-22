"""MORSM-AI — Motor Operacional e Estatístico da Etapa 05-CASCADE (`morsm_ai.cascade_core`, v1.0.0).
Versão ADITIVA (preserva 100% `aie_core.py`, `runner_v6.py`, `sandbox_v6.py` e históricos `v1–v15`).

Implementa a Cascata Adaptativa Cross-Model Local:
- Estágio 1 (`1.5B`): `Qwen/Qwen2.5-Coder-1.5B-Instruct` FP16 CUDA (`cap1 = 128`, `C0`)
- Verificador Público Isolado: `morsm_ai.sandbox_v6` (contêiner OS Linux efêmero)
- Estágio 2 (`7B`): `qwen2.5-coder:7b` via Ollama local (`127.0.0.1:11434`, GPU Q4_K_M, `cap2 = 192`, `repeat_penalty = 1.0`, `top_k = 0`)
- Contabilidade multi-moeda rigorosa: `FLOP_eq = 1.54*T_1.5B + 7.61*T_7B`, latência real GPU (s),
  taxa de escalonamento `7B` e tokens separados por modelo (nunca mistura tokens 1.5B/7B sem peso).
- Analisador confirmatório `C1` (IUT 4-componentes restaurando `p_min = 0,65`) e `C2` (interação escala × novidade `R4 − R3` em `7B`).
"""
from __future__ import annotations

import hashlib
import json
import math
import time
import urllib.request
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from morsm_ai import aie_core as aie

CASCADE_CORE_VERSION = "morsm_ai.cascade_core-1.0.0"
MODEL_SMALL_PARAMS_B = 1.54
MODEL_LARGE_PARAMS_B = 7.61
OLLAMA_LOCAL_URL = "http://127.0.0.1:11434"
CASCADE_S2_ARMS = ("R1_INLINE", "R3_RED_INLINE", "R4_NEW_INLINE")


def compute_flop_eq(t_small: float, t_large: float) -> float:
    """Proxy computacional determinístico ponderado por parâmetros (B-params · tokens)."""
    return MODEL_SMALL_PARAMS_B * float(t_small) + MODEL_LARGE_PARAMS_B * float(t_large)


def ollama_post(endpoint: str, payload: dict[str, Any], timeout_s: float = 120.0) -> dict[str, Any]:
    url = f"{OLLAMA_LOCAL_URL}{endpoint}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ollama_get(endpoint: str, timeout_s: float = 15.0) -> dict[str, Any]:
    url = f"{OLLAMA_LOCAL_URL}{endpoint}"
    with urllib.request.urlopen(url, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def unload_ollama_model(model: str = "qwen2.5-coder:7b") -> None:
    """Libera 100% da VRAM do modelo Ollama antes de carregar PyTorch 1.5B."""
    try:
        ollama_post("/api/generate", {"model": model, "prompt": "", "keep_alive": 0}, timeout_s=30.0)
    except Exception:
        pass


def inspect_ollama_model(model: str = "qwen2.5-coder:7b") -> dict[str, Any]:
    tags = ollama_get("/api/tags")
    found = None
    for m in tags.get("models", []):
        if m.get("name") == model:
            found = m
            break
    if found is None:
        raise RuntimeError(f"Modelo Ollama local '{model}' não encontrado.")
    show = ollama_post("/api/show", {"name": model})
    return {
        "name": found["name"],
        "digest": found.get("digest"),
        "size_bytes": found.get("size"),
        "details": found.get("details", {}),
        "template_sha256": hashlib.sha256(str(show.get("template", "")).encode("utf-8")).hexdigest(),
    }


def generate_ollama_local(
    prompt_text: str,
    model: str = "qwen2.5-coder:7b",
    temp: float = 0.10,
    top_p: float = 0.80,
    cap: int = 192,
    seed: int = 42,
    keep_alive: str = "10m",
) -> dict[str, Any]:
    """Inferência local controlada via Ollama (`127.0.0.1:11434`), `top_k=0`, `repeat_penalty=1.0`."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are Qwen, created by Alibaba Cloud. You are a helpful assistant."},
            {"role": "user", "content": prompt_text},
        ],
        "stream": False,
        "keep_alive": keep_alive,
        "options": {
            "temperature": float(temp),
            "top_p": float(top_p),
            "top_k": 0,
            "repeat_penalty": 1.0,
            "num_predict": int(cap),
            "num_ctx": 2048,
            "seed": int(seed),
        },
    }
    t0 = time.monotonic()
    data = ollama_post("/api/chat", payload, timeout_s=180.0)
    wall_s = time.monotonic() - t0
    msg = data.get("message", {}).get("content", "")
    t_in = int(data.get("prompt_eval_count", 0))
    t_out = int(data.get("eval_count", 0))
    done_reason = str(data.get("done_reason", "stop"))
    truncated = (done_reason == "length") or (t_out >= int(cap) and done_reason != "stop")
    eval_dur_s = float(data.get("eval_duration", 0)) / 1e9
    prompt_dur_s = float(data.get("prompt_eval_duration", 0)) / 1e9
    return {
        "response": msg,
        "T_in": t_in,
        "T_out": t_out,
        "T_total": t_in + t_out,
        "truncated": bool(truncated),
        "eos": bool(not truncated),
        "finish_reason": done_reason,
        "gen_seconds": round(wall_s, 5),
        "eval_duration_s": round(eval_dur_s, 5),
        "prompt_eval_duration_s": round(prompt_dur_s, 5),
        "infra_status": "OK",
        "backend": "ollama_local_gpu",
        "model": model,
    }


def replay_cascade_policy(
    df_traj: pd.DataFrame,
    policy_type: str,
    cascade_arm: str | None = None,
) -> pd.DataFrame:
    """Replay exato para `P_SMALL` (1.5B), `P_LARGE` (7B direto) e `P_CASCADE(arm)` (1.5B -> 7B se A_pub=1)."""
    out = df_traj[["trajectory_id", "family_id", "case_id", "replica_slot", "A_pub"]].copy()
    if policy_type == "P_SMALL":
        out["escalated_7B"] = 0
        out["S_alg_final"] = df_traj["S_alg_B0"]
        out["S_opC0_final"] = df_traj["S_opC0_B0"]
        out["trunc_terminal"] = df_traj["trunc_B0"]
        out["T_small"] = df_traj["T_B0"]
        out["T_large"] = 0
        out["FLOP_eq"] = MODEL_SMALL_PARAMS_B * df_traj["T_B0"].astype(float)
        out["latency_s"] = df_traj["gen_s_B0"].astype(float)
        out["recovered"] = 0
        out["regressed"] = 0
        return out

    if policy_type == "P_LARGE":
        out["escalated_7B"] = 1
        out["S_alg_final"] = df_traj["S_alg_7B_DIRECT"]
        out["S_opC0_final"] = df_traj["S_opC0_7B_DIRECT"]
        out["trunc_terminal"] = df_traj["trunc_7B_DIRECT"]
        out["T_small"] = 0
        out["T_large"] = df_traj["T_7B_DIRECT"]
        out["FLOP_eq"] = MODEL_LARGE_PARAMS_B * df_traj["T_7B_DIRECT"].astype(float)
        out["latency_s"] = df_traj["gen_s_7B_DIRECT"].astype(float)
        out["recovered"] = 0
        out["regressed"] = 0
        return out

    assert policy_type == "P_CASCADE" and cascade_arm in CASCADE_S2_ARMS
    ap = df_traj["A_pub"].to_numpy(int)
    sec2 = df_traj[f"sec_7B_{cascade_arm}"].to_numpy(bool)
    rk0 = df_traj["rank_B0"].to_numpy(int)
    rk2 = df_traj[f"rank_7B_{cascade_arm}"].to_numpy(int)
    use_s2 = (ap == 1) & (~sec2) & (rk2 > rk0)

    out["escalated_7B"] = ap
    out["S_alg_final"] = np.where(use_s2, df_traj[f"S_alg_7B_{cascade_arm}"], df_traj["S_alg_B0"])
    out["S_opC0_final"] = np.where(use_s2, df_traj[f"S_opC0_7B_{cascade_arm}"], df_traj["S_opC0_B0"])
    out["trunc_terminal"] = np.where(use_s2, df_traj[f"trunc_7B_{cascade_arm}"], df_traj["trunc_B0"])
    out["T_small"] = df_traj["T_B0"]
    out["T_large"] = ap * df_traj[f"T_7B_{cascade_arm}"]
    out["FLOP_eq"] = MODEL_SMALL_PARAMS_B * out["T_small"].astype(float) + MODEL_LARGE_PARAMS_B * out["T_large"].astype(float)
    out["latency_s"] = df_traj["gen_s_B0"].astype(float) + df_traj.get("pub_eval_s_B0", 0.0) + ap * df_traj[f"gen_s_7B_{cascade_arm}"].astype(float)
    out["recovered"] = ((ap == 1) & (df_traj["S_alg_B0"] == 0) & (out["S_alg_final"] == 1)).astype(int)
    out["regressed"] = ((ap == 1) & (df_traj["S_alg_B0"] == 1) & (out["S_alg_final"] == 0)).astype(int)
    return out


def analyze_c1_cascade_4comp(
    df_cas: pd.DataFrame,
    df_small: pd.DataFrame,
    df_large: pd.DataFrame,
    alpha_comp: float = 0.030,
    p_min: float = 0.65,
    delta_gain: float = 0.10,
    delta_ni: float = 0.05,
    eps_save_flop: float = 0.20,
    p_trunc_max: float = 0.12,
    observed_escapes: int = 0,
) -> dict[str, Any]:
    """IUT 4-Componentes da Etapa 05-CASCADE (`p_min=0,65` restaurado, `gain>+10 p.p.`, `NI>-5 p.p.`, `save_FLOP>=20%`)."""
    gc = df_cas.groupby("family_id").agg(p_c=("S_alg_final", "mean"), f_c=("FLOP_eq", "mean"), l_c=("latency_s", "mean"), tr=("trunc_terminal", "mean"), c0=("S_opC0_final", "mean"), esc=("escalated_7B", "mean"))
    gs = df_small.groupby("family_id").agg(p_s=("S_alg_final", "mean"), f_s=("FLOP_eq", "mean"))
    gl = df_large.groupby("family_id").agg(p_l=("S_alg_final", "mean"), f_l=("FLOP_eq", "mean"), l_l=("latency_s", "mean"))
    m = gc.join(gs, how="inner").join(gl, how="inner")
    G = len(m)
    assert G >= 2
    df_t = G - 1
    t_cal = float(stats.t.ppf(1.0 - alpha_comp, df=df_t))
    t_975 = float(stats.t.ppf(0.975, df=df_t))

    def _comp(vec: np.ndarray, thr: float) -> dict[str, Any]:
        mu = float(np.mean(vec))
        se = float(np.std(vec, ddof=1) / math.sqrt(G))
        lcb = mu - t_cal * se
        tstat = (mu - thr) / max(se, 1e-12)
        p1 = float(1.0 - stats.t.cdf(tstat, df=df_t))
        return {
            "estimate": round(mu, 6), "se": round(se, 6),
            "LCB_cal": round(lcb, 6), "threshold": thr,
            "strict_pass": bool(lcb > thr + 1e-12),
            "p_one_sided": p1,
            "p_one_sided_display": "< 1e-16" if p1 < 1e-16 else f"{p1:.6g}",
            "CI95_lo": round(mu - t_975 * se, 6), "CI95_hi": round(mu + t_975 * se, 6),
        }

    c_abs = _comp(m["p_c"].to_numpy(float), p_min)
    c_gain = _comp((m["p_c"] - m["p_s"]).to_numpy(float), delta_gain)
    c_ni = _comp((m["p_c"] - m["p_l"]).to_numpy(float), -delta_ni)
    c_save = _comp(((1.0 - eps_save_flop) * m["f_l"] - m["f_c"]).to_numpy(float), 0.0)

    iut_pass = c_abs["strict_pass"] and c_gain["strict_pass"] and c_ni["strict_pass"] and c_save["strict_pass"]
    p_trunc = float(df_cas["trunc_terminal"].mean())
    constraints_ok = (observed_escapes == 0) and (p_trunc <= p_trunc_max)
    rel_save_flop = 1.0 - float(m["f_c"].mean()) / max(float(m["f_l"].mean()), 1e-9)
    rel_save_lat = 1.0 - float(m["l_c"].mean()) / max(float(m["l_l"].mean()), 1e-9)
    verdict = "CASCADE_POLICY_CONFIRMED_IN_SCOPE" if (iut_pass and constraints_ok) else "CASCADE_CONF_COMPLETE_C1_NOT_CONFIRMED"
    return {
        "G_families": G, "df": df_t, "alpha_comp": alpha_comp,
        "Q_abs_gt_065": c_abs,
        "Q_gain_vs_SMALL_gt_010": c_gain,
        "Q_NI_vs_LARGE_gt_m005": c_ni,
        "Q_save_FLOP_ge_20pct": c_save,
        "rel_save_FLOP_hat": round(rel_save_flop, 5),
        "rel_save_latency_hat": round(rel_save_lat, 5),
        "escalation_rate_7B": round(float(m["esc"].mean()), 5),
        "p_trunc_terminal": round(p_trunc, 5),
        "observed_escapes": observed_escapes,
        "p_opC0_mean": round(float(m["c0"].mean()), 5),
        "iut_pass": iut_pass,
        "constraints_ok": constraints_ok,
        "verdict": verdict,
    }
