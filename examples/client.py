"""Cliente mínimo da API local do AETHERIA (biblioteca padrão). Uso: python client.py request.json [--chat]
Requer `aeth serve` rodando em 127.0.0.1:8799."""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("AETHERIA_URL", "http://127.0.0.1:8799")


def post(path: str, body: dict) -> dict:
    h = {"Content-Type": "application/json"}
    if os.environ.get("AETHERIA_API_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['AETHERIA_API_TOKEN']}"
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    body = json.load(open(sys.argv[1], encoding="utf-8-sig"))
    r = post("/v1/chat" if "--chat" in sys.argv else "/v1/optimize", body)
    print(json.dumps({k: r.get(k) for k in ("model", "action", "usage", "answer", "llm")}, indent=1, ensure_ascii=False))
