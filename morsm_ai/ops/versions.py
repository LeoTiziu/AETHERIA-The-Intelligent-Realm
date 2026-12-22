"""Versões do MORSM-AI Static: cada versão é um diretório imutável `morsm_ai/static/versions/<semver>/STATIC_CONFIG.json`.
O ponteiro `ACTIVE.json` é o único estado mutável; toda troca (ativação/rollback) é registrada em registry/static_versions.jsonl (append-only)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _rel(p: Path) -> str:
    try:
        return str(Path(p).relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p)


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class StaticVersions:
    def __init__(self, versions_dir: str | Path, registry_dir: str | Path):
        self.dir = Path(versions_dir)
        self.reg = Path(registry_dir) / "static_versions.jsonl"
        self.reg.parent.mkdir(parents=True, exist_ok=True)

    def config_path(self, ver: str) -> Path:
        return self.dir / ver / "STATIC_CONFIG.json"

    def list(self) -> list[str]:
        key = lambda v: tuple(int(x) for x in v.split("."))  # noqa: E731
        return sorted((p.name for p in self.dir.iterdir() if (p / "STATIC_CONFIG.json").exists()), key=key)

    def config(self, ver: str) -> dict:
        return json.loads(self.config_path(ver).read_text(encoding="utf-8"))

    def pointer(self) -> dict:
        p = self.dir / "ACTIVE.json"
        if not p.exists():
            raise RuntimeError("ACTIVE.json ausente: nenhuma versão ativa")
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("active") not in self.list():
            raise RuntimeError(f"ACTIVE.json aponta para versão inexistente: {d.get('active')}")
        return d

    def active(self) -> str:
        return self.pointer()["active"]

    def verify(self, ver: str) -> dict:
        """Confere o SHA de cada arquivo listado na config e o SHA registrado da própria config."""
        cfg = self.config(ver)
        bad = [p for p, h in cfg["hashes"].items() if not (ROOT / p).exists() or sha(ROOT / p) != h]
        regd = [e for e in self.events() if e.get("event") == "register" and e.get("version") == ver]
        cfg_ok = (not regd) or regd[-1]["config_sha256"] == sha(self.config_path(ver))
        return {"version": ver, "ok": not bad and cfg_ok, "bad_files": bad, "config_sha_ok": cfg_ok, "n_files": len(cfg["hashes"])}

    def events(self) -> list[dict]:
        if not self.reg.exists():
            return []
        out = []
        for line in self.reg.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))   # registro corrompido => exceção explícita (nunca ignorada em silêncio)
        return out

    def _append(self, rec: dict) -> None:
        with open(self.reg, "a", encoding="utf-8") as f:
            f.write(json.dumps({"utc": utc(), **rec}, ensure_ascii=False) + "\n")

    def register(self, ver: str, reason: str, previous_champion: str | None, rollback_target: str | None) -> dict:
        cfg = self.config(ver)
        rec = {"event": "register", "version": ver, "config_sha256": sha(self.config_path(ver)), "static_version": cfg["version"], "champion": cfg["robust_control_policy"],
               "robust_challenger": cfg.get("robust_challenger"), "previous_champion": previous_champion, "rollback_target": rollback_target,
               "rollback_command": f"morsm rollback --to {rollback_target} --confirm" if rollback_target else None,
               "rollback_config": _rel(self.config_path(rollback_target)) if rollback_target else None,
               "rollback_hashes": self.config(rollback_target)["hashes"] if rollback_target else None, "reason": reason}
        if any(e.get("event") == "register" and e.get("version") == ver for e in self.events()):
            return rec
        self._append(rec)
        return rec

    def switch(self, to: str, reason: str, dry_run: bool = False, kind: str = "activate") -> dict:
        cur = None
        try:
            cur = self.active()
        except RuntimeError:
            pass
        v = self.verify(to)
        res = {"from": cur, "to": to, "dry_run": dry_run, "verify": v, "ok": v["ok"], "kind": kind}
        if not v["ok"] or dry_run:
            return res
        p = self.dir / "ACTIVE.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"active": to, "previous": cur, "updated_utc": utc(), "reason": reason}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(p)
        self._append({"event": kind, "from": cur, "to": to, "reason": reason})
        return res
