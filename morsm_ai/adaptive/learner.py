"""Orquestração do Adaptive em modo seguro: estado, bootstrap do registro, drift, treino de challenger (subprocesso), recomendação.
Nunca promove: PROMOTION_RECOMMENDED só gera PROMOTION_RECOMMENDATION.md e aguarda decisão humana (nova versão do Static)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

from morsm_ai.adaptive import drift as DR
from morsm_ai.adaptive.registry import Registry, sha_bytes
from morsm_ai.adaptive.schemas import DEFAULT_MODE, MODES

LOC = Path(__file__).resolve().parents[2]
P11 = LOC / "runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models/P11_FROZEN.joblib"
H13 = LOC / "runs/MORSM_MASTER_CONTINUATION/13_ADAPTIVE"


def utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Adaptive:
    def __init__(self, telemetry_root: str | Path, store=None):
        self.troot = Path(telemetry_root)
        self.dir = self.troot / "registry" / "adaptive"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.reg = Registry(self.dir)
        self.state_p = self.dir / "state.json"
        self.store = store

    # ------------------------------------------------------------ estado
    def state(self) -> dict:
        if not self.state_p.exists():
            return {"mode": DEFAULT_MODE, "champion": self.reg.champion(), "shadow_challenger": None, "cycle_state": None, "last_cycle_utc": None}
        return json.loads(self.state_p.read_text(encoding="utf-8"))

    def _save(self, st: dict, why: str) -> None:
        if st["mode"] not in MODES:
            raise ValueError(st["mode"])
        tmp = self.state_p.with_suffix(".tmp")
        tmp.write_text(json.dumps({**st, "updated_utc": utc(), "reason": why}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.state_p)
        with open(self.dir / "state_history.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"utc": utc(), **st, "reason": why}, ensure_ascii=False) + "\n")

    def set_mode(self, mode: str, why: str) -> dict:
        mode = mode.upper()
        if mode not in ("OFF", "SHADOW"):
            raise ValueError("modo de operação só OFF ou SHADOW (os demais são estados do ciclo)")
        st = self.state()
        st["mode"] = mode
        self._save(st, why)
        return st

    # ------------------------------------------------------------ bootstrap
    def init(self) -> dict:
        if self.reg.champion() is None:
            old = Registry(H13 / "registry").versions()
            c1 = {k: v for k, v in old["champion_v1"].items() if k != "artifacts"}
            self.reg.register({**c1, "approval_state": "CHAMPION"}, artifacts={"model": P11})
            c2 = {k: v for k, v in old["challenger_v2"].items() if k != "artifacts"}
            self.reg.register({**c2, "approval_state": "CHALLENGER", "metrics": {"fonte": "13-ADAPTIVE (histórico importado)"}},
                              artifacts={"model": H13 / "models" / "challenger_v2.joblib"})
            res = json.loads((H13 / "analysis" / "ADAPTIVE_CYCLE_RESULT.json").read_text(encoding="utf-8"))
            self.reg.reject("challenger_v2", res["gates"])
        if not self.state_p.exists():
            self._save({"mode": DEFAULT_MODE, "champion": self.reg.champion(), "shadow_challenger": None, "cycle_state": "REJECTED", "last_cycle_utc": None,
                        "last_challenger": "challenger_v2"}, "bootstrap do upgrade: SHADOW por padrão; histórico do 13-ADAPTIVE importado")
        return self.status()

    def status(self) -> dict:
        v = self.reg.versions()
        return {"state": self.state(), "champion": self.reg.champion(), "versions": {k: x["approval_state"] for k, x in v.items()},
                "champion_integro": self.reg.verify(self.reg.champion()) if self.reg.champion() else None}

    # ------------------------------------------------------------ drift
    def drift(self, ref_origin: str = "replay", cur_origin: str = "benchmark", emit=None) -> dict:
        snap = self.troot / "snapshots" / "reference_features_champion_v1.csv"
        ref_f = pd.read_csv(snap) if snap.exists() else pd.DataFrame()
        R = self.store.query("SELECT * FROM requests")
        F = self.store.query("SELECT request_id, features_json FROM features")
        F = F.merge(R[["request_id", "origin"]], on="request_id")
        cur_f = pd.DataFrame([json.loads(x) for x in F[F.origin == cur_origin].features_json]) if len(F) else pd.DataFrame()
        cols = list(ref_f.columns.intersection(cur_f.columns)) if len(ref_f) and len(cur_f) else []
        rep = DR.report(ref_f, cur_f, cols, R[R.origin == ref_origin], R[R.origin == cur_origin])
        rep.update({"ref_features": str(snap.relative_to(LOC)) if snap.exists() else None, "ref_origin": ref_origin, "cur_origin": cur_origin})
        if emit:
            emit("adaptive_drift_check", "system", {"origin": "replay"}, {"report": rep})
        return rep

    # ------------------------------------------------------------ challenger
    def train_challenger(self, version_id: str, forbid_prefix: list[str] | None = None, emit=None) -> dict:
        st = self.state()
        if st["mode"] == "OFF":
            raise RuntimeError("Adaptive em OFF")
        cmd = [sys.executable, "-m", "morsm_ai.adaptive.challenger", "--version-id", version_id, "--parent", self.reg.champion(), "--telemetry-root", str(self.troot)]
        for p in forbid_prefix or []:
            cmd += ["--forbid-prefix", p]
        r = subprocess.run(cmd, cwd=LOC, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"treino falhou: {r.stderr[-1500:]}")
        res = json.loads((self.dir / "cycles" / version_id / "CYCLE_RESULT.json").read_text(encoding="utf-8"))
        rec = self.reg.versions()[version_id]
        if emit:
            emit("challenger_trained", "system", {"origin": "replay"}, {"version_id": version_id, "record": {k: rec[k] for k in ("dataset", "hyperparameters", "seed", "calibrator", "hashes")}})
            emit("challenger_replayed", "system", {"origin": "replay"}, {"version_id": version_id, "metrics": res["metrics"]})
            emit("promotion_gate_evaluated", "system", {"origin": "replay"}, {"version_id": version_id, "gates": res["gates"], "state": res["state"]})
        st.update({"cycle_state": res["state"], "last_cycle_utc": utc(), "last_challenger": version_id,
                   "shadow_challenger": {"version_id": version_id, "path": res["model"], "sha256": res["model_sha256"]} if res["state"] == "PROMOTION_RECOMMENDED" else None})
        self._save(st, f"ciclo {version_id}: {res['state']}")
        self.recommend()
        return res

    def recommend(self) -> Path:
        st = self.state()
        vid = st.get("last_challenger")
        rec = self.reg.versions().get(vid, {})
        g = rec.get("gates") or {}
        ok = st.get("cycle_state") == "PROMOTION_RECOMMENDED"
        m = rec.get("metrics") or {}
        lines = [f"# PROMOTION_RECOMMENDATION — {vid}", "", f"- Gerado (UTC): {utc()}", f"- Champion atual: `{self.reg.champion()}`",
                 f"- Estado do ciclo: **{st.get('cycle_state')}**", f"- Recomendação: **{'PROMOVER APÓS APROVAÇÃO HUMANA' if ok else 'NÃO PROMOVER'}**",
                 "- Promoção automática: desativada (auto_promote=false). A promoção exige decisão humana registrada em `decisions/` e uma nova versão do Static.",
                 "", "## Gates", "", "| Gate | Resultado |", "|---|---|"] + [f"| {k} | {v} |" for k, v in g.items()]
        if m:
            lines += ["", "## Métricas de validação (lote B, replay)", "", "| Métrica | Valor |", "|---|---|"] + \
                     [f"| {k} | {v:.4f} |" if isinstance(v, float) else f"| {k} | {v} |" for k, v in m.items() if not isinstance(v, (dict, list))]
        lines += ["", f"Motivo: {rec.get('decision_reason')}"]
        p = self.dir / "PROMOTION_RECOMMENDATION.md"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return p

    def rollback_dry_run(self) -> dict:
        cur = self.reg.champion()
        tgt = self.reg.versions()[cur].get("rollback_target")
        return {"champion": cur, "rollback_target": tgt, "target_integro": bool(tgt and self.reg.verify(tgt)), "dry_run": True,
                "nota": "champion_v1 é a raiz (sem alvo de rollback); rollback do Static é por `morsm rollback --to <versão>`"}

    def model_sha(self, vid: str) -> str:
        return sha_bytes(Path(self.reg.versions()[vid]["artifacts"]["model"]["path"]).read_bytes())
