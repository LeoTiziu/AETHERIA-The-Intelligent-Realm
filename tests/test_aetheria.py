"""Testes do AETHERIA (sem LLM real; telemetria em diretório temporário via MORSM_CONFIG)."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd
import pytest
import yaml

AETH = Path(__file__).resolve().parents[1]
ROOT = AETH if (AETH / "morsm_ai").exists() else AETH.parent
sys.path.insert(0, str(AETH))
RB = ROOT / "planning" / "10ROBUST"
LAB = pytest.mark.skipif(not RB.exists(), reason="dados do Aetheria Labs (planning/) ausentes: teste de regressão só roda na árvore de pesquisa")


@pytest.fixture(scope="module")
def cfgfile(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("aeth")
    c = yaml.safe_load((ROOT / "config" / "morsm.yaml").read_text(encoding="utf-8"))
    c["telemetry"]["root"] = str(tmp / "telemetry")
    p = tmp / "morsm.yaml"
    p.write_text(yaml.safe_dump(c, allow_unicode=True), encoding="utf-8")
    os.environ["MORSM_CONFIG"] = str(p)
    os.environ["MORSM_NO_REAL_LLM"] = "1"
    yield p
    os.environ.pop("MORSM_CONFIG", None)


@pytest.fixture(scope="module")
def server(cfgfile):
    from aetheria.api import serve
    from aetheria.engine import Engine
    eng = Engine()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = serve(port=port, engine_factory=lambda: eng)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}", eng
    httpd.shutdown()


def call(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read()), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), dict(e.headers)


def test_catalog_has_confirmatory_evidence():
    from aetheria import models as MD
    t = MD.card("merlyn-1")
    g = MD.card("aelyn-1")
    conf_t = [e for e in t["evidence"] if e["type"] == "confirmatory"]
    conf_g = [e for e in g["evidence"] if e["type"] == "confirmatory"]
    assert {e["study"] for e in conf_t} == {"08B.2-CONF", "14-CONF"} and conf_g[0]["study"] == "14-CONF"
    assert all(e["economy"] > 0.2 for e in conf_t + conf_g)
    assert MD.resolve("auto", "P11") == ("merlyn-1", "P11") and MD.resolve("guard", "P11")[1] == "P11G"
    with pytest.raises(KeyError):
        MD.resolve("gpt-5", "P11")


def test_prompt_files_and_context_view(tmp_path):
    from aetheria import prompts as PR
    assert "aetheria" in PR.show("skill") and "ANSWER" in PR.show("format")
    assert PR.context_view("Context:\n<<<\nabc\n>>>\n\nQuestion: q") == "abc" and PR.context_view("x") is None
    p = PR.install("claude", tmp_path)
    assert p.name == "SKILL.md" and p.parent.name == "aetheria"
    (tmp_path / "AGENTS.md").write_text("meu", encoding="utf-8")
    assert PR.install("codex", tmp_path).name == "AGENTS.aetheria.md" and (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "meu"


def test_api_health_version_models_openapi(server):
    url, _ = server
    assert call(url + "/health/live")[1]["status"] == "ok"
    s, b, h = call(url + "/health/ready")
    assert s == 200 and b["engine"].startswith("MORSM-AI-Static") and "x-aeth-request-id" in {k.lower() for k in h}
    assert call(url + "/v1/system/version")[1]["api"] == "v1"
    ms = call(url + "/v1/models")[1]["data"]
    assert {m["id"] for m in ms if m.get("kind", "request") == "request"} == {"merlyn-1", "aelyn-1", "forge-1", "passthrough"}
    assert {m["id"] for m in ms if m.get("kind") == "session"} == {"merlyn-lh-1", "aelyn-hybrid-1"}      # contextos grandes (HORIZON)
    assert call(url + "/v1/models/guard")[1]["policy"] == "P11G"
    assert call(url + "/openapi.json")[1]["openapi"] == "3.1.0"


@LAB
def test_api_optimize_matches_frozen(server):
    url, _ = server
    cases = {c["case_id"]: c for c in json.loads((RB / "corpus" / "corpus_10ROB_dev_public.json").read_text(encoding="utf-8"))["cases"]}
    D = pd.read_csv(RB / "plan" / "P11_DECISIONS_10ROB_DEV.csv")
    P = pd.read_csv(RB / "plan" / "PHYSICAL_PLAN_10ROB_DEV.csv").set_index("physical_attempt_id")
    for r in pd.concat([D[D.acao_P11 == a].head(1) for a in ("P01", "M0", "M1")]).itertuples():
        c = cases[r.case_id]
        s, b, _ = call(url + "/v1/optimize", "POST", {"context": c["context"], "question": c["question"], "model": "merlyn-1", "origin": "synthetic"})
        row = P.loc[f"DEV__{r.case_id}__P11"]
        assert s == 200 and b["action"] == r.acao_P11 and b["prompt_sha256"] == row.prompt_sha256 and b["usage"]["input_tokens_logical"] == int(row.T_in_expected)
        assert b["usage"]["counterfactual"] is True and b["messages"][0]["role"] == "system" and b["context_view"] is not None
    s, b, _ = call(url + "/v1/feedback", "POST", {"request_id": b["id"], "value": 1, "source": "exact_match"})
    assert s == 200
    u = call(url + "/v1/usage")[1]
    assert u["by_origin"]["synthetic"]["total_requests"] >= 3


def test_api_errors(server):
    url, _ = server
    s, b, _ = call(url + "/v1/optimize", "POST", {"context": "x"})
    assert s == 422 and b["error"]["code"] == "aeth_missing_fields" and b["error"]["request_id"]
    s, b, _ = call(url + "/v1/optimize", "POST", {"context": "x", "question": "y", "model": "gpt-9"})
    assert s == 404 and b["error"]["code"] == "aeth_model_not_found"
    assert call(url + "/v1/nada")[0] == 404


def test_api_token(server, monkeypatch):
    url, _ = server
    monkeypatch.setenv("AETHERIA_API_TOKEN", "segredo-local")
    assert call(url + "/v1/models")[0] == 401
    assert call(url + "/v1/models", headers={"Authorization": "Bearer segredo-local"})[0] == 200
    assert call(url + "/health/live")[0] == 200


def test_serve_refuses_non_loopback():
    from aetheria.api import serve
    with pytest.raises(SystemExit):
        serve(host="0.0.0.0", engine_factory=lambda: None)


@LAB
def test_cli(cfgfile, tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(AETH)}
    run = lambda *a: subprocess.run([sys.executable, "-m", "aetheria", *a], capture_output=True, text=True, env=env, cwd=AETH, timeout=900)  # noqa: E731
    r = run("models", "list")
    assert r.returncode == 0 and "merlyn-1" in r.stdout
    assert run("--version").stdout.strip().startswith("AETHERIA 0.2.0")
    assert run("prompt", "show", "agents").returncode == 0
    assert run("openapi", "--out", str(tmp_path / "o.json")).returncode == 0 and json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["openapi"] == "3.1.0"
    req = tmp_path / "r.json"
    req.write_text(json.dumps({"context": "2026 INFO a\n2026 ERROR req-1 failed code=E9\n" * 30, "question": "Which request failed?"}), encoding="utf-8-sig")
    r = run("optimize", "--json", str(req), "--origin", "synthetic")
    assert r.returncode == 0 and json.loads(r.stdout)["usage"]["input_tokens_logical"] > 0
    r = run("evals", "ci", "--n", "3")
    assert r.returncode == 0 and json.loads(r.stdout)["PASS"] is True


def test_mcp_stdio_protocol(cfgfile):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(AETH)}
    env.pop("AETHERIA_ALLOW_LLM", None)
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aetheria_models", "arguments": {"id": "trim"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aetheria_chat", "arguments": {"context": "x", "question": "y"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "nada"}]
    r = subprocess.run([sys.executable, "-m", "aetheria.mcp_server"], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, env=env, cwd=AETH, timeout=300)
    out = {j["id"]: j for j in map(json.loads, r.stdout.strip().splitlines())}
    assert set(out) == {1, 2, 3, 4, 5} and out[1]["result"]["serverInfo"]["name"] == "aetheria"
    assert {t["name"] for t in out[2]["result"]["tools"]} == {"aetheria_optimize", "aetheria_chat", "aetheria_models", "aetheria_usage", "aetheria_feedback", "aetheria_report", "aetheria_context_status", "aetheria_handoff", "aetheria_session"}
    assert json.loads(out[3]["result"]["content"][0]["text"])["policy"] == "P11"
    assert out[4]["result"]["isError"] is True and out[5]["error"]["code"] == -32601


def test_warehouse_collect_and_manual(tmp_path, monkeypatch):
    from aetheria import warehouse as W
    data, missing = W.collect()
    assert not missing and {"08B2", "10ROB", "11CROSS", "14CONF"} <= set(data["studies"].study_id)
    M = data["model_results"]
    t14 = M[(M.study_id == "14CONF") & (M.model_id == "merlyn-1")].iloc[0]
    assert t14.policy == "P11" and t14.economy > 0.2 and t14.passes == 1
    assert len(data["archetype_results"]) > 100 and len(data["adaptive_cycles"]) >= 2
    monkeypatch.setattr(W, "MANUAL", tmp_path / "manual.jsonl")
    W.add_manual({"study_id": "REAL_TEST", "policy": "P11", "llm": "qwen2.5-coder:7b", "quality": 0.8, "economy": 0.4})
    d2, _ = W.collect()
    assert "REAL_TEST" in set(d2["model_results"].study_id)
    with pytest.raises(ValueError):
        W.add_manual({"study_id": "x"})


def test_install_paths_are_ours():
    from aetheria import install as I
    assert "aetheria" in I.skill_text() and "bc1f097c" in I.skill_text()
    assert all(p.name == "morsm-ai-static" for p in I.OLD_LOCATIONS)


def test_model_aliases_keep_old_names_working():
    from aetheria import models as MD
    assert {k for k, v in MD.CATALOG.items() if v.get("kind") != "session"} == {"merlyn-1", "aelyn-1", "forge-1", "passthrough"}
    assert {k for k, v in MD.CATALOG.items() if v.get("kind") == "session"} == {"merlyn-lh-1", "aelyn-hybrid-1"}
    for old, new in (("aetheria-trim-1", "merlyn-1"), ("aetheria-guard-1", "aelyn-1"), ("aetheria-lossless-0", "forge-1"), ("aetheria-passthrough", "passthrough"),
                     ("trim", "merlyn-1"), ("guard", "aelyn-1"), ("lossless", "forge-1"), ("merlyn", "merlyn-1"), ("aelyn", "aelyn-1"), ("forge", "forge-1")):
        assert MD.resolve(old, "P11")[0] == new, old
    assert MD.resolve("forge", "P11") == ("forge-1", "M1") and MD.resolve("aelyn", "P11") == ("aelyn-1", "P11G")
    assert MD.card("merlyn-1")["realm"].startswith("MERLYN") and MD.card("aelyn-1")["realm"].startswith("AELYN") and MD.card("forge-1")["realm"].startswith("FORGE")


def test_live_report_by_agent(tmp_path):
    import sqlite3
    from aetheria import live as LV
    db = tmp_path / "t.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE requests (request_id TEXT, run_id TEXT, ts_utc TEXT, origin TEXT, policy TEXT, logical_input_tokens INT, M0_counterfactual_input_tokens INT, quality_value REAL, decision_time_ms REAL)")
    import time as _t
    today = _t.strftime("%Y-%m-%d", _t.gmtime())
    rows = [("a", "mcp:claude-code", today + "T10:00:00Z", "real_world", "P11", 1000, 4000, 1, 400), ("b", "mcp:codex", today + "T10:01:00Z", "real_world", "P11", 2000, 2000, None, 300),
            ("c", "cli", "2026-01-01T00:00:00Z", "real_world", "P11", 500, 1000, 0, 200), ("d", "x", today + "T10:02:00Z", "benchmark", "P11", 1, 1000, 1, 1)]
    c.executemany("INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    r = LV.report(db)
    assert r["today"]["total"]["requests"] == 2 and r["all_time"]["total"]["requests"] == 3          # benchmark nunca entra no ao vivo
    assert r["all_time"]["by_agent"]["claude-code"]["saving_pct_cf"] == 75.0 and r["all_time"]["by_agent"]["cli"]["quality_observed"] == 0.0
    assert r["today"]["total"]["tokens_saved_cf"] == 3000 and "AETHERIA" in LV.line(db=db)
    assert LV.client_name("claude-code") == "claude-code" and LV.client_name("Codex MCP Client") == "codex" and LV.client_name("antigravity") == "antigravity"


def test_mcp_tags_client_and_reports(cfgfile):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(AETH)}
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "clientInfo": {"name": "claude-code", "version": "2"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "aetheria_optimize", "arguments": {"context": "2026 INFO a\n2026 ERROR order ord-9 rejected code=X1\n" * 40,
                                                                                                                   "question": "Which order was rejected?", "include_prompt": False}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aetheria_report", "arguments": {}}}]
    r = subprocess.run([sys.executable, "-m", "aetheria.mcp_server"], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, env=env, cwd=AETH, timeout=300)
    out = {j["id"]: j for j in map(json.loads, r.stdout.strip().splitlines())}
    o = json.loads(out[2]["result"]["content"][0]["text"])
    assert "AETHERIA" in o["report"] and o["usage"]["input_tokens_logical"] > 0
    rep = json.loads(out[3]["result"]["content"][0]["text"])
    assert "linha" in rep and "today" in rep


def test_realm_server_endpoints_and_static():
    from aetheria import realm_server as RS
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = RS.ThreadingHTTPServer(("127.0.0.1", port), RS.H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(base + "/", timeout=30) as r:
            assert r.status == 200 and b"AETHERIA" in r.read()
        for n in ("models", "live", "overview", "security", "adaptive", "actions", "results", "feed?n=3", "archetypes?study=14CONF"):
            with urllib.request.urlopen(f"{base}/api/{n}", timeout=60) as r:
                assert r.status == 200 and json.loads(r.read()) is not None, n
        for bad in ("/api/nada", "/../config/morsm.yaml", "/%2e%2e/config/morsm.yaml"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(base + bad, timeout=10)
    finally:
        httpd.shutdown()


def _browsers():
    pf, pf86 = os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")
    c = [Path(pf86) / "Microsoft/Edge/Application/msedge.exe", Path(pf) / "Google/Chrome/Application/chrome.exe", Path(pf) / "Microsoft/Edge/Application/msedge.exe"]
    return [x for x in c if x.exists()]


@pytest.mark.skipif(not _browsers(), reason="nenhum navegador Chromium (Edge/Chrome) encontrado")
def test_realm_ui_clicks_and_switches_guardians(tmp_path):
    """Abre o painel num navegador sem cabeça e roda o autoteste: clica em cada guardião (palco e cartão) e troca entre eles sem fechar (botões, setas e teclado).
    Usa perfil temporário e tenta cada navegador instalado (um Edge sem resposta não reprova o painel)."""
    from aetheria import realm_server as RS
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = RS.ThreadingHTTPServer(("127.0.0.1", port), RS.H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        out, tried = "", []
        for k, exe in enumerate(_browsers()):
            r = subprocess.run([str(exe), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / f'prof{k}'}", "--virtual-time-budget=14000", "--dump-dom", f"http://127.0.0.1:{port}/#selftest"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            tried.append(exe.name)
            if 'id="selftest"' in r.stdout:
                out = r.stdout
                break
        i = out.find('id="selftest"')
        assert i >= 0, f"autoteste não apareceu (navegadores tentados: {tried})"
        txt = out[i:i + 1500]
        assert "FALHA" not in txt and "RESUMO 16/16" in txt, txt
    finally:
        httpd.shutdown()


def _tx(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _msg(mid, out, inp=10, cr=1000, cc=50, tools=0, sess="S1", ts="2026-12-22T10:00:00Z"):
    content = [{"type": "tool_use", "id": f"t{mid}{i}", "name": "Bash", "input": {}} for i in range(tools)] or [{"type": "text", "text": "SEGREDO sk-abc"}]
    return {"type": "assistant", "sessionId": sess, "timestamp": ts, "cwd": "/p", "message": {"id": mid, "model": "m", "content": content, "stop_reason": "end_turn",
            "usage": {"input_tokens": inp, "cache_read_input_tokens": cr, "cache_creation_input_tokens": cc, "output_tokens": out, "output_tokens_details": {"thinking_tokens": 3}}}}


def test_agent_usage_parse_dedupe_incremental_and_privacy(tmp_path, monkeypatch):
    from aetheria import agent_usage as AU
    monkeypatch.setattr(AU, "RAW", tmp_path / "raw")
    monkeypatch.setattr(AU, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(AU, "SALT", tmp_path / "salt.key")
    tp = tmp_path / "t.jsonl"
    human = {"type": "user", "uuid": "U1", "sessionId": "S1", "message": {"role": "user", "content": "pedido com SEGREDO"}}
    toolres = {"type": "user", "uuid": "U2", "sessionId": "S1", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}}
    _tx(tp, [human, _msg("A", 5, tools=2), _msg("A", 40, tools=1), toolres, _msg("B", 7)])   # A aparece em 2 blocos: vale o maior output e a soma das ferramentas
    r = AU.ingest(tp)
    assert r["novo"] == 0 and "monitoramento" in r["nota"]                                     # primeira vez: começa "de agora"
    with open(tp, "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "uuid": "U3", "sessionId": "S1", "message": {"content": "outro pedido"}}) + "\n" + json.dumps(_msg("C", 9, tools=1)) + "\n")
        f.write('{"parcial": ')                                                                  # linha incompleta no fim: não pode ser consumida
    assert AU.ingest(tp)["novo"] == 1
    assert AU.ingest(tp)["novo"] == 0                                                            # idempotente
    AU.ingest(tp, backfill=False)
    st = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    st[os.path.normcase(str(tp))] = {"offset": 0, "prompt_id": None}
    (tmp_path / "state.json").write_text(json.dumps(st), encoding="utf-8")
    AU.ingest(tp)                                                                                # reprocessa do zero: duplicatas somem na leitura
    rs = {r["provider_output_tokens"]: r for r in AU.load()}
    assert sorted(rs) == [7, 9, 40] and rs[40]["tool_calls"] == 3
    assert len({r["prompt"] for r in AU.load()}) == 2     # A e B são do pedido U1 (tool_result não é pedido humano); C é do U3
    rep = AU.report()["all_time"]
    assert rep["calls"] == 3 and rep["output_tokens"] == 56 and rep["cache_hit_pct"] == round(100 * 3000 / (3000 + 30 + 150), 1)
    raw = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "raw").glob("claude_usage_*.jsonl"))
    assert "SEGREDO" not in raw and "pedido" not in raw and "sk-abc" not in raw                  # nenhum texto vaza


def test_collect_claude_without_hook_and_case_insensitive_state(tmp_path, monkeypatch):
    from aetheria import agent_usage as AU
    monkeypatch.setattr(AU, "RAW", tmp_path / "raw")
    monkeypatch.setattr(AU, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(AU, "SALT", tmp_path / "salt.key")
    proj = tmp_path / "projects" / "C--proj"
    proj.mkdir(parents=True)
    tp = proj / "s.jsonl"
    _tx(tp, [{"type": "user", "uuid": "U1", "sessionId": "S1", "message": {"content": "pedido"}}, _msg("A", 5)])
    old = proj / "velho.jsonl"
    _tx(old, [_msg("V", 11)])
    os.utime(old, (time.time() - 3 * 86400,) * 2)                                               # fora da janela: não é lido
    assert AU.collect_claude(tmp_path / "projects")["novos"] == 1                                 # sessão sem hook: lida do início
    with open(tp, "a", encoding="utf-8") as f:
        f.write(json.dumps(_msg("B", 7)) + "\n")
    assert AU.collect_claude(tmp_path / "projects")["novos"] == 1                                 # só o trecho novo
    if os.name == "nt":   # a outra grafia do mesmo arquivo continua do mesmo ponto, sem reler
        assert AU.ingest(str(tp).replace("C--proj", "c--proj"))["novo"] == 0
    assert sorted(r["provider_output_tokens"] for r in AU.load()) == [5, 7]
    assert len(json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))) == 1


def test_vsix_package_has_manifest_sprites_and_safe_csp(tmp_path):
    import shutil
    import xml.etree.ElementTree as ET
    import zipfile
    sys.path.insert(0, str(AETH / "scripts"))
    import build_vsix
    p = build_vsix.build(tmp_path)
    with zipfile.ZipFile(p) as z:
        names = set(z.namelist())
        ns = {"v": "http://schemas.microsoft.com/developer/vsx-schema/2011"}
        ident = ET.fromstring(z.read("extension.vsixmanifest")).find("v:Metadata/v:Identity", ns)
        pkg = json.loads(z.read("extension/package.json"))
        ext = z.read("extension/extension.js").decode("utf-8")
    assert {"[Content_Types].xml", "extension/package.json", "extension/extension.js", "extension/media/view.js", "extension/media/view.css", "extension/media/icon.svg"} <= names
    assert {f"extension/media/sprites/{w}_{k}.png" for w in ("merlyn", "forge", "aelyn") for k in ("idle", "act")} <= names
    assert ident.get("Id") == pkg["name"] and ident.get("Version") == pkg["version"] and ident.get("Publisher") == pkg["publisher"]
    assert "default-src 'none'" in ext and "script-src 'nonce-" in ext                            # webview sem script de fora
    node = shutil.which("node")
    if not node:
        pytest.skip("node ausente: sem checagem do JavaScript")
    for f in ("extension.js", "media/view.js"):
        assert subprocess.run([node, "--check", str(AETH / "vscode" / f)], capture_output=True).returncode == 0
    js = ("const M=require('module');const o=M._load;M._load=(r,...a)=>r==='vscode'?{workspace:{getConfiguration:()=>({get:()=>'http://exemplo.com:1'})}}:o(r,...a);"
          "const e=require(process.argv[1]);"
          "const s=e.toSnapshot({today:{total:{requests:7,tokens_saved_cf:12003,saving_pct_cf:61.4},by_agent:{cli:{requests:1,tokens_saved_cf:6661,saving_pct_cf:80}}}},"
          "{by_agent:[{agent:'claude-code',label:'Claude Code',today:{calls:3,fresh_input_tokens:10,output_tokens:5,cache_hit_pct:null}}]});"
          "console.log(JSON.stringify({s,k:e.K(12003),p:e.PCT(61.4),off:e.toSnapshot(null,null).isOnline}))")
    r = subprocess.run([node, "-e", js, str(AETH / "vscode" / "extension.js")], capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout)
    assert out["k"] == "12,0k" and out["p"] == "61,4%" and out["off"] is False
    assert out["s"]["saved"] == 12003 and out["s"]["savings"][0]["name"] == "cli" and out["s"]["agents"][0]["cache"] is None


def test_hook_never_fails(tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "AETHERIA_ENGINE_ROOT": str(tmp_path)}   # erros provocados não vão para a telemetria real
    for stdin in ("", "lixo{", json.dumps({"transcript_path": str(tmp_path / "nao_existe.jsonl")}), json.dumps({"transcript_path": 123})):
        r = subprocess.run([sys.executable, str(AETH / "aetheria" / "hook.py")], input=stdin, capture_output=True, text=True, env=env, timeout=60)
        assert r.returncode == 0 and r.stdout == ""
    assert len((tmp_path / "telemetry" / "raw" / "hook_errors.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_claude_hook_install_is_idempotent_and_preserves_others(tmp_path, monkeypatch):
    from aetheria import install as I
    home = tmp_path / "h"
    (home / ".claude").mkdir(parents=True)
    other = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "outro-hook"}]}]}, "model": "x"}
    (home / ".claude" / "settings.json").write_text(json.dumps(other), encoding="utf-8")
    monkeypatch.setattr(I, "HOME", home)
    monkeypatch.setattr(I, "BK", tmp_path / "bk")
    assert I.claude_hook(True)["alterado"] == ["+PostToolUse", "+Stop", "+SessionEnd", "+SessionStart"] and I.claude_hook(True)["alterado"] == []
    s = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["model"] == "x" and s["hooks"]["Stop"][0]["hooks"][0]["command"] == "outro-hook" and len(s["hooks"]["Stop"]) == 2
    assert I.claude_hook(False)["alterado"] == ["-PostToolUse", "-Stop", "-SessionEnd", "-SessionStart"]
    s = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert len(s["hooks"]["Stop"]) == 1 and s["hooks"]["Stop"][0]["hooks"][0]["command"] == "outro-hook"


# ----------------------------------------------------------------------------- consumo multi-agente (Codex, Ollama local e cloud, Antigravity)
def _iso(monkeypatch, tmp_path):
    from aetheria import agent_usage as AU
    monkeypatch.setattr(AU, "TEL", tmp_path)
    monkeypatch.setattr(AU, "RAW", tmp_path / "raw")
    monkeypatch.setattr(AU, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(AU, "CODEX_STATE", tmp_path / "codex_state.json")
    monkeypatch.setattr(AU, "AG_STATE", tmp_path / "ag_tokens_state.json")
    monkeypatch.setattr(AU, "AG_BRAINS", [])
    monkeypatch.setattr(AU, "SALT", tmp_path / "salt.key")
    return AU


def _tc(ts, last, total):
    z = {"input_tokens": 0, "cached_input_tokens": 0, "cache_write_input_tokens": 0, "output_tokens": 0, "reasoning_output_tokens": 0, "total_tokens": 0}
    return {"timestamp": ts, "type": "event_msg", "payload": {"type": "token_count", "info": {"last_token_usage": {**z, **last}, "total_token_usage": {**z, **total}, "model_context_window": 258400}}}


def test_codex_collector_exact_totals_dedupe_and_privacy(tmp_path, monkeypatch):
    AU = _iso(monkeypatch, tmp_path)
    d = tmp_path / "sessions" / "2026" / "12" / "22"
    d.mkdir(parents=True)
    f = d / "rollout-2026-12-22T10-00-00-abc.jsonl"
    rows = [{"timestamp": "2026-12-22T10:00:00Z", "type": "session_meta", "payload": {"id": "SESS-1", "cwd": "/segredo/proj"}},
            {"timestamp": "2026-12-22T10:00:01Z", "type": "turn_context", "payload": {"model": "gpt-x", "effort": "high"}},
            {"timestamp": "2026-12-22T10:00:02Z", "type": "response_item", "payload": {"type": "message", "content": [{"text": "TEXTO SECRETO sk-zzz"}]}},
            _tc("2026-12-22T10:00:03Z", {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50, "reasoning_output_tokens": 20, "total_tokens": 1050},
                {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50, "reasoning_output_tokens": 20, "total_tokens": 1050}),
            {"timestamp": "2026-12-22T10:00:04Z", "type": "event_msg", "payload": {"type": "token_count", "info": None}},
            _tc("2026-12-22T10:00:05Z", {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50, "reasoning_output_tokens": 20, "total_tokens": 1050},
                {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50, "reasoning_output_tokens": 20, "total_tokens": 1050}),   # evento repetido
            _tc("2026-12-22T10:00:06Z", {"input_tokens": 1200, "cached_input_tokens": 1000, "output_tokens": 30, "total_tokens": 1230},
                {"input_tokens": 2200, "cached_input_tokens": 1400, "output_tokens": 80, "reasoning_output_tokens": 20, "total_tokens": 2280})]
    _tx(f, rows)
    r1 = AU.collect_codex(tmp_path / "sessions")
    assert r1["novos"] == 2
    assert AU.collect_codex(tmp_path / "sessions")["novos"] == 0                                   # idempotente
    recs = sorted(AU.load(), key=lambda r: r["ts_utc"])
    assert [r["provider_input_tokens"] for r in recs] == [600, 200] and [r["provider_cache_read_tokens"] for r in recs] == [400, 1000]
    assert [r["provider_output_tokens"] for r in recs] == [50, 30] and recs[0]["thinking_tokens"] == 20 and recs[0]["model"] == "gpt-x" and recs[0]["agent"] == "codex"
    assert AU.verify_codex(tmp_path / "sessions") == {"sessoes_conferidas": 1, "iguais": 1, "divergentes": 0, "detalhe": []}   # soma das chamadas = total final
    with open(f, "a", encoding="utf-8") as fh:                                                      # crescimento incremental + linha parcial
        fh.write(json.dumps(_tc("2026-12-22T10:01:00Z", {"input_tokens": 100, "output_tokens": 10, "total_tokens": 110}, {"input_tokens": 2300, "cached_input_tokens": 1400, "output_tokens": 90, "reasoning_output_tokens": 20, "total_tokens": 2390})) + "\n")
        fh.write('{"parcial": ')
    assert AU.collect_codex(tmp_path / "sessions")["novos"] == 1
    raw = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "raw").glob("usage_codex_*.jsonl"))
    assert "SECRETO" not in raw and "sk-zzz" not in raw and "/segredo" not in raw and "SESS-1" not in raw   # nenhum texto, caminho ou id cru
    rep = AU.report("codex")
    assert rep["all_time"]["calls"] == 3 and rep["by_model"][0]["model"] == "gpt-x"


class _FakeOllama:
    """Ollama falso: NDJSON em streaming, JSON único, formato OpenAI com usage e erro 404."""
    def __init__(self):
        import http.server
        import threading

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *a):
                pass

            def do_POST(self):
                b = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path == "/api/chat" and b.get("stream", True):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.end_headers()
                    for t in ("Olá", " mundo"):
                        self.wfile.write((json.dumps({"model": b["model"], "message": {"content": t}, "done": False}) + "\n").encode())
                        self.wfile.flush()
                    self.wfile.write((json.dumps({"model": b["model"], "done": True, "done_reason": "stop", "prompt_eval_count": 321, "eval_count": 45, "total_duration": 9}) + "\n").encode())
                elif self.path == "/api/generate":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"response": "x", "done": True, "prompt_eval_count": 7, "eval_count": 3}).encode())
                elif self.path == "/v1/chat/completions":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"choices": [], "usage": {"prompt_tokens": 11, "completion_tokens": 5}}).encode())
                elif self.path == "/api/chat":   # stream=false sem contadores: tem de virar null, não zero
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(json.dumps({"done": True}).encode())
                else:
                    self.send_response(404)
                    self.end_headers()
                    self.wfile.write(b'{"error":"nao"}')

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"models":[]}')

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


def test_ollama_meter_counts_local_and_cloud_without_storing_content(tmp_path, monkeypatch):
    import urllib.request
    AU = _iso(monkeypatch, tmp_path)
    from aetheria import ollama_meter as OM
    fake = _FakeOllama()
    px = OM.start_background(0, f"127.0.0.1:{fake.port}")
    pport = px.server_address[1]

    def post(path, body):
        rq = urllib.request.Request(f"http://127.0.0.1:{pport}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer sk-nao-gravar"})
        try:
            with urllib.request.urlopen(rq, timeout=30) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
    try:
        st, body = post("/api/chat", {"model": "qwen3:8b", "messages": [{"role": "user", "content": "PROMPT-SECRETO"}]})
        assert st == 200 and body.count(b"\n") == 3 and b'"eval_count": 45' in body                 # corpo repassado intacto (streaming)
        post("/api/chat", {"model": "glm-5.3-flash:cloud", "messages": []})
        post("/api/generate", {"model": "kimi-k3.1-pro:cloud", "prompt": "x", "stream": False})
        post("/v1/chat/completions", {"model": "llama3.1:8b", "messages": []})
        post("/api/chat", {"model": "m-sem-contador", "stream": False})
        assert post("/api/inexistente", {"model": "z"})[0] == 404
        with urllib.request.urlopen(f"http://127.0.0.1:{pport}/api/tags", timeout=10) as r:        # rota não medida passa direto
            assert json.loads(r.read()) == {"models": []}
    finally:
        px.shutdown()
        fake.srv.shutdown()
    rs = AU.load()
    by = {(r["model"], r["endpoint"]): r for r in rs}
    assert len(rs) == 5 and "z" not in {r["model"] for r in rs}                                    # rota desconhecida e GET não entram
    a = by[("qwen3:8b", "/api/chat")]
    assert (a["provider_input_tokens"], a["provider_output_tokens"], a["is_cloud"], a["agent"], a["stream"]) == (321, 45, False, "ollama", True)
    assert by[("glm-5.3-flash:cloud", "/api/chat")]["is_cloud"] is True
    assert by[("kimi-k3.1-pro:cloud", "/api/generate")]["provider_input_tokens"] == 7 and by[("kimi-k3.1-pro:cloud", "/api/generate")]["is_cloud"] is True
    assert by[("llama3.1:8b", "/v1/chat/completions")]["provider_output_tokens"] == 5
    assert by[("m-sem-contador", "/api/chat")]["provider_input_tokens"] is None                    # ausente = null, nunca zero falso
    raw = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "raw").glob("usage_ollama_*.jsonl"))
    assert "PROMPT-SECRETO" not in raw and "sk-nao-gravar" not in raw and "Olá" not in raw
    rep = AU.report("ollama")
    assert rep["all_time"]["cloud_calls"] == 2 and {m["cloud"] for m in rep["by_model"]} == {True, False}
    assert AU.line().startswith("Ollama 5 chamadas") and "2 cloud" in AU.line()


def test_ollama_meter_upstream_down_and_loopback_only(tmp_path, monkeypatch):
    import urllib.request
    AU = _iso(monkeypatch, tmp_path)
    from aetheria import ollama_meter as OM
    px = OM.start_background(0, "127.0.0.1:1")                                                      # porta sem servidor
    try:
        rq = urllib.request.Request(f"http://127.0.0.1:{px.server_address[1]}/api/chat", data=b'{"model":"m"}', headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(rq, timeout=20)
            raise AssertionError("devia dar 502")
        except urllib.error.HTTPError as e:
            assert e.code == 502
    finally:
        px.shutdown()
    assert AU.load() == []                                                                          # falha de rede não vira consumo
    with pytest.raises(SystemExit):
        OM.serve(0, "10.0.0.5:11434")


def test_antigravity_records_activity_with_null_tokens(tmp_path, monkeypatch):
    import sqlite3
    AU = _iso(monkeypatch, tmp_path)
    d = tmp_path / "conv"
    d.mkdir()
    c = sqlite3.connect(d / "abc.db")
    c.execute("create table gen_metadata (idx integer, data blob)")
    c.executemany("insert into gen_metadata values (?,?)", [(1, b"\x08\x01"), (2, b"\x08\x02")])
    c.commit()
    c.close()
    assert AU.collect_antigravity(d)["novos"] == 1 and AU.collect_antigravity(d)["novos"] == 0
    r = AU.load()[0]
    assert r["agent"] == "antigravity" and r["provider_input_tokens"] is None and r["provider_output_tokens"] is None and r["generation_records"] == 2
    s = AU.report("antigravity")["all_time"]
    assert s["calls"] == 1 and s["calls_with_tokens"] == 0 and s["input_tokens"] == 0 and s["mean_context_per_call"] is None


def test_antigravity_tokens_from_transcripts_replace_activity(tmp_path, monkeypatch):
    import sqlite3
    AU = _iso(monkeypatch, tmp_path)
    d = tmp_path / "conv"
    d.mkdir()
    c = sqlite3.connect(d / "convQZ.db")
    c.execute("create table gen_metadata (idx integer, data blob)")
    c.commit()
    c.close()
    AU.collect_antigravity(d)                                                                     # linha de atividade (tokens null) da conversa convQZ
    logs = tmp_path / ".gemini" / "antigravity-cli" / "brain" / "convQZ" / ".system_generated" / "logs"
    logs.mkdir(parents=True)
    tp = logs / "transcript.jsonl"
    rows = [{"step_index": 0, "type": "USER", "created_at": "2026-12-20T10:00:00Z", "content": "pedido SEGREDO"},
            {"step_index": 1, "created_at": "2026-12-20T10:00:05Z", "model": "gemini-x", "input_tokens": 100, "cache_read_tokens": 900, "output_tokens": 40,
             "content": "resposta SEGREDO", "thinking": "SEGREDO", "tool_calls": [{"name": "a"}, {"name": "b"}]}]
    tp.write_text("".join(json.dumps(r) + "\n" for r in rows) + '{"parcial": ', encoding="utf-8")
    roots = [tmp_path / ".gemini" / "antigravity-cli" / "brain"]
    assert AU.collect_antigravity_tokens(roots)["novos"] == 1 and AU.collect_antigravity_tokens(roots)["novos"] == 0
    with open(tp, "a", encoding="utf-8") as f:   # completa a linha parcial (passo sem tokens) e acrescenta um passo
        f.write('1}\n' + json.dumps({"step_index": 3, "created_at": "2026-12-20T10:01:00Z", "model": "gemini-x", "input_tokens": 5, "cache_read_tokens": 1000, "output_tokens": 7}) + "\n")
    assert AU.collect_antigravity_tokens(roots)["novos"] == 1
    s = AU.report("antigravity")["all_time"]
    assert s["calls"] == 2 and s["calls_with_tokens"] == 2                                         # a atividade da mesma conversa some
    assert s["input_tokens"] == 105 and s["cache_read_tokens"] == 1900 and s["output_tokens"] == 47 and s["tool_calls"] == 2
    r = [x for x in AU.load() if x["agent"] == "antigravity"][0]
    assert r["client"] == "cli" and r["thinking_tokens"] is None and r["provider_cache_creation_tokens"] is None
    raw = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "raw").glob("*.jsonl"))
    assert "SEGREDO" not in raw and "convQZ" not in raw                                               # nem texto nem id cru
