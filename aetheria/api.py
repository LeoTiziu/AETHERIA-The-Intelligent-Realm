"""API — servidor HTTP local do AETHERIA (biblioteca padrão; somente 127.0.0.1). Versão no caminho (/v1).
Erros: {"error": {"type", "code", "message", "request_id"}} e cabeçalho x-aeth-request-id. Token opcional: AETHERIA_API_TOKEN (Bearer)."""
from __future__ import annotations

import json
import os
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from . import models as MD
from .openapi import spec

MAX_BODY = 8 * 1024 * 1024


class _Err(Exception):
    def __init__(self, status: int, code: str, msg: str):
        super().__init__(msg)
        self.status, self.code, self.msg = status, code, msg


def make_handler(engine_factory):
    state = {"engine": None}

    def eng():
        if state["engine"] is None:
            state["engine"] = engine_factory()
        return state["engine"]

    class H(BaseHTTPRequestHandler):
        server_version = f"AETHERIA/{__version__}"

        def log_message(self, fmt, *a):   # sem log de conteúdo no console
            pass

        def _send(self, status: int, obj, rid: str):
            b = json.dumps(obj, ensure_ascii=False, default=str).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("x-aeth-request-id", rid)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _auth(self):
            tok = os.environ.get("AETHERIA_API_TOKEN")
            if tok and self.headers.get("Authorization") != f"Bearer {tok}":
                raise _Err(401, "aeth_unauthorized", "token ausente ou inválido")

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise _Err(413, "aeth_payload_too_large", f"corpo maior que {MAX_BODY} bytes")
            try:
                return json.loads(self.rfile.read(n).decode("utf-8-sig") or "{}")
            except json.JSONDecodeError as e:
                raise _Err(400, "aeth_invalid_json", str(e)) from e

        def _route(self, method: str):
            rid = str(uuid.uuid4())
            try:
                p = self.path.split("?")[0].rstrip("/") or "/"
                if method == "GET" and p == "/health/live":
                    return self._send(200, {"status": "ok"}, rid)
                if method == "GET" and p == "/health/ready":
                    e = eng()
                    return self._send(200 if not e.opt.degraded else 503, {"status": "ready" if not e.opt.degraded else "degraded", **e.info()}, rid)
                if method == "GET" and p == "/v1/system/version":
                    return self._send(200, {"product": "AETHERIA", "version": __version__, "api": "v1"}, rid)
                if method == "GET" and p == "/openapi.json":
                    return self._send(200, spec(), rid)
                self._auth()
                if method == "GET" and p == "/v1/models":
                    return self._send(200, {"object": "list", "data": MD.list_models()}, rid)
                if method == "GET" and p.startswith("/v1/models/"):
                    mid = MD.ALIASES.get(p.rsplit("/", 1)[1], p.rsplit("/", 1)[1])
                    if mid not in MD.CATALOG:
                        raise _Err(404, "aeth_model_not_found", f"modelo desconhecido: {mid}")
                    return self._send(200, MD.card(mid), rid)
                if method == "GET" and p == "/v1/usage":
                    return self._send(200, eng().usage(), rid)
                if method == "GET" and p == "/v1/adaptive":
                    from morsm_ai.adaptive.learner import Adaptive
                    e = eng()
                    return self._send(200, Adaptive(e.opt.store.root, e.opt.store).status() if e.opt.store else {"telemetry": False}, rid)
                if method == "POST" and p in ("/v1/optimize", "/v1/chat"):
                    b = self._body()
                    if not isinstance(b.get("context"), str) or not isinstance(b.get("question"), str):
                        raise _Err(422, "aeth_missing_fields", "campos obrigatórios: context (str), question (str)")
                    try:
                        r = eng().optimize(b["context"], b["question"], model=b.get("model"), origin=b.get("origin", "real_world"), project=b.get("project"),
                                           session=b.get("session"), run_llm=p == "/v1/chat", llm_model=b.get("llm_model"), run_id="api")
                    except KeyError as e:
                        raise _Err(404, "aeth_model_not_found", str(e)) from e
                    if p == "/v1/optimize" and not b.get("include_prompt", True):
                        r.pop("messages", None)
                    return self._send(200, r, rid)
                if method == "POST" and p == "/v1/feedback":
                    b = self._body()
                    if not b.get("request_id") or b.get("value") is None:
                        raise _Err(422, "aeth_missing_fields", "campos obrigatórios: request_id, value")
                    eng().feedback(b["request_id"], float(b["value"]), b.get("source", "user_feedback"))
                    return self._send(200, {"ok": True}, rid)
                raise _Err(404, "aeth_not_found", f"{method} {p}")
            except _Err as e:
                return self._send(e.status, {"error": {"type": "aeth_api_error", "code": e.code, "message": e.msg, "request_id": rid}}, rid)
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"error": {"type": "aeth_api_error", "code": "aeth_internal", "message": f"{type(e).__name__}: {e}"[:300],
                                                  "request_id": rid, "trace_tail": traceback.format_exc().splitlines()[-1]}}, rid)

        def do_GET(self):  # noqa: N802
            self._route("GET")

        def do_POST(self):  # noqa: N802
            self._route("POST")

    return H


def serve(host: str = "127.0.0.1", port: int = 8799, engine_factory=None):
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("AETHERIA só escuta em loopback (127.0.0.1)")
    if engine_factory is None:
        from .engine import Engine
        engine_factory = Engine
    httpd = ThreadingHTTPServer((host, port), make_handler(engine_factory))
    return httpd
