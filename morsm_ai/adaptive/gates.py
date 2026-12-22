"""Gates G1–G12 do challenger (§16 do prompt de upgrade). Todos precisam passar para PROMOTION_RECOMMENDED; mesmo assim não há promoção automática.
G2–G9 reusam `monitor.promotion_gates` (mesmas definições do 13-ADAPTIVE: LCB95 por bootstrap de famílias; calibração = |média(Y − p)|)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from morsm_ai.adaptive import monitor as MON

SUBGROUP_HARM = -0.10


def evaluate(V: pd.DataFrame, integrity: dict, leakage: dict, repro: dict, seed: int = 20280701) -> tuple[dict, dict]:
    base, m = MON.promotion_gates(V, seed=seed)
    g = {"G1_integrity": "PASS" if integrity.get("ok") else "FAIL",
         "G2_coverage": base["robustness_gate"], "G3_quality_lcb": base["quality_gate"],
         "G4_ni_vs_M0": "PASS" if m["lcb_d_vs_M0"] >= -MON.DELTA else "FAIL", "G5_ni_vs_champion": "PASS" if m["lcb_d_vs_champion"] >= -MON.DELTA else "FAIL",
         "G6_economy_lcb": base["economy_gate"], "G7_calibration": base["calibration_gate"], "G8_worst_archetype": base["worst_domain_gate"], "G9_ood_safety": base["OOD_gate"]}
    E = V[V.evaluable & V.Y_cp.notna()]
    sub = {}
    for col in ("tier", "kind_detected"):
        if col in E:
            for k, gg in E.groupby(col):
                sub[f"{col}={k}"] = float((gg.Y_ch - gg.Y_cp).mean())
    worst = min(sub.values()) if sub else 0.0
    g["G10_subgroups"] = "PASS" if worst > SUBGROUP_HARM else "FAIL"
    g["G11_no_leakage"] = "PASS" if leakage.get("ok") else "FAIL"
    g["G12_reproducibility"] = "PASS" if repro.get("ok") else "FAIL"
    m = {**m, "subgroup_delta_vs_champion": sub, "worst_subgroup": min(sub, key=sub.get) if sub else None, "worst_subgroup_delta": worst,
         "integrity": integrity, "leakage": leakage, "reproducibility": repro}
    return g, m


def decision(gates: dict) -> str:
    return "PROMOTION_RECOMMENDED" if all(v == "PASS" for v in gates.values()) else "REJECTED"
