"""Testes do AETHERIA (sem LLM real; telemetria em diretório temporário via MORSM_CONFIG)."""
import json
import os
import socket
import subprocess
import sys
import threading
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
    assert {m["id"] for m in ms} == {"merlyn-1", "aelyn-1", "forge-1", "passthrough"}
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
    assert run("--version").stdout.strip().startswith("AETHERIA 0.1.0")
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
    assert {t["name"] for t in out[2]["result"]["tools"]} == {"aetheria_optimize", "aetheria_chat", "aetheria_models", "aetheria_usage", "aetheria_feedback"}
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
    assert set(MD.CATALOG) == {"merlyn-1", "aelyn-1", "forge-1", "passthrough"}
    for old, new in (("aetheria-trim-1", "merlyn-1"), ("aetheria-guard-1", "aelyn-1"), ("aetheria-lossless-0", "forge-1"), ("aetheria-passthrough", "passthrough"),
                     ("trim", "merlyn-1"), ("guard", "aelyn-1"), ("lossless", "forge-1"), ("merlyn", "merlyn-1"), ("aelyn", "aelyn-1"), ("forge", "forge-1")):
        assert MD.resolve(old, "P11")[0] == new, old
    assert MD.resolve("forge", "P11") == ("forge-1", "M1") and MD.resolve("aelyn", "P11") == ("aelyn-1", "P11G")
    assert MD.card("merlyn-1")["realm"].startswith("MERLYN") and MD.card("aelyn-1")["realm"].startswith("AELYN") and MD.card("forge-1")["realm"].startswith("FORGE")
