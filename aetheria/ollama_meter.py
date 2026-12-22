"""Medidor de tokens do Ollama (modelos locais e `:cloud`) — proxy local transparente, só biblioteca padrão.

Como usar: `aeth proxy ollama` e aponte o cliente para ele (`OLLAMA_HOST=127.0.0.1:11435`).
O proxy repassa cada requisição ao Ollama real (127.0.0.1:11434) sem alterar nada e lê só os CONTADORES da resposta
(`prompt_eval_count`, `eval_count`; ou `usage` no formato OpenAI). Não grava prompt, resposta, cabeçalhos nem chave de API.
Modelos `:cloud`: o tráfego sai pelo daemon local do Ollama, então o proxy os enxerga igual aos locais, marcados `is_cloud`.
O AETHERIA não chama modelo cloud por conta própria; o proxy só mede o tráfego que o usuário inicia. Custo em dinheiro não é informado (sem tabela de preços): fica fora dos registros.
Contador ausente na resposta = null (nunca zero falso).
"""
from __future__ import annotations

import http.client
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import agent_usage as AU

METERED = ("/api/chat", "/api/generate", "/api/embed", "/api/embeddings", "/v1/chat/completions", "/v1/completions", "/v1/embeddings")
HOP = {"transfer-encoding", "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "upgrade"}
MAX_BODY = 16 * 1024 * 1024
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _int(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def usage_from_obj(o: dict) -> dict | None:
    """Extrai contadores de um objeto de resposta (Ollama nativo ou OpenAI). None se não houver nenhum."""
    if not isinstance(o, dict):
        return None
    if "prompt_eval_count" in o or "eval_count" in o:
        return {"in": _int(o.get("prompt_eval_count")), "out": _int(o.get("eval_count")), "dur": _int(o.get("total_duration")), "stop": o.get("done_reason")}
    u = o.get("usage")
    if isinstance(u, dict):
        return {"in": _int(u.get("prompt_tokens")), "out": _int(u.get("completion_tokens")), "dur": None, "stop": None}
    return None


class Tail:
    """Acumula só o necessário da resposta: o último objeto com contadores (streaming NDJSON/SSE) ou o corpo JSON inteiro (limitado)."""

    def __init__(self) -> None:
        self.buf = b""
        self.found: dict | None = None
        self.whole = b""

    def feed(self, chunk: bytes) -> None:
        if len(self.whole) < MAX_BODY:
            self.whole += chunk
        self.buf += chunk
        *lines, self.buf = self.buf.split(b"\n")
        if len(self.buf) > MAX_BODY:
            self.buf = b""
        for ln in lines:
            self._line(ln)

    def _line(self, ln: bytes) -> None:
        ln = ln.strip()
        if ln.startswith(b"data:"):
            ln = ln[5:].strip()
        if not ln or ln == b"[DONE]" or b"eval_count" not in ln and b'"usage"' not in ln:
            return
        try:
            u = usage_from_obj(json.loads(ln))
        except Exception:  # noqa: BLE001
            return
        if u and (u["in"] is not None or u["out"] is not None):
            self.found = u

    def result(self) -> dict | None:
        if self.buf:
            self._line(self.buf)
        if self.found is None and self.whole and len(self.whole) < MAX_BODY:   # resposta não-streaming em uma peça
            try:
                self.found = usage_from_obj(json.loads(self.whole))
            except Exception:  # noqa: BLE001
                pass
        return self.found


def record(model: str | None, endpoint: str, status: int, u: dict | None, t0: float, stream: bool) -> dict:
    r = {"ts_utc": AU.now(), "agent": "ollama", "session": None, "project": None, "model": model, "is_cloud": AU.is_cloud(model), "prompt": None, "msg": AU.pseudo(uuid.uuid4().hex),
         "sidechain": False, "provider_input_tokens": u["in"] if u else None, "provider_cache_creation_tokens": None, "provider_cache_read_tokens": None,
         "provider_output_tokens": u["out"] if u else None, "thinking_tokens": None, "tool_calls": 0, "stop_reason": (u or {}).get("stop") or (f"http_{status}" if status >= 400 else None),
         "source": "proxy", "endpoint": endpoint, "stream": stream, "latency_ms": round((time.time() - t0) * 1000), "upstream_duration_ns": (u or {}).get("dur")}
    return r


def make_handler(up_host: str, up_port: int):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"   # fim do corpo = fim da conexão: simples e compatível com streaming

        def log_message(self, *a):  # silencioso: nada de log de requisições
            return

        def _fwd(self) -> None:
            t0 = time.time()
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
            path = self.path.split("?")[0]
            metered = self.command == "POST" and path in METERED
            model, stream = None, False
            if metered and body:
                try:
                    j = json.loads(body)
                    model = j.get("model") if isinstance(j, dict) else None
                    stream = bool(j.get("stream", path.startswith("/api/") and path in ("/api/chat", "/api/generate"))) if isinstance(j, dict) else False
                except Exception:  # noqa: BLE001
                    pass
            hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP and k.lower() != "host"}
            try:
                c = http.client.HTTPConnection(up_host, up_port, timeout=600)
                c.request(self.command, self.path, body=body or None, headers=hdr)
                resp = c.getresponse()
            except Exception as e:  # noqa: BLE001
                msg = json.dumps({"error": f"AETHERIA proxy: Ollama indisponível em {up_host}:{up_port} ({type(e).__name__})"}).encode()
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(msg)
                return
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.end_headers()
            tail = Tail() if metered else None
            try:
                while True:
                    chunk = resp.read1(8192)
                    if not chunk:
                        break
                    if tail:
                        tail.feed(chunk)
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass   # o cliente cancelou; ainda registramos o que foi lido
            finally:
                try:
                    c.close()
                except Exception:  # noqa: BLE001
                    pass
                if metered:
                    try:
                        AU.append([record(model, path, resp.status, tail.result() if tail else None, t0, stream)])
                    except Exception:  # noqa: BLE001
                        pass   # medir nunca pode quebrar a chamada

        do_GET = do_POST = do_DELETE = do_HEAD = do_PUT = _fwd

    return H


def serve(port: int = 11435, upstream: str = "127.0.0.1:11434") -> ThreadingHTTPServer:
    host, _, p = upstream.rpartition(":")
    host = host or "127.0.0.1"
    if host not in LOOPBACK:
        raise SystemExit("upstream precisa ser local (127.0.0.1): o medidor não encaminha tráfego para outra máquina")
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(host, int(p or 11434)))
    srv.daemon_threads = True
    return srv


def run(port: int = 11435, upstream: str = "127.0.0.1:11434") -> None:
    srv = serve(port, upstream)
    print(f"AETHERIA · medidor Ollama em http://127.0.0.1:{port} → {upstream}\nAponte o cliente: OLLAMA_HOST=127.0.0.1:{port}   (Ctrl+C para parar)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def start_background(port: int = 11435, upstream: str = "127.0.0.1:11434") -> ThreadingHTTPServer:
    srv = serve(port, upstream)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
