"""Testes do MORSM-AI Static (sem LLM, sem rede): equivalência com as decisões/prompt congelados do 10-ROBUST, integridade, interfaces."""
import json
import socket
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
RB = ROOT / "planning" / "10ROBUST"


@pytest.fixture(autouse=True)
def no_net(monkeypatch):
    real = socket.socket.connect

    def guard(self, addr, *a, **k):
        if isinstance(addr, tuple) and len(addr) >= 2 and (addr[1] == 11434 or addr[0] not in ("127.0.0.1", "localhost", "::1")):
            raise RuntimeError("rede bloqueada em teste")
        return real(self, addr, *a, **k)
    monkeypatch.setattr(socket.socket, "connect", guard)


@pytest.fixture(scope="module")
def eng():
    from morsm_ai.static.engine import MorsmStatic
    return MorsmStatic(telemetry=None)


@pytest.fixture(scope="module")
def sample():
    cases = {c["case_id"]: c for c in json.loads((RB / "corpus" / "corpus_10ROB_dev_public.json").read_text(encoding="utf-8"))["cases"]}
    D = pd.read_csv(RB / "plan" / "P11_DECISIONS_10ROB_DEV.csv")
    D = pd.concat([D[D.acao_P11 == a].head(4) for a in D.acao_P11.unique()] + [D.sample(24, random_state=0)]).drop_duplicates("case_id")
    return cases, D


def test_research_module_not_imported(eng):
    assert getattr(sys.modules.get("run_08b1r"), "__morsm_static_stub__", True)


def test_p11_decisions_equal_frozen(eng, sample):
    cases, D = sample
    for r in D.itertuples():
        c = cases[r.case_id]
        d = eng.decide(c["context"], c["question"], "P11")
        assert d.action == r.acao_P11, (r.case_id, d.action, r.acao_P11)
        assert d.ood == bool(r.ood_flag)


def test_prompts_equal_plan(eng, sample):
    cases, D = sample
    P = pd.read_csv(RB / "plan" / "PHYSICAL_PLAN_10ROB_DEV.csv").set_index("physical_attempt_id")
    for cid in D.case_id.head(10):
        c = cases[cid]
        for pol in ("M0", "M1", "MX_b20_AX_N", "MX_b40_E_RN", "P11"):
            d = eng.decide(c["context"], c["question"], pol)
            row = P.loc[f"DEV__{cid}__{pol}"]
            assert d.prompt_sha256 == row.prompt_sha256 and d.T_in == int(row.T_in_expected), (cid, pol)


def test_p11g_fallback(eng, sample):
    cases, D = sample
    g = D[D.kind.isin(["git_diff", "mixed"])].head(3)
    for cid in g.case_id:
        c = cases[cid]
        assert eng.decide(c["context"], c["question"], "P11G").action == "M0"


def test_verify_and_cli_json(tmp_path):
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "MORSM_STATIC_TELEMETRY": str(tmp_path / "t.jsonl"), "MORSM_NO_REAL_LLM": "1"}
    r = subprocess.run([sys.executable, "-m", "morsm_ai.static", "verify"], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and '"ok": true' in r.stdout
    req = json.dumps({"context": "2026-01-01 INFO start\n2026-01-01 ERROR request req-abc failed code=E123\n" * 30, "question": "Which request failed with code E123?"})
    r = subprocess.run([sys.executable, "-m", "morsm_ai.static", "json"], cwd=ROOT, input=req, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-800:]
    o = json.loads(r.stdout)
    assert o["T_in"] <= o["T_in_baseline"] and o["system"] and o["user"]
    r = subprocess.run([sys.executable, "-m", "morsm_ai.static", "dashboard", "--out", str(tmp_path / "d.html")], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and (tmp_path / "d.html").exists()
