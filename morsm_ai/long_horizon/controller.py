"""Token Budget Controller: estado → orçamentos e modo da próxima chamada.

Entradas: current_state (features observáveis em tempo de execução — nunca o gabarito), next_action, model_limits, session_budget,
quality_risk (opcional, modelo do Adaptive em shadow), retention_risk, ood (SessionOOD.score).
Saídas: context_budget, output_budget, retrieval_budget, compression_action, checkpoint_action, policy_mode e a decisão registrada.
Regra: OOD alto → CONSERVATIVE (sem economia agressiva); risco previsto alto → QUALITY; senão o modo congelado da configuração.
"""
from __future__ import annotations

from morsm_ai.long_horizon.config import prompt_ceiling
from morsm_ai.long_horizon.memory import decision

STATE_FEATURES = ("step", "context_tokens_current", "session_tokens_cumulative", "n_events", "n_files_live", "files_read", "dedup_ratio",
                  "compression_ratio", "critical_fact_count", "context_churn", "checkpoint_age", "retrieval_tokens_prev", "q_recent")


class BudgetController:
    def __init__(self, cfg: dict, ood=None, risk_model=None, risk_threshold: float | None = None):
        self.cfg, self.ood, self.risk_model, self.risk_threshold = cfg, ood, risk_model, risk_threshold

    def decide(self, state: dict, next_action: str = "answer", session_budget: int | None = None, quality_risk: float | None = None,
               retention_risk: float | None = None) -> dict:
        base = self.cfg["context"]["mode"]
        mode, reason, ood = base, "modo congelado da configuração", None
        if self.ood is not None:
            ood = self.ood.score({k: state[k] for k in self.ood.cols})
            if ood["ood_flag"] and self.cfg["safety"]["conservative_on_ood"]:
                mode, reason = "conservative", f"OOD: D={ood['mahalanobis_distance']:.2f} > limiar {self.ood.thr:.2f}"
        if mode != "conservative" and quality_risk is not None and self.risk_threshold is not None and quality_risk > self.risk_threshold:
            mode, reason = "quality", f"risco previsto {quality_risk:.2f} > {self.risk_threshold:.2f}"
        if session_budget is not None and state["session_tokens_cumulative"] >= session_budget and mode != "conservative":
            mode, reason = "economy", "orçamento da sessão atingido"
        b = dict(self.cfg["modes"][mode])
        ceiling = prompt_ceiling(self.cfg)
        interval = int(self.cfg["context"]["checkpoint_interval"])
        out = {"policy_mode": mode, "context_budget": min(ceiling, b["hot_budget"] + b["warm_budget"] + b["retrieval_budget"]),
               "output_budget": int(self.cfg["provider"]["output_cap"]), "retrieval_budget": b["retrieval_budget"], "hot_budget": b["hot_budget"],
               "warm_budget": b["warm_budget"], "compression_action": "lossless" if self.cfg["context"]["compress_lossless"] else "none",
               "checkpoint_action": bool(state["step"] > 0 and state["step"] % interval == 0), "ood": ood, "quality_risk": quality_risk,
               "retention_risk": retention_risk, "next_action": next_action, "model_limit_prompt": ceiling}
        out["decision"] = decision("CONSERVATIVE" if mode == "conservative" else "MODE", reason,
                                   {"mode": mode, "base": base, **({"ood_distance": round(ood["mahalanobis_distance"], 3)} if ood else {})}, 0,
                                   risk=quality_risk, confidence=1.0)
        return out
