"""Context Store local: guarda o ORIGINAL antes de qualquer transformação potencialmente com perda.

`store(original, metadata) -> context_id` (estável: SHA-256 do conteúdo). Cada objeto: arquivo do conteúdo original
(write-once) + registro JSON (hash, bytes, tokens, tipo, timestamp UTC, compressores e parâmetros, versão do schema).
Nunca apaga nem sobrescreve o original; um `store` repetido do mesmo conteúdo só acrescenta um evento.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

STORE_SCHEMA = "morsm_ai.context_store.v1"


class ContextStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "objects").mkdir(parents=True, exist_ok=True)
        self.index = self.root / "index.jsonl"

    def store(self, original: str, metadata: dict | None = None) -> str:
        data = original.encode("utf-8")
        h = hashlib.sha256(data).hexdigest()
        cid = f"ctx_{h[:24]}"
        obj = self.root / "objects" / f"{cid}.txt"
        if obj.exists():
            if hashlib.sha256(obj.read_bytes()).hexdigest() != h:
                raise RuntimeError(f"Context Store corrompido: {cid}")
        else:
            tmp = obj.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(obj)
        rec = {"schema": STORE_SCHEMA, "context_id": cid, "sha256": h, "bytes": len(data), "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               **(metadata or {})}
        with open(self.index, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return cid

    def restore(self, context_id: str) -> str:
        obj = self.root / "objects" / f"{context_id}.txt"
        data = obj.read_bytes()
        if f"ctx_{hashlib.sha256(data).hexdigest()[:24]}" != context_id:
            raise RuntimeError(f"hash divergente em {context_id}")
        return data.decode("utf-8")

    def records(self, context_id: str) -> list[dict]:
        if not self.index.exists():
            return []
        return [r for r in (json.loads(x) for x in self.index.read_text(encoding="utf-8").splitlines() if x.strip()) if r["context_id"] == context_id]
