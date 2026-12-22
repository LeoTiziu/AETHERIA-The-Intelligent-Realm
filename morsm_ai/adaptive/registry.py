"""MORSM-AI Adaptive — registro de versões (§62, §66, §68). Append-only; o champion nunca é sobrescrito; rollback por ponteiro; nada é apagado."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("version_id", "parent_version", "timestamp", "training_dataset_hash", "feature_schema_hash", "model_hash", "policy_hash", "mixture_hash", "OOD_hash",
          "metrics", "approval_state", "rollback_target")
STATES = ("CHAMPION", "CHALLENGER", "REJECTED", "RETIRED_CHAMPION")


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_obj(o) -> str:
    return sha_bytes(json.dumps(o, sort_keys=True, ensure_ascii=False, default=str).encode())


class Registry:
    """versions.jsonl (eventos append-only) + CHAMPION (ponteiro). O estado de uma versão é o do seu último evento."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.log = self.root / "versions.jsonl"
        self.ptr = self.root / "CHAMPION"

    def _events(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines() if x.strip()] if self.log.exists() else []

    def _append(self, ev: dict) -> None:
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False, default=str) + "\n")

    def versions(self) -> dict[str, dict]:
        v = {}
        for e in self._events():
            if e["event"] == "register":
                v[e["record"]["version_id"]] = dict(e["record"])
            else:
                v[e["version_id"]]["approval_state"] = e["state"]
        return v

    def champion(self) -> str | None:
        return self.ptr.read_text(encoding="utf-8").strip() if self.ptr.exists() else None

    def register(self, record: dict, artifacts: dict[str, Path] | None = None) -> dict:
        missing = [k for k in FIELDS if k not in record]
        if missing:
            raise ValueError(f"campos ausentes: {missing}")
        if record["version_id"] in self.versions():
            raise ValueError("version_id já existe (versões são imutáveis)")
        if record["approval_state"] not in ("CHAMPION", "CHALLENGER"):
            raise ValueError("registro inicial só como CHAMPION (bootstrap) ou CHALLENGER")
        if record["approval_state"] == "CHAMPION" and self.champion() is not None:
            raise ValueError("já existe champion; um novo só entra por promote()")
        rec = dict(record)
        rec["artifacts"] = {k: {"path": str(p), "sha256": sha_bytes(Path(p).read_bytes())} for k, p in (artifacts or {}).items()}
        self._append({"utc": utc(), "event": "register", "record": rec})
        if rec["approval_state"] == "CHAMPION":
            self.ptr.write_text(rec["version_id"], encoding="utf-8")
        return rec

    def verify(self, version_id: str) -> bool:
        rec = self.versions()[version_id]
        return all(Path(a["path"]).exists() and sha_bytes(Path(a["path"]).read_bytes()) == a["sha256"] for a in rec["artifacts"].values())

    def promote(self, version_id: str, gates: dict) -> None:
        if not gates or not all(v == "PASS" for v in gates.values()):
            raise PermissionError(f"promoção recusada: gates {gates}")
        v = self.versions()
        if v[version_id]["approval_state"] != "CHALLENGER" or not self.verify(version_id):
            raise PermissionError("só um CHALLENGER íntegro pode ser promovido")
        old = self.champion()
        self._append({"utc": utc(), "event": "state", "version_id": old, "state": "RETIRED_CHAMPION"})
        self._append({"utc": utc(), "event": "state", "version_id": version_id, "state": "CHAMPION", "gates": gates})
        self.ptr.write_text(version_id, encoding="utf-8")

    def mark(self, version_id: str, state: str, info: dict | None = None) -> None:
        """Estados do ciclo (EVALUATION, CANDIDATE_READY, PROMOTION_RECOMMENDED) sem alterar o champion; append-only."""
        if state not in ("EVALUATION", "CANDIDATE_READY", "PROMOTION_RECOMMENDED", "ROLLBACK_REQUIRED"):
            raise ValueError(state)
        self._append({"utc": utc(), "event": "state", "version_id": version_id, "state": state, **(info or {})})

    def reject(self, version_id: str, gates: dict) -> None:
        self._append({"utc": utc(), "event": "state", "version_id": version_id, "state": "REJECTED", "gates": gates})

    def rollback(self) -> str:
        cur = self.champion()
        tgt = self.versions()[cur]["rollback_target"]
        if not tgt or not self.verify(tgt):
            raise RuntimeError("rollback sem alvo íntegro")
        self._append({"utc": utc(), "event": "state", "version_id": cur, "state": "RETIRED_CHAMPION", "motivo": "rollback"})
        self._append({"utc": utc(), "event": "state", "version_id": tgt, "state": "CHAMPION", "motivo": "rollback"})
        self.ptr.write_text(tgt, encoding="utf-8")
        return tgt
