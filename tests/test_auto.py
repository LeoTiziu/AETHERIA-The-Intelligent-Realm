"""Otimização automática (hook do Claude Code) e atividade por pedido. Sem LLM; tudo em pastas temporárias."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

AETH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AETH))

from aetheria import activity as AC  # noqa: E402
from aetheria import auto  # noqa: E402
from aetheria import hook as HK  # noqa: E402
from aetheria import horizon as H  # noqa: E402


@pytest.fixture(autouse=True)
def _isolado(tmp_path, monkeypatch):
    monkeypatch.setattr(auto, "RAW", tmp_path / "raw")
    monkeypatch.setattr(auto, "STATE", tmp_path / "reg" / "auto_state")
    monkeypatch.setattr(H, "EVENTS", tmp_path / "raw")
    monkeypatch.setattr(H, "HANDOFFS", tmp_path / "handoffs")


def ev(out: str, cmd="x", tool="Bash", **k):
    return {"hook_event_name": "PostToolUse", "session_id": "sess-1", "tool_name": tool, "tool_input": {"command": cmd}, "tool_response": {"stdout": out, "stderr": "", "interrupted": False}, **k}


def test_json_is_minified_without_loss_and_shape_is_kept():
    data = {"itens": [{"id": i, "nome": f"n{i}"} for i in range(80)]}
    new = auto.optimize_output(ev("\x1b[32m" + json.dumps(data, indent=4) + "\x1b[0m"))
    assert json.loads(new["stdout"]) == data and new["stderr"] == "" and new["interrupted"] is False
    t = auto.summary()["today"]
    assert t["checked"] == t["optimized"] == 1 and t["tokens_saved"] > 300


def test_plain_output_is_untouched_but_counted():
    out = "\n".join(f"linha {i} valor {i * 7}" for i in range(100))
    assert auto.optimize_output(ev(out)) is None
    t = auto.summary()["today"]
    assert t["checked"] == 1 and t["optimized"] == 0 and t["tokens_saved"] == 0


def test_repeated_output_becomes_a_note_only_inside_the_same_context():
    out = "\n".join(f"linha {i} valor {i * 7}" for i in range(100))
    auto.optimize_output(ev(out))
    assert "same output as already shown" in auto.optimize_output(ev(out))["stdout"]
    assert auto.optimize_output(ev(out, cmd="outro")) is None                  # outro comando
    assert auto.optimize_output(ev(out + "\nmudou")) is None                   # saída mudou
    assert auto.optimize_output(ev(out, agent_id="sub")) is None               # subagente não viu a primeira
    auto.forget("sess-1")
    assert auto.optimize_output(ev(out)) is None                               # conversa compactada: precisa ver de novo


def test_exact_tools_errors_and_mcp_blocks():
    big = json.dumps({"a": list(range(400))}, indent=2)
    assert auto.optimize_output(ev(big, tool="Read")) is None and auto.optimize_output(ev(big, tool="mcp__aetheria__aetheria_optimize")) is None
    e = ev("", tool="mcp__x__y")
    e["tool_response"] = [{"type": "text", "text": big}, {"type": "image", "data": "zz"}]
    new = auto.optimize_output(e)
    assert json.loads(new[0]["text"]) == json.loads(big) and new[1] == {"type": "image", "data": "zz"}


def u(i, cc, cr, o):
    return {"input_tokens": i, "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr, "output_tokens": o}


def write(p: Path) -> Path:
    n = {"i": 0}

    def ts():
        n["i"] += 1
        return f"2026-12-23T10:00:{n['i']:02d}.000Z"

    def call(mid, use, tid, name, inp):
        return {"type": "assistant", "timestamp": ts(), "message": {"id": mid, "model": "claude-x", "usage": use, "content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}}

    def res(tid, text, err=False):
        return {"type": "user", "timestamp": ts(), "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}]}}
    rd = {"file_path": "a.py"}
    lines = [{"type": "user", "timestamp": ts(), "message": {"content": "<command-name>/model</command-name>"}},
             {"type": "user", "timestamp": ts(), "message": {"content": "<ide_opened_file>x</ide_opened_file>corrija o bug; password=hunter2secret"}},
             call("m1", u(2, 1000, 30000, 10), "t1", "Read", rd), res("t1", "x = 1"),
             call("m1", u(2, 1000, 30000, 25), "t2", "Read", rd), res("t2", "x = 1"),                 # releitura sem mudança; mesmo id = mesma chamada
             call("m2", u(2, 500, 31000, 5), "t3", "Bash", {"command": "f"}), res("t3", "erro", True),
             call("m3", u(2, 500, 31500, 5), "t4", "Bash", {"command": "f"}), res("t4", "erro", True),   # repete o que falhou
             {"type": "assistant", "timestamp": ts(), "message": {"id": "s", "model": "<synthetic>", "usage": u(0, 0, 0, 0), "content": []}},
             {"type": "user", "timestamp": ts(), "message": {"content": "agora rode os testes"}},
             call("m4", u(3, 100, 32000, 7), "t5", "Edit", rd), res("t5", "ok"),
             call("m5", u(3, 100, 140000, 7), "t6", "Read", rd), res("t6", "x = 2")]                      # depois de editar não é retrabalho
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(map(json.dumps, lines)) + "\n", encoding="utf-8")
    return p


def test_each_prompt_has_calls_tokens_and_rework(tmp_path):
    a, b = AC.parse(write(tmp_path / "s.jsonl"))["prompts"]
    assert a["calls"] == 3 and a["tools"] == 4 and a["output"] == 25 + 5 + 5 and a["fresh"] == 1002 + 502 + 502 and a["cache_read"] == 92500
    assert a["rework"] == {"reread": 1, "rerun": 0, "retry_failed": 1} and "hunter2secret" not in a["text"] and a["text"].startswith("corrija o bug")
    assert b["calls"] == 2 and sum(b["rework"].values()) == 0 and b["context"] == 140103


def test_overview_lists_prompts_and_sessions(tmp_path, monkeypatch):
    from aetheria import agent_usage as AU
    write(tmp_path / "projects" / "p" / "abcdefgh-1.jsonl")
    monkeypatch.setattr(H, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(AU, "load", lambda days=None: [{"agent": "codex", "session": "c1", "ts_utc": H.utc(), "model": "gpt", "provider_input_tokens": 9, "provider_output_tokens": 1}])
    o = AC.overview()
    assert [p["text"] for p in o["prompts"]][0] == "agora rode os testes" and {s["agent"] for s in o["sessions"]} == {"claude-code", "codex"}
    c = next(s for s in o["sessions"] if s["agent"] == "claude-code")
    assert c["requests"] == 2 and c["calls"] == 5 and c["rework_events"] == 2 and c["zone"] == "PRESSURE"


def test_receipt_and_reinjection_after_compaction(tmp_path):
    p = write(tmp_path / "s.jsonl")
    r = HK.receipt(AC.last_prompt(p))
    assert "2 chamadas" in r and "🔴" in r and "sem retrabalho" in r
    out = HK.handle({"hook_event_name": "SessionStart", "source": "compact", "session_id": "s", "transcript_path": str(p)})
    text = out["hookSpecificOutput"]["additionalContext"]
    assert "corrija o bug" in text and "agora rode os testes" in text and len(text) < 10_000
    assert HK.handle({"hook_event_name": "SessionStart", "source": "startup", "transcript_path": str(p)}) is None


def test_hook_process_never_fails_and_answers_in_utf8(tmp_path):
    env = {**os.environ, "AETHERIA_ENGINE_ROOT": str(tmp_path)}       # erros de teste nunca na telemetria real
    for stdin in ("", "lixo", json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_response": "á" * 999})):
        r = subprocess.run([sys.executable, str(AETH / "aetheria" / "hook.py")], input=stdin.encode(), capture_output=True, env={**env, "PYTHONIOENCODING": "cp1252"}, timeout=30)
        assert r.returncode == 0 and r.stdout == b""


def test_autocompact_setting_is_reversible(tmp_path, monkeypatch):
    from aetheria import install as I
    monkeypatch.setattr(I, "HOME", tmp_path)
    monkeypatch.setattr(I, "BK", tmp_path / "bk")
    s = tmp_path / ".claude" / "settings.json"
    s.parent.mkdir()
    s.write_text('{"model": "opus"}', encoding="utf-8")
    I.claude_autocompact(300_000)
    assert json.loads(s.read_text(encoding="utf-8")) == {"model": "opus", "autoCompactWindow": 300_000}
    I.claude_autocompact(None)
    assert json.loads(s.read_text(encoding="utf-8")) == {"model": "opus"}
    with pytest.raises(ValueError):
        I.claude_autocompact(5000)
