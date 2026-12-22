"""MORSM-AI Static — interfaces (§56): CLI, adaptador JSON genérico (stdin→stdout), API REST local (127.0.0.1) e dashboard (§58).

  python -m morsm_ai.static verify
  python -m morsm_ai.static decide --context-file ctx.txt --question "..." [--policy P11G] [--show-prompt]
  echo '{"context": "...", "question": "..."}' | python -m morsm_ai.static json
  python -m morsm_ai.static serve --port 8765            # POST /decide  {"context","question","policy"?}; GET /health
  python -m morsm_ai.static observe --prompt-sha SHA --quality 1     # qualidade observada (quando houver)
  python -m morsm_ai.static dashboard --out dashboard.html [--price-per-1k X]   # preço só se fornecido pelo usuário
A API Python é morsm_ai.static.engine.MorsmStatic. Os adaptadores de skill / Codex / Claude Code usam o contrato JSON (adapters/README.md).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TEL_DEFAULT = Path(os.environ.get("MORSM_STATIC_TELEMETRY", Path.home() / ".morsm_ai" / "static_telemetry.jsonl"))


def _engine(verify=True):
    from morsm_ai.static.engine import MorsmStatic
    return MorsmStatic(telemetry=TEL_DEFAULT, verify=verify)


def _out(d, show_prompt):
    o = d.public()
    if not show_prompt:
        o.pop("system")
        o.pop("user")
    return o


def cmd_serve(port: int):
    eng = _engine()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False, default=float).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):  # noqa: N802
            if self.path == "/health":
                return self._send(200, {"ok": True, "version": eng.cfg["version"]})
            self._send(404, {"erro": "rota"})

        def do_POST(self):  # noqa: N802
            if self.path != "/decide":
                return self._send(404, {"erro": "rota"})
            n = int(self.headers.get("Content-Length", 0))
            if n <= 0 or n > 20_000_000:
                return self._send(400, {"erro": "corpo ausente ou grande demais"})
            try:
                req = json.loads(self.rfile.read(n))
                d = eng.decide(str(req["context"]), str(req["question"]), req.get("policy"))
                self._send(200, d.public())
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                self._send(400, {"erro": str(e)})

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)   # só loopback
    print(f"MORSM-AI Static {eng.cfg['version']} em http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()


def cmd_dashboard(out: Path, price):
    recs = [json.loads(x) for x in TEL_DEFAULT.read_text(encoding="utf-8").splitlines() if x.strip()] if TEL_DEFAULT.exists() else []
    dec = [r for r in recs if "T_in" in r]
    obs = {r["prompt_sha256"]: r["quality"] for r in recs if r.get("kind_rec") == "observation"}
    base, used = sum(r["T_in_baseline"] for r in dec), sum(r["T_in"] for r in dec)
    saved = base - used
    def num(v, fmt="{:.2f}"):
        return "" if v is None else fmt.format(v)

    def row(r):
        cells = [r["utc"], r["policy"], r["action"], r["kind"], r["T_in_baseline"], r["T_in"], num(r["saving_pct"], "{:.1f}"), num(r.get("p_pred")),
                 obs.get(r["prompt_sha256"], ""), num(r.get("ood_score")), r.get("fallback") or "", r["version"], r.get("model_target") or ""]
        return "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in cells) + "</tr>"
    rows = "".join(row(r) for r in dec[-500:])
    fb = sum(1 for r in dec if r.get("fallback")) / len(dec) if dec else 0.0
    cost = f"{saved / 1000 * price:.4f} (preço informado pelo usuário: {price}/1k tokens)" if price is not None else "não calculado (preço não informado; nenhum preço é presumido)"
    doc = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>MORSM-AI Static — painel</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;color:#1b1b1b}}table{{border-collapse:collapse;font-size:12px}}td,th{{border-bottom:1px solid #ddd;padding:4px 8px;text-align:right}}
th{{background:#f3f3f3}}.k{{display:inline-block;margin:0 24px 12px 0}}.k b{{display:block;font-size:22px}}</style></head><body>
<h1>MORSM-AI Static — painel local</h1>
<div class="k">decisões<b>{len(dec)}</b></div><div class="k">tokens baseline (M0)<b>{base:,}</b></div><div class="k">tokens usados<b>{used:,}</b></div>
<div class="k">tokens economizados<b>{saved:,}</b></div><div class="k">economia<b>{(100 * saved / base if base else 0):.1f} %</b></div>
<div class="k">taxa de fallback<b>{100 * fb:.1f} %</b></div><div class="k">qualidade observada (n)<b>{len(obs)}</b></div>
<p>Custo monetário economizado: {cost}. Tokens contados no tokenizador {html.escape(dec[0]['tokenizer']) if dec else '—'} (template de chat exato).</p>
<table><tr><th>UTC</th><th>política</th><th>ação</th><th>tipo</th><th>T baseline</th><th>T usado</th><th>economia %</th><th>qualidade prevista</th><th>qualidade observada</th><th>OOD</th><th>fallback</th><th>versão</th><th>modelo</th></tr>{rows}</table>
</body></html>"""
    out.write_text(doc, encoding="utf-8")
    print(f"painel: {out} ({len(dec)} decisões)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="morsm_ai.static")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("verify")
    d = sp.add_parser("decide")
    d.add_argument("--context-file", required=True)
    d.add_argument("--question", required=True)
    d.add_argument("--policy")
    d.add_argument("--show-prompt", action="store_true")
    sp.add_parser("json")
    s = sp.add_parser("serve")
    s.add_argument("--port", type=int, default=8765)
    o = sp.add_parser("observe")
    o.add_argument("--prompt-sha", required=True)
    o.add_argument("--quality", type=float, required=True)
    b = sp.add_parser("dashboard")
    b.add_argument("--out", default="morsm_static_dashboard.html")
    b.add_argument("--price-per-1k", type=float)
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        from morsm_ai.static.engine import CONFIG, VersionRegistry
        print(json.dumps(VersionRegistry(json.loads(CONFIG.read_text(encoding="utf-8"))).verify()))
    elif a.cmd == "decide":
        print(json.dumps(_out(_engine().decide(Path(a.context_file).read_text(encoding="utf-8"), a.question, a.policy), a.show_prompt), ensure_ascii=False, indent=1, default=float))
    elif a.cmd == "json":
        req = json.load(sys.stdin)
        print(json.dumps(_engine().decide(req["context"], req["question"], req.get("policy")).public(), ensure_ascii=False, default=float))
    elif a.cmd == "serve":
        cmd_serve(a.port)
    elif a.cmd == "observe":
        TEL_DEFAULT.parent.mkdir(parents=True, exist_ok=True)
        from morsm_ai.static.engine import utc
        with open(TEL_DEFAULT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"utc": utc(), "kind_rec": "observation", "prompt_sha256": a.prompt_sha, "quality": a.quality}) + "\n")
    elif a.cmd == "dashboard":
        cmd_dashboard(Path(a.out), a.price_per_1k)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
