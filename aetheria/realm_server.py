"""Aetheria Realm — servidor do painel interativo (mundo mágico). Somente leitura, somente 127.0.0.1, sem dependências externas no navegador.

Rotas: / (estático em AETHERIA/realm/) e /api/{live,context,feed,overview,models,archetypes,adaptive,actions,studies,security}.
Fontes: telemetria local (ao vivo), warehouse de resultados (estudos) e catálogo de modelos. Nenhum número é inventado no front-end.
"""
from __future__ import annotations

import json
import mimetypes

for _ext, _type in ((".woff", "font/woff"), (".woff2", "font/woff2"), (".svg", "image/svg+xml")):   # fontes e ícones da marca (o registro do Windows nem sempre os conhece)
    mimetypes.add_type(_type, _ext)
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__
from .paths import AETH, ENGINE_ROOT

STATIC = AETH / "realm"
TDB = ENGINE_ROOT / "telemetry" / "db" / "morsm_telemetry.sqlite"
WDB = AETH / "bi" / "results_warehouse.sqlite"


def _q(db: Path, sql: str, args=()) -> list[dict]:
    if not Path(db).exists():
        return []
    last = None
    for _ in range(4):   # leitura concorrente com o WAL: conexão comum só-consulta, com nova tentativa
        c = sqlite3.connect(db, timeout=3)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA query_only = 1")
            return [dict(r) for r in c.execute(sql, args).fetchall()]
        except sqlite3.Error as e:
            last = e
            time.sleep(.15)
        finally:
            c.close()
    raise RuntimeError(f"telemetria indisponível: {last}")


def _agent(run_id: str | None, origin: str | None) -> str:
    r = run_id or ""
    if r.startswith("mcp:"):
        return r.split(":", 2)[1]
    if r in ("cli", "api"):
        return r
    return "outro"


def live() -> dict:
    from .live import report
    return report(TDB)


def feed(n: int = 40, origin: str | None = None) -> list[dict]:
    where = "WHERE origin = ?" if origin else ""
    rows = _q(TDB, f"SELECT ts_utc, run_id, origin, policy, selected_action, kind, M0_counterfactual_input_tokens t0, logical_input_tokens t1, ood_flag, quality_value, quality_source, "
                   f"decision_time_ms, p_selected, fallback_used, fallback_type, model llm, provider_output_tokens, llm_total_ms FROM requests {where} ORDER BY ts_utc DESC LIMIT ?", ((origin, n) if origin else (n,)))
    from .warehouse import POLICY_MODEL
    for r in rows:
        r["agent"] = _agent(r.pop("run_id"), r["origin"])
        r["model"] = POLICY_MODEL.get(r["policy"], r["policy"])
        r["saving_pct"] = round(100 * (1 - r["t1"] / r["t0"]), 1) if r.get("t0") and r.get("t1") is not None else None
        r["saved"] = (r["t0"] - r["t1"]) if r.get("t0") is not None and r.get("t1") is not None else None
    return rows


def overview() -> dict:
    tel = _q(TDB, "SELECT origin, policy, COUNT(*) n, SUM(M0_counterfactual_input_tokens) t0, SUM(logical_input_tokens) t1, AVG(quality_value) q, COUNT(quality_value) labeled, "
                  "AVG(CAST(ood_flag AS REAL)) ood, AVG(CAST(fallback_used AS REAL)) fb, AVG(decision_time_ms) ms FROM requests GROUP BY origin, policy")
    from .warehouse import POLICY_MODEL
    for r in tel:
        r["model"] = POLICY_MODEL.get(r["policy"], r["policy"])
        r["saving_pct"] = round(100 * (1 - (r["t1"] or 0) / r["t0"]), 1) if r.get("t0") else None
    studies = _q(WDB, "SELECT * FROM studies")
    return {"telemetry": tel, "studies": studies, "n_studies": len(studies), "n_confirmatory": sum(1 for s in studies if s.get("type") == "confirmatory"),
            "calls": sum((s.get("calls") or 0) for s in studies), "tokens": sum((s.get("tokens") or 0) for s in studies), "version": __version__, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def models() -> list[dict]:
    from . import models as MD
    return MD.list_models()


def model_results() -> list[dict]:
    return _q(WDB, "SELECT * FROM model_results")


def archetypes(study: str = "14CONF") -> list[dict]:
    return _q(WDB, "SELECT * FROM archetype_results WHERE study_id = ?", (study,))


def adaptive() -> dict:
    cyc = _q(WDB, "SELECT * FROM adaptive_cycles")
    for c in cyc:
        try:
            c["gates"] = json.loads(c["gates"])
        except Exception:  # noqa: BLE001
            pass
    st = ENGINE_ROOT / "telemetry" / "registry" / "adaptive" / "state.json"
    return {"cycles": cyc, "state": json.loads(st.read_text(encoding="utf-8")) if st.exists() else {"mode": "SHADOW"}}


def actions() -> list[dict]:
    return _q(TDB, "SELECT origin, policy, selected_action action, COUNT(*) n FROM requests GROUP BY origin, policy, selected_action")


def security() -> dict:
    p = ENGINE_ROOT / "UPGRADE" / "SECURITY_AUDIT.json"
    base = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"PASS": None, "checks": {}}
    return {**base, "guarantees": ["só 127.0.0.1", "modelos :cloud recusados", "texto bruto nunca gravado", "segredos redigidos", "Adaptive só em SHADOW", "rollback disponível"]}


def claude() -> dict:
    from . import agent_usage as AU
    return AU.report("claude-code")


def usage() -> dict:
    from . import agent_usage as AU
    return AU.report()


def context() -> dict:
    """Cada pedido e cada conversa recente, com retrabalho, otimização automática e usos do HORIZON. A prévia do pedido é lida do transcript
    local na hora (redigida) e não é gravada."""
    from . import activity as AC
    from . import auto
    from . import horizon as HZ
    return {**AC.overview(), "auto": auto.summary(), "activity": HZ.activity()}


def _collector(every: int = 20) -> None:
    """Coleta Claude Code, Codex e Antigravity em segundo plano enquanto o painel está aberto (idempotente; falha nunca derruba o painel)."""
    import time
    from . import agent_usage as AU
    while True:
        try:
            AU.collect_all()
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)


ROUTES = {"context": lambda q: context(), "claude": lambda q: claude(), "usage": lambda q: usage(), "live": lambda q: live(), "feed": lambda q: feed(int(q.get("n", ["40"])[0]), q.get("origin", [None])[0]), "overview": lambda q: overview(),
          "models": lambda q: models(), "results": lambda q: model_results(), "archetypes": lambda q: archetypes(q.get("study", ["14CONF"])[0]),
          "adaptive": lambda q: adaptive(), "actions": lambda q: actions(), "security": lambda q: security()}


class H(BaseHTTPRequestHandler):
    server_version = f"AetheriaRealm/{__version__}"

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            name = u.path[5:].strip("/")
            fn = ROUTES.get(name)
            if not fn:
                return self._send(404, b'{"error":"rota desconhecida"}', "application/json")
            try:
                return self._send(200, json.dumps(fn(parse_qs(u.query)), ensure_ascii=False, default=str).encode(), "application/json; charset=utf-8")
            except Exception as e:  # noqa: BLE001
                return self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"[:300]}).encode(), "application/json")
        rel = u.path.lstrip("/") or "index.html"
        p = (STATIC / rel).resolve()
        if not str(p).startswith(str(STATIC.resolve())) or not p.is_file():   # sem travessia de diretório
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        return self._send(200, p.read_bytes(), ctype)


def serve(port: int = 8520) -> ThreadingHTTPServer:
    try:
        from .warehouse import ingest
        ingest()
    except Exception:  # noqa: BLE001  o painel abre mesmo sem conseguir reingerir
        pass
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    import threading
    threading.Thread(target=_collector, daemon=True).start()
    return srv
