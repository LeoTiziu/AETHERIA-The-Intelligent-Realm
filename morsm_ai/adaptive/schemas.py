"""Modos e registros do MORSM-AI Adaptive (v2)."""
from __future__ import annotations

MODES = ("OFF", "SHADOW", "EVALUATION", "CANDIDATE_READY", "PROMOTION_RECOMMENDED", "REJECTED", "ROLLBACK_REQUIRED")
DEFAULT_MODE = "SHADOW"
# modo de operação (o que o runtime faz) × estado do ciclo (onde está o challenger mais recente)
OPERATING = ("OFF", "SHADOW")
CYCLE = ("EVALUATION", "CANDIDATE_READY", "PROMOTION_RECOMMENDED", "REJECTED", "ROLLBACK_REQUIRED")

CHALLENGER_FIELDS = ("version_id", "parent_version", "timestamp", "training_dataset_hash", "dataset", "time_window", "families_train", "families_validation",
                     "features", "hyperparameters", "seed", "calibrator", "hashes", "metrics", "gates", "decision_reason")

GATES = {"G1": "integrity", "G2": "coverage >= 0.90", "G3": "quality LCB >= 0.65", "G4": "NI vs M0 >= -0.05", "G5": "NI vs champion >= -0.05",
         "G6": "economy LCB >= 0.20", "G7": "calibration_error <= 0.05", "G8": "worst_archetype_delta > -0.10", "G9": "OOD safety",
         "G10": "no critical subgroup regression (tier/kind, Δ vs champion > -0.10)", "G11": "no leakage", "G12": "reproducibility"}


def check_record(rec: dict) -> list[str]:
    return [f"falta {k}" for k in CHALLENGER_FIELDS if k not in rec]
