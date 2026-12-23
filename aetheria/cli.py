"""CLI `aeth` do AETHERIA."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

from . import __version__
from . import models as MD
from . import paths


def _p(o):
    print(json.dumps(o, indent=1, ensure_ascii=False, default=str))


def _req(a) -> dict:
    if getattr(a, "context_file", None):
        return {"context": Path(a.context_file).read_text(encoding="utf-8-sig"), "question": a.question}
    src = sys.stdin if a.json == "-" else open(a.json, encoding="utf-8-sig")
    return json.load(src)


def _morsm(args: list[str]) -> int:
    from morsm_ai.ops.cli import main as mm
    return mm(args)


def setup() -> dict:
    chk = {"engine": paths.check_engine(), "python": sys.version.split()[0]}
    try:
        from transformers import AutoTokenizer
        AutoTokenizer.from_pretrained("Qwen/Qwen2.5-Coder-1.5B-Instruct", revision="2e1fd397ee46e1388853d2af2c993145b0f1098a", local_files_only=True)
        chk["tokenizer"] = "ok (cache local)"
    except Exception as e:  # noqa: BLE001
        chk["tokenizer"] = f"AUSENTE: {type(e).__name__} (modo degradado: contexto completo)"
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as r:   # noqa: S310 (loopback)
            names = [m["name"] for m in json.loads(r.read())["models"]]
        chk["ollama"] = {"ok": True, "local_models": [n for n in names if "cloud" not in n], "remote_ignored": [n for n in names if "cloud" in n]}
    except Exception as e:  # noqa: BLE001
        chk["ollama"] = {"ok": False, "erro": f"{type(e).__name__} (só /v1/chat e `aeth chat` precisam do Ollama)"}
    dash = Path(os.environ.get("LOCALAPPDATA", "")) / "morsm_ai" / "venv_dashboard" / "Scripts" / "python.exe"
    chk["dashboard_venv"] = dash.exists()
    chk["ready"] = chk["engine"]["ok"] and chk["tokenizer"].startswith("ok")
    return chk


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aeth", description="AETHERIA — The Intelligent Realm. Onde cada token tem um propósito. (MERLYN decide · FORGE otimiza · AELYN protege)")
    ap.add_argument("--version", action="version", version=f"AETHERIA {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup", help="confere motor, tokenizador, Ollama e dashboard")
    sub.add_parser("status")
    m = sub.add_parser("models")
    m.add_argument("action", nargs="?", default="list", choices=["list", "show"])
    m.add_argument("id", nargs="?")
    for name in ("optimize", "chat"):
        o = sub.add_parser(name)
        o.add_argument("--json", default="-", help="arquivo {context, question} ou '-' (stdin)")
        o.add_argument("--context-file")
        o.add_argument("--question")
        o.add_argument("--model", default="auto")
        o.add_argument("--origin", default="real_world", choices=["synthetic", "benchmark", "replay", "real_world"])
        o.add_argument("--project")
        o.add_argument("--session")
        o.add_argument("--show-prompt", action="store_true")
        if name == "chat":
            o.add_argument("--llm-model", help="modelo Ollama local (padrão do config)")
    f = sub.add_parser("feedback")
    f.add_argument("--request-id", required=True)
    f.add_argument("--value", type=float, required=True)
    f.add_argument("--source", default="user_feedback")
    s = sub.add_parser("serve", help="API local em 127.0.0.1")
    s.add_argument("--port", type=int, default=8799)
    s.add_argument("--allow-llm", action="store_true", help="habilita /v1/chat (inferência no Ollama local)")
    sub.add_parser("usage")
    sub.add_parser("dashboard")
    ad = sub.add_parser("adaptive")
    ad.add_argument("action", choices=["status", "drift", "recommend", "due", "evaluate"])
    rb = sub.add_parser("rollback")
    rb.add_argument("--to")
    rb.add_argument("--dry-run", action="store_true")
    rb.add_argument("--confirm", action="store_true")
    ev = sub.add_parser("evals")
    ev.add_argument("action", choices=["ci"])
    ev.add_argument("--n", type=int, default=40)
    pr = sub.add_parser("prompt")
    pr.add_argument("action", choices=["show", "install"])
    pr.add_argument("name", nargs="?", default="skill", choices=["skill", "agents", "format"])
    pr.add_argument("--target", choices=["claude", "codex"])
    pr.add_argument("--dest")
    cl = sub.add_parser("claude", help="consumo de tokens do Claude Code (hook Stop, lido do transcript)")
    cl.add_argument("action", choices=["report", "backfill", "install-hook", "uninstall-hook", "autocompact"])
    cl.add_argument("--tokens", type=int, help="autocompact: compactar a conversa perto deste tamanho (mín. 100000); sem o valor, volta ao padrão do Claude Code")
    cl.add_argument("--all-projects", action="store_true")
    ag = sub.add_parser("agents", help="consumo por agente e modelo (Claude Code, Codex, Ollama local e cloud, Antigravity)")
    ag.add_argument("action", choices=["report", "collect", "verify"])
    ag.add_argument("--agent", choices=["claude-code", "codex", "ollama", "antigravity"])
    px = sub.add_parser("proxy", help="medidor de tokens do Ollama (local e :cloud), proxy transparente em 127.0.0.1")
    px.add_argument("target", choices=["ollama"])
    px.add_argument("--port", type=int, default=11435)
    px.add_argument("--upstream", default="127.0.0.1:11434")
    rl = sub.add_parser("realm", help="painel interativo do reino (mundo mágico) em 127.0.0.1")
    rl.add_argument("--port", type=int, default=8520)
    bi = sub.add_parser("bi", help="painel de BI de resultados")
    bi.add_argument("action", nargs="?", default="serve", choices=["serve", "ingest"])
    bi.add_argument("--port", type=int, default=8510)
    rs = sub.add_parser("results", help="registro de resultados")
    rs.add_argument("action", choices=["add", "history"])
    for k in ("study", "policy", "llm", "notes", "state"):
        rs.add_argument(f"--{k}")
    for k in ("quality", "delta", "economy", "quality-lcb", "delta-lcb", "economy-lcb"):
        rs.add_argument(f"--{k}", type=float)
    ins = sub.add_parser("install", help="instala skill + MCP em Claude Code, Codex e Antigravity")
    ins.add_argument("target", nargs="?", default="all", choices=["all", "claude", "codex", "antigravity", "status"])
    oa = sub.add_parser("openapi")
    oa.add_argument("--out")
    cx = sub.add_parser("context", help="contextos grandes: contexto ativo e zona do B_HYBRID da sessão do Claude Code (aelyn-hybrid-1)")
    ho = sub.add_parser("handoff", help="contextos grandes: texto para continuar a sessão do Claude Code numa sessão nova (aelyn-hybrid-1)")
    for x in (cx, ho):
        x.add_argument("--session", help="session id do Claude Code (padrão: a sessão mais recente da pasta --cwd)")
        x.add_argument("--transcript", help="caminho do transcript .jsonl")
        x.add_argument("--cwd", default=".", help="pasta do projeto (padrão: a atual)")
    ho.add_argument("--tests", help="comando de testes a rodar e resumir no handoff (ex.: \"python -m pytest -q\")")
    ho.add_argument("--next", help="próximo pedido, já incluído no fim do handoff")
    ho.add_argument("--out", help="grava o texto também neste arquivo")
    a = ap.parse_args(argv)

    if a.cmd == "context":
        from . import horizon as HZ
        _p(HZ.status(a.session, a.cwd, a.transcript))
        return 0
    if a.cmd == "handoff":
        import shlex
        from . import horizon as HZ
        r = HZ.handoff(a.session, a.cwd, a.transcript, a.cwd, shlex.split(a.tests, posix=False) if a.tests else None, a.next)
        if a.out:
            Path(a.out).write_text(r["handoff"], encoding="utf-8")
            r["written"] = a.out
        print(r.pop("handoff"))
        print("\n---", file=sys.stderr)
        _p({k: v for k, v in r.items() if k != "status"} | {"zone": r["status"].get("zone"), "active_context_tokens": r["status"].get("active_context_tokens")})
        return 0

    if a.cmd == "setup":
        r = setup()
        _p(r)
        return 0 if r["ready"] else 1
    if a.cmd == "models":
        if a.action == "show":
            mid = MD.ALIASES.get(a.id, a.id)
            if mid not in MD.CATALOG:
                raise SystemExit(f"modelo desconhecido: {a.id}")
            _p(MD.card(mid))
        else:
            _p([{"id": c["id"], "kind": c["kind"], "policy": c["policy"], "status": c["status"], "summary": c["summary"],
                 "confirmatory": [{k: e.get(k) for k in ("study", "quality", "delta_vs_passthrough", "economy", "verdict")} for e in c["evidence"] if e["type"] == "confirmatory"]}
                for c in MD.list_models()])
        return 0
    if a.cmd == "prompt":
        from . import prompts as PR
        if a.action == "show":
            print(PR.show(a.name))
        else:
            if not a.target or not a.dest:
                raise SystemExit("--target claude|codex e --dest DIR são obrigatórios (nada é instalado em pastas globais sem o usuário indicar)")
            _p({"installed": str(PR.install(a.target, a.dest))})
        return 0
    if a.cmd == "openapi":
        from .openapi import spec
        txt = json.dumps(spec(), indent=1, ensure_ascii=False)
        if a.out:
            Path(a.out).write_text(txt + "\n", encoding="utf-8")
            _p({"written": a.out})
        else:
            print(txt)
        return 0
    if a.cmd == "claude":
        from . import agent_usage as AU
        from . import install as I
        if a.action == "report":
            _p(AU.report("claude-code"))
        elif a.action == "backfill":
            _p(AU.backfill(all_projects=a.all_projects))
        elif a.action == "install-hook":
            _p(I.claude_hook(True))
        elif a.action == "autocompact":
            _p(I.claude_autocompact(a.tokens))
        else:
            _p(I.claude_hook(False))
        return 0
    if a.cmd == "agents":
        from . import agent_usage as AU
        if a.action == "report":
            AU.collect_all()
            _p(AU.report(a.agent))
        elif a.action == "collect":
            _p(AU.collect_all())
        else:
            _p(AU.verify_codex())
        return 0
    if a.cmd == "proxy":
        from .ollama_meter import run as prun
        prun(a.port, a.upstream)
        return 0
    if a.cmd == "realm":
        from .realm_server import serve as rserve
        try:
            httpd = rserve(a.port)
        except OSError as e:
            raise SystemExit(f"porta {a.port} indisponível ({e}); use --port <outra>")
        print(f"Aetheria Realm em http://127.0.0.1:{a.port}  (Ctrl+C para sair)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    if a.cmd == "bi":
        from . import warehouse as W
        if a.action == "ingest":
            _p(W.ingest())
            return 0
        import subprocess
        W.ingest()
        py = Path(os.environ.get("LOCALAPPDATA", "")) / "morsm_ai" / "venv_dashboard" / "Scripts" / "python.exe"
        print(f"AETHERIA BI em http://127.0.0.1:{a.port}  (Ctrl+C para sair)", flush=True)
        return subprocess.call([str(py), "-m", "streamlit", "run", str(paths.AETH / "bi" / "app.py"), "--server.address", "127.0.0.1", "--server.port", str(a.port),
                                "--server.headless", "true", "--browser.gatherUsageStats", "false"], cwd=paths.AETH)
    if a.cmd == "results":
        from . import warehouse as W
        if a.action == "history":
            print(W.history().to_string(index=False))
            return 0
        rec = {"study_id": a.study, "policy": a.policy, "llm": a.llm, "quality": a.quality, "delta": a.delta, "economy": a.economy, "quality_lcb": a.quality_lcb,
               "delta_lcb": a.delta_lcb, "economy_lcb": a.economy_lcb, "notes": a.notes, "state": a.state}
        _p({"registered": W.add_manual({k: v for k, v in rec.items() if v is not None}), "next": "aeth bi ingest"})
        return 0
    if a.cmd == "install":
        from . import install as I
        _p(I.status() if a.target == "status" else I.install(("claude", "codex", "antigravity") if a.target == "all" else (a.target,)))
        return 0
    if a.cmd in ("dashboard",):
        return _morsm(["dashboard"])
    if a.cmd == "adaptive":
        return _morsm(["adaptive", a.action])
    if a.cmd == "rollback":
        args = ["rollback"] + (["--to", a.to] if a.to else []) + (["--dry-run"] if a.dry_run else []) + (["--confirm"] if a.confirm else [])
        return _morsm(args)
    if a.cmd == "serve":
        from .api import serve
        if a.allow_llm:
            os.environ["MORSM_NO_REAL_LLM"] = "0"
        try:
            httpd = serve(port=a.port)
        except OSError as e:
            raise SystemExit(f"porta {a.port} indisponível ({e}); use --port <outra>")
        print(f"AETHERIA API em http://127.0.0.1:{a.port}  (OpenAPI: /openapi.json; Ctrl+C para sair)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    from .engine import Engine
    if a.cmd == "chat":
        os.environ["MORSM_NO_REAL_LLM"] = "0"   # `aeth chat` é o pedido explícito de inferência local
    eng = Engine(telemetry=a.cmd != "evals")
    if a.cmd == "status":
        _p({**eng.info(), "setup": setup()})
    elif a.cmd in ("optimize", "chat"):
        req = _req(a)
        r = eng.optimize(req["context"], req["question"], model=a.model, origin=a.origin, project=a.project, session=a.session, run_llm=a.cmd == "chat",
                         llm_model=getattr(a, "llm_model", None), run_id="cli")
        if not a.show_prompt:
            r.pop("messages", None)
            r.pop("context_view", None)
        _p(r)
    elif a.cmd == "feedback":
        eng.feedback(a.request_id, a.value, a.source)
        _p({"ok": True})
    elif a.cmd == "usage":
        _p(eng.usage())
    elif a.cmd == "evals":
        from .evals import ci
        r = ci(eng, a.n)
        _p(r)
        return 0 if r["PASS"] else 1
    return 0
