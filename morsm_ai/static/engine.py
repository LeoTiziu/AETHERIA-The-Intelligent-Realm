"""MORSM-AI Static — motor congelado (protocolo mestre §54–§57). NO_AUTOMATIC_RETRAINING, NO_POLICY_MUTATION, NO_THRESHOLD_MUTATION.

Componentes (§55), cada um uma classe pequena sobre o código já validado do projeto:
ContextFeatureExtractor (rsm.features.f1) · ContextRouter (context.detector) · OODDetector (Mahalanobis LW congelado da P11) ·
QualityPredictor (ET ação-condicional congelado da P11) · SpecialistRegistry (só o especialista global: 08B.1-S reteve a P11) ·
TokenAccountingEngine (template de chat exato do tokenizador Qwen2.5 revisão fixa) · MixtureComposer (context.mixture v2) ·
CompressionEngine e RecoveryEngine (context.policy2: L0, L1 estrutural + recovery) · RobustPolicySelector (política do STATIC_CONFIG congelado) ·
FallbackController (OOD → M1; inviável → M0; regra por tipo opcional) · TelemetryLogger (JSONL local, append-only) · VersionRegistry (hashes).
O Static só PREPARA o prompt (system + user) e a decisão; a chamada ao LLM é do cliente. Nenhuma rede é usada.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from morsm_ai.context import detector, mixture, policy2
from morsm_ai.rsm import features as FE
from morsm_ai.static import p11_runtime as PR

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).resolve().parent / "STATIC_CONFIG.json"
TOK_ID, TOK_REV = "Qwen/Qwen2.5-Coder-1.5B-Instruct", "2e1fd397ee46e1388853d2af2c993145b0f1098a"
R_L, B_L = (0.15, 0.25, 0.35), (0.05, 0.15, 0.25)
PTS = {f"P{3 * i + j + 1:02d}": (r, b) for i, r in enumerate(R_L) for j, b in enumerate(B_L)}


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class TokenAccountingEngine:
    def __init__(self):
        from transformers import AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(TOK_ID, revision=TOK_REV, local_files_only=True)
        self.tokenizer_id = f"{TOK_ID}@{TOK_REV[:12]}"

    def ids(self, s: str):
        return self.tok(s, add_special_tokens=False)["input_ids"]

    def length(self, s: str) -> int:
        return len(self.ids(s))

    def chat(self, system: str, user: str) -> int:
        return len(self.tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": user}], tokenize=True, add_generation_prompt=True))


class ContextFeatureExtractor:
    def __init__(self, tae: TokenAccountingEngine):
        self.tae = tae

    def extract(self, context: str, question: str) -> dict:
        return FE.f1(context, question, self.tae.ids)


class ContextRouter:
    def route(self, context: str) -> str:
        return detector.detect(context)["type"]


class SpecialistRegistry:
    """08B.1-S: especialistas não superaram o global (P11_RETAINED). Registro com um único especialista."""
    def __init__(self, p11: dict):
        self.experts = {"global": {"model": "P11_ET_OOD_M1", "sha256": p11["sha256"], "domains": "todos"}}

    def select(self, kind: str) -> str:
        return "global"


class QualityPredictor:
    def __init__(self, p11: dict):
        self.p11 = p11


class OODDetector:
    def __init__(self, p11: dict):
        self.maha, self.thr = p11["obj"]["maha"], p11["obj"]["thr"]

    def score(self, F1: pd.DataFrame) -> float:
        return float(self.maha.dist(F1)[0])


class CompressionEngine:
    @staticmethod
    def build(arm: str, context: str, question: str, kind: str, tl) -> dict:
        return policy2.build(arm, context, question, kind, tl)


RecoveryEngine = CompressionEngine  # o recovery está integrado ao braço Rxx/Bxx do policy2 (sempre ligado); classe-alias por clareza de interface


class MixtureComposer:
    @staticmethod
    def build(beta: float, X, context: str, question: str, kind: str, tl) -> dict:
        return mixture.compose(context, question, kind, tl, beta, tuple(X))


class FallbackController:
    def __init__(self, cfg: dict):
        self.kinds = tuple(cfg.get("fallback_kinds_M0", []))

    def apply(self, action: str, kind: str, ood: bool) -> tuple[str, str | None]:
        if kind in self.kinds:
            return "M0", f"kind {kind} em fallback_kinds_M0"
        return action, ("OOD → M1" if ood and action == "M1" else None)


class TelemetryLogger:
    def __init__(self, path: Path | None):
        self.path = path

    def log(self, rec: dict) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


class VersionRegistry:
    def __init__(self, cfg: dict):
        self.cfg = cfg

    def verify(self) -> dict:
        bad = {p: h for p, h in self.cfg["hashes"].items() if not (ROOT / p).exists() or sha_file(ROOT / p) != h}
        if bad:
            raise RuntimeError(f"STATIC íntegro? NÃO — arquivos alterados: {list(bad)[:5]}")
        return {"version": self.cfg["version"], "ok": True, "n_files": len(self.cfg["hashes"])}


@dataclass
class Decision:
    version: str
    policy: str
    action: str
    kind: str
    ood_score: float | None
    ood: bool
    fallback: str | None
    p_pred: float | None
    T_in_baseline: int
    T_in: int
    saving_pct: float
    system: str
    user: str
    prompt_sha256: str
    tokenizer: str
    latency_s: float

    def public(self) -> dict:
        d = dict(self.__dict__)
        return d


class MorsmStatic:
    def __init__(self, config: Path = CONFIG, telemetry: Path | None = None, verify: bool = True):
        self.cfg = json.loads(Path(config).read_text(encoding="utf-8"))
        self.registry = VersionRegistry(self.cfg)
        if verify:
            self.registry.verify()
        self.tae = TokenAccountingEngine()
        self.fx = ContextFeatureExtractor(self.tae)
        self.router = ContextRouter()
        p11 = PR.load_p11(ROOT / self.cfg["p11_path"], self.cfg["p11_sha256"])
        self.p11 = p11
        self.specialists = SpecialistRegistry(p11)
        self.qp, self.ood = QualityPredictor(p11), OODDetector(p11)
        self.fallback = FallbackController(self.cfg)
        self.telemetry = TelemetryLogger(telemetry or (Path(os.environ["MORSM_STATIC_TELEMETRY"]) if os.environ.get("MORSM_STATIC_TELEMETRY") else None))

    def _render(self, action: str, context: str, question: str, kind: str) -> dict:
        tl = self.tae.length
        if action.startswith("MX"):
            mx = self.cfg["mixtures"][action]
            return MixtureComposer.build(mx["beta"], mx["X"], context, question, kind, tl)
        arm = action if action in ("M0", "M1") else f"R{int(round(PTS[action][0] * 100)):02d}B{int(round(PTS[action][1] * 100)):02d}"
        return CompressionEngine.build(arm, context, question, kind, tl)

    def decide(self, context: str, question: str, policy: str | None = None) -> Decision:
        t0 = time.perf_counter()
        policy = policy or self.cfg["robust_control_policy"]
        kind = self.router.route(context)
        F1 = pd.DataFrame([{"case_id": "q", **self.fx.extract(context, question)}])
        ood_score, ood, p_pred, fb = None, False, None, None
        if policy in ("P11", "P11G"):
            A = []
            for a in PR.ACTIONS:
                b = self._render(a, context, question, kind)
                A.append({"case_id": "q", "action": a, "T_in": self.tae.chat(b["system"], b["user"])})
            D = PR.decide(self.p11, F1, pd.DataFrame(A)).iloc[0]
            action, ood_score, ood, p_pred = D.acao_P11, D.mahalanobis, bool(D.ood_flag), D.p_pred
            if ood:
                fb = "OOD → M1"
            elif D.fallback_M0:
                fb = "nenhuma ação viável → M0"
            if policy == "P11G":
                action2, why = self.fallback.apply(action, kind, ood)
                if action2 != action:
                    action, fb = action2, why
        elif policy in ("M0", "M1") or policy.startswith("MX"):
            action = policy
            ood_score = self.ood.score(F1)
            ood = ood_score > self.ood.thr
        else:
            raise ValueError(f"política desconhecida: {policy}")
        b = self._render(action, context, question, kind)
        base = self._render("M0", context, question, kind)
        t_in, t0in = self.tae.chat(b["system"], b["user"]), self.tae.chat(base["system"], base["user"])
        d = Decision(self.cfg["version"], policy, action, kind, ood_score, ood, fb, p_pred, t0in, t_in, 100 * (1 - t_in / t0in), b["system"], b["user"], b["prompt_sha256"],
                     self.tae.tokenizer_id, time.perf_counter() - t0)
        self.telemetry.log({"utc": utc(), **{k: v for k, v in d.public().items() if k not in ("system", "user")}, "model_target": self.cfg.get("model_target")})
        return d
