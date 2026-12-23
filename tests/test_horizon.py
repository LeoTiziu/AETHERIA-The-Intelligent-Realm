"""Testes do HORIZON (contextos grandes) do AETHERIA. Sem LLM e sem rede; transcripts sintéticos e repositório git temporário."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

AETH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AETH))

from aetheria import horizon as H  # noqa: E402
from aetheria import mcp_server as MS  # noqa: E402
from aetheria import models as MD  # noqa: E402


@pytest.fixture(autouse=True)
def _events_fora_da_telemetria_real(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "EVENTS", tmp_path / "events")


def u(i, cr, cc, o=5):
    return {"input_tokens": i, "cache_read_input_tokens": cr, "cache_creation_input_tokens": cc, "output_tokens": o}


def transcript(tmp: Path, cwd: Path, last_active: int) -> Path:
    lines = [
        {"type": "user", "cwd": str(cwd), "message": {"role": "user", "content": [
            {"type": "text", "text": "<ide_opened_file>x.py</ide_opened_file>\nexecute o prompt"},
            {"type": "document", "title": "PROMPT.md", "source": {"type": "text", "data": "não altere schema.sql; o cliente rejeitou Redis"}}]}},
        {"type": "assistant", "cwd": str(cwd), "message": {"id": "m1", "model": "claude-x", "usage": u(2, 0, 34000),
                                                           "content": [{"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "src/app.py"}}]}},
        {"type": "user", "cwd": str(cwd), "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "print(1)"}]}},
        {"type": "user", "cwd": str(cwd), "message": {"content": "<task-notification>job done</task-notification>"}},
        {"type": "user", "cwd": str(cwd), "isMeta": True, "message": {"content": "meta"}},
        {"type": "user", "cwd": str(cwd), "message": {"content": "essa coluna precisa continuar nullable"}},
        {"type": "assistant", "cwd": str(cwd), "message": {"id": "m2", "model": "claude-x", "usage": u(3, last_active - 1000, 997),
                                                           "content": [{"type": "text", "text": "Feito: corrigi o bug."}]}},
    ]
    p = tmp / "sess-1234.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    return p


def git_repo(tmp: Path) -> Path:
    r = tmp / "repo"
    (r / "src").mkdir(parents=True)
    (r / "src" / "app.py").write_text("print(0)\n")
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-q", "-m", "i"]):
        subprocess.run(["git", *c], cwd=r, check=True, capture_output=True)
    (r / "src" / "app.py").write_text("print(1)\n")
    return r


def test_frozen_studies_verified_and_thresholds():
    assert H.verify(H.FROZEN_HYBRID)["ok"] and H.verify(H.FROZEN_LH)["ok"]
    assert H.thresholds() == {"full_below": 30000, "prepare_until": 60000, "selective_until": 100000}
    assert [H.zone(x) for x in (None, 29999, 30000, 60000, 100000)] == ["FULL", "FULL", "PREPARE", "SELECTIVE", "PRESSURE"]


def test_status_reads_active_context_and_zone(tmp_path):
    p = transcript(tmp_path, tmp_path, 160000)
    st = H.status(transcript_path=str(p))
    assert st["ok"] and st["floor_tokens"] == 34002 and st["active_context_tokens"] == 160000
    assert st["conversation_tokens"] == 160000 - 34002 and st["zone"] == "PRESSURE" and "handoff" in st["recommendation"]
    assert H.status(transcript_path=str(transcript(tmp_path, tmp_path, 50000)))["zone"] == "FULL"


def test_handoff_keeps_requests_and_documents_verbatim_and_filters_noise(tmp_path):
    repo = git_repo(tmp_path)
    p = transcript(tmp_path, repo, 140000)          # conversa = 140000 − 34002 = 105998 → PRESSURE
    r = H.handoff(transcript_path=str(p), repo=repo, next_request="agora rode os testes", save=False)
    h = r["handoff"]
    for frag in ("execute o prompt", "[documento anexado: PROMPT.md]", "não altere schema.sql; o cliente rejeitou Redis", "essa coluna precisa continuar nullable",
                 "agora rode os testes", "src/app.py"):
        assert frag in h, frag
    assert "ide_opened_file" not in h and "task-notification" not in h and "meta" not in h.split("## Current repository state")[0].split("Request")[-1]
    assert r["requests_included"] == 2 and r["zone"] == "PRESSURE"
    assert "Feito: corrigi o bug." not in h            # PRESSURE: handoff mínimo, sem a última resposta
    r2 = H.handoff(transcript_path=str(transcript(tmp_path, repo, 110000)), repo=repo, save=False)   # 75998 → SELECTIVE
    assert "Feito: corrigi o bug." in r2["handoff"] and r2["zone"] == "SELECTIVE"


def test_long_requests_are_cut_with_pointer(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "MAX_REQUEST_CHARS", 20)
    repo = git_repo(tmp_path)
    r = H.handoff(transcript_path=str(transcript(tmp_path, repo, 120000)), repo=repo, save=False)
    assert r["requests_cut"] >= 1 and "pedido cortado pelo AETHERIA" in r["handoff"]


def test_session_models_in_catalog_with_evidence_read_from_reports():
    ids = {c["id"]: c for c in MD.list_models()}
    assert ids["merlyn-lh-1"]["kind"] == "session" and ids["aelyn-hybrid-1"]["kind"] == "session" and ids["merlyn-1"]["kind"] == "request"
    P = json.loads((H.CRH / "05_PILOT" / "POOLED_RESULTS.json").read_text(encoding="utf-8"))["summary"]["TREATED"]
    e = ids["aelyn-hybrid-1"]["evidence"][0]
    assert e["provider_tokens_ratio"] == P["provider_tokens"]["ratio_of_totals"] and e["list_cost_ratio"] == P["cost_usd_list"]["ratio_of_totals"]
    with pytest.raises(ValueError, match="SESSÃO"):
        MD.resolve("merlyn-lh-1", "P11")


def test_mcp_lists_and_calls_long_context_tools(tmp_path):
    names = {t["name"] for t in MS.TOOLS}
    assert {"aetheria_context_status", "aetheria_handoff", "aetheria_session"} <= names
    out = MS.call_tool("aetheria_context_status", {"transcript_path": str(transcript(tmp_path, tmp_path, 140000))})
    assert out["zone"] == "PRESSURE"
    r = MS.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "aetheria_session", "arguments": {"action": "ask", "session_id": "nope", "question": "q"}}})
    assert r["result"]["isError"] is True


def test_lh_session_prompt_within_ceiling_and_keeps_facts(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "LH_SESSIONS", tmp_path / "lh")
    S = H.LHSessions()
    sid = S.start("t1")["session_id"]
    S.add(sid, "Decision: the release branch for this task is rel-4242. Remember it.", kind="user")
    code = "\n\n".join(f"def f{i}(x):\n    return helper_{i}(x) + {i}\n" for i in range(400))
    for k in range(5):
        S.add(sid, code.replace("helper_", f"h{k}_"), path=f"pkg/m{k}.py")
    r = S.ask(sid, "What is the current release branch for this task?")
    from morsm_ai.long_horizon.config import prompt_ceiling
    assert r["usage"]["input_tokens_logical"] <= prompt_ceiling(S.cfg)
    assert "rel-4242" in r["messages"][1]["content"]
    assert r["usage"]["full_history_tokens_logical_cf"] > r["usage"]["input_tokens_logical"] and r["usage"]["saving_pct_cf"] > 0
    assert S.info(sid)["critical_facts"] == 1
    with pytest.raises(FileExistsError):
        H.LHSessions().start("t1")          # mesma id já existe em disco: nunca sobrescreve


def test_statusline_shows_zone(tmp_path):
    p = transcript(tmp_path, tmp_path, 140000)
    r = subprocess.run([sys.executable, str(AETH / "aetheria" / "statusline.py")], input=json.dumps({"transcript_path": str(p)}), capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    assert "PRESSURE" in r.stdout and "aeth handoff" in r.stdout


def test_handoff_and_session_ask_are_recorded_for_the_panel_without_text(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "HANDOFFS", tmp_path / "handoffs")
    monkeypatch.setattr(H, "LH_SESSIONS", tmp_path / "lh")
    assert H.activity()["all_time"]["handoffs"] == 0
    repo = git_repo(tmp_path)
    H.handoff(transcript_path=str(transcript(tmp_path, repo, 140000)), repo=repo)
    S = H.LHSessions()
    S.start("p1")
    S.add("p1", "segredo_do_usuario = 1\n" * 50, path="a.py")
    r = S.ask("p1", "what?")
    a = H.activity()
    assert a["today"]["handoffs"] == 1 and a["last_handoffs"][0]["active_context_tokens"] == 140000
    assert a["today"]["session_asks"] == 1 and a["today"]["tokens_saved_cf"] == r["usage"]["tokens_saved_cf"]
    raw = "".join(f.read_text(encoding="utf-8") for f in H.EVENTS.glob("horizon_*.jsonl"))
    assert "segredo_do_usuario" not in raw and "schema.sql" not in raw


def test_today_is_the_local_day(monkeypatch):
    """Uma chamada às 23:30 locais de ontem não pode contar como hoje, mesmo que em UTC já seja outro dia."""
    from datetime import datetime, timedelta, timezone

    from aetheria import agent_usage as AU
    from aetheria import live as LV
    mid = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    iso = lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")  # noqa: E731
    before, after = iso(mid - timedelta(minutes=30)), iso(mid + timedelta(seconds=1))
    assert LV.local_day(after) == LV.local_day() != LV.local_day(before)
    assert before < LV.day_start_utc() < after
    rows = [{"agent": "claude-code", "session": "s", "msg": m, "ts_utc": t, "model": "x", "provider_input_tokens": 1, "provider_output_tokens": 1} for m, t in (("a", before), ("b", after))]
    monkeypatch.setattr(AU, "load", lambda days=None: rows)
    r = AU.report()
    assert r["today"]["calls"] == 1 and r["by_agent"][0]["today"]["calls"] == 1 and r["all_time"]["calls"] == 2


def test_zone_is_right_when_big_attachments_surround_the_calls(tmp_path):
    p = transcript(tmp_path, tmp_path, 140000)
    big = json.dumps({"type": "user", "message": {"content": "x" * 1_700_000}})
    p.write_text(big + "\n" + p.read_text(encoding="utf-8") + big + "\n", encoding="utf-8")
    st = H.status(transcript_path=str(p))
    assert st["floor_tokens"] == 34002 and st["active_context_tokens"] == 140000 and st["zone"] == "PRESSURE"
