"""Servidor MCP (stdio, JSON-RPC 2.0, sem dependências) do AETHERIA para Claude Code, Codex e Antigravity.

Ferramentas: aetheria_optimize, aetheria_chat (só se AETHERIA_ALLOW_LLM=1; Ollama local), aetheria_models, aetheria_usage, aetheria_feedback,
e para contextos grandes: aetheria_context_status e aetheria_handoff (Claude Code; aelyn-hybrid-1) e aetheria_session (memória de sessão; merlyn-lh-1).
Toda a saída de protocolo vai para stdout; logs vão para stderr. O motor (P11 congelada) é carregado na primeira chamada.
"""
from __future__ import annotations

import json
import os
import sys
import traceback

from . import __version__

PROTOCOL = "2025-06-18"
_engine = None
_lh = None
_client = "mcp"

TOOLS = [
    {"name": "aetheria_optimize", "description": "Reduz os tokens de um contexto longo antes de perguntar a um LLM (política P11 congelada do MORSM-AI). "
     "Devolve as messages (system+user) validadas para enviar ao LLM e o uso de tokens (economia contrafactual vs contexto completo). "
     "Use para perguntas objetivas sobre logs, código, JSON, diffs ou documentos longos.",
     "inputSchema": {"type": "object", "required": ["context", "question"], "properties": {
         "context": {"type": "string", "description": "contexto bruto"}, "question": {"type": "string", "description": "pergunta objetiva sobre o contexto"},
         "model": {"type": "string", "description": "auto | merlyn-1 | aelyn-1 | forge-1 | passthrough", "default": "auto"},
         "include_prompt": {"type": "boolean", "default": True}, "project": {"type": "string"}}}},
    {"name": "aetheria_chat", "description": "Otimiza o contexto com o AETHERIA e responde com o LLM LOCAL (Ollama 127.0.0.1). Formato de resposta: 'ANSWER: <valor>'.",
     "inputSchema": {"type": "object", "required": ["context", "question"], "properties": {
         "context": {"type": "string"}, "question": {"type": "string"}, "model": {"type": "string", "default": "auto"},
         "llm_model": {"type": "string", "description": "modelo Ollama local (padrão qwen2.5-coder:7b)"}, "project": {"type": "string"}}}},
    {"name": "aetheria_models", "description": "Catálogo de modelos do AETHERIA com a evidência confirmatória (qualidade, não inferioridade, economia).",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}},
    {"name": "aetheria_report", "description": "Relatório AO VIVO do AETHERIA: requisições, tokens economizados e % de economia hoje e no total, por agente (Claude Code, Codex, Antigravity, CLI, API). Mostre ao usuário.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aetheria_usage", "description": "Uso acumulado na telemetria local (por origem): tokens, economia contrafactual, qualidade observada.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aetheria_context_status", "description": "Contextos grandes (Claude Code): contexto ativo da sessão atual (última chamada), piso, contexto de conversa e "
     "zona do B_HYBRID (FULL/PREPARE/SELECTIVE/PRESSURE) com a recomendação. Use em sessões longas para saber quando trocar de sessão. Só leitura.",
     "inputSchema": {"type": "object", "properties": {"session_id": {"type": "string"}, "transcript_path": {"type": "string"},
                                                      "cwd": {"type": "string", "description": "pasta do projeto (padrão: a do servidor)"}}}},
    {"name": "aetheria_handoff", "description": "Contextos grandes (Claude Code): gera o texto de handoff do B_HYBRID para continuar a tarefa numa sessão NOVA com contexto pequeno "
     "(todos os pedidos do usuário verbatim, estado do git, testes opcionais, última resposta, arquivos lidos). Mostre o texto ao usuário e oriente: /clear e colar.",
     "inputSchema": {"type": "object", "properties": {"session_id": {"type": "string"}, "transcript_path": {"type": "string"}, "cwd": {"type": "string"},
                                                      "repo": {"type": "string"}, "test_command": {"type": "array", "items": {"type": "string"}, "description": "ex.: [\"python\", \"-m\", \"pytest\", \"-q\"]"},
                                                      "next_request": {"type": "string"}}}},
    {"name": "aetheria_session", "description": "Contextos grandes (LLM local): memória de sessão merlyn-lh-1 (HOT/WARM/COLD + fatos críticos + recuperação). "
     "action=start cria; add acrescenta conteúdo (kind file|user); ask devolve as messages com o prompt montado dentro do teto (e responde no Ollama local se run_llm=true); info mostra o estado.",
     "inputSchema": {"type": "object", "required": ["action"], "properties": {"action": {"type": "string", "enum": ["start", "add", "ask", "info"]},
                                                                             "session_id": {"type": "string"}, "content": {"type": "string"}, "kind": {"type": "string", "default": "file"},
                                                                             "path": {"type": "string"}, "question": {"type": "string"}, "run_llm": {"type": "boolean", "default": False},
                                                                             "llm_model": {"type": "string"}}}},
    {"name": "aetheria_feedback", "description": "Registra se a resposta de uma requisição do AETHERIA estava correta (rótulo observado, melhora as métricas).",
     "inputSchema": {"type": "object", "required": ["request_id", "value"], "properties": {"request_id": {"type": "string"}, "value": {"type": "number"},
                                                                                         "source": {"type": "string", "default": "user_feedback"}}}},
]


def engine():
    global _engine
    if _engine is None:
        from .engine import Engine
        _engine = Engine()
    return _engine


def call_tool(name: str, a: dict) -> dict:
    from . import models as MD
    if name == "aetheria_models":
        if a.get("id"):
            return MD.card(MD.ALIASES.get(a["id"], a["id"]))
        return {"models": [{k: c[k] for k in ("id", "kind", "policy", "status", "summary")} | ({"confirmatory": [e for e in c["evidence"] if e["type"] == "confirmatory"]}
                           if c["kind"] == "request" else {"evidence_exploratory": c["evidence"], "use": c.get("use")}) for c in MD.list_models()]}
    if name == "aetheria_context_status":
        from . import horizon as HZ
        return HZ.status(a.get("session_id"), a.get("cwd") or os.getcwd(), a.get("transcript_path"))
    if name == "aetheria_handoff":
        from . import horizon as HZ
        return HZ.handoff(a.get("session_id"), a.get("cwd") or os.getcwd(), a.get("transcript_path"), a.get("repo"), a.get("test_command"), a.get("next_request"))
    if name == "aetheria_session":
        global _lh
        from . import horizon as HZ
        if _lh is None:
            _lh = HZ.LHSessions()
        act = a["action"]
        if act == "start":
            return _lh.start(a.get("session_id"))
        if act == "add":
            return _lh.add(a["session_id"], a["content"], a.get("kind", "file"), a.get("path"))
        if act == "ask":
            if a.get("run_llm") and os.environ.get("AETHERIA_ALLOW_LLM") != "1":
                raise PermissionError("run_llm desabilitado: defina AETHERIA_ALLOW_LLM=1 na configuração do servidor MCP")
            return _lh.ask(a["session_id"], a["question"], bool(a.get("run_llm")), a.get("llm_model"))
        if act == "info":
            return _lh.info(a["session_id"])
        raise ValueError(f"action desconhecida: {act}")
    if name == "aetheria_report":
        from .live import line, report
        out = {**report(), "linha": line(_client)}
        try:
            from . import agent_usage as AU
            AU.collect_all()
            rep = AU.report()
            out["claude_code_hoje"] = AU.report("claude-code")["today"]
            out["agentes_hoje"] = {a["agent"]: a["today"] for a in rep["by_agent"]}
        except Exception:  # noqa: BLE001
            pass
        return out
    if name == "aetheria_usage":
        return engine().usage()
    if name == "aetheria_feedback":
        engine().feedback(a["request_id"], float(a["value"]), a.get("source", "user_feedback"))
        return {"ok": True}
    if name in ("aetheria_optimize", "aetheria_chat"):
        chat = name == "aetheria_chat"
        if chat and os.environ.get("AETHERIA_ALLOW_LLM") != "1":
            raise PermissionError("aetheria_chat desabilitado: defina AETHERIA_ALLOW_LLM=1 na configuração do servidor MCP")
        r = engine().optimize(a["context"], a["question"], model=a.get("model"), origin="real_world", project=a.get("project"), run_llm=chat, llm_model=a.get("llm_model"),
                              run_id=f"mcp:{_client}")
        if not chat and not a.get("include_prompt", True):
            r.pop("messages", None)
        r.pop("context_view", None)
        try:
            from .live import line
            u = r.get("usage") or {}
            r["report"] = (f"AETHERIA ({r['model']}): {u.get('baseline_input_tokens_logical_cf')} → {u.get('input_tokens_logical')} tokens "
                           f"({u.get('saving_pct_cf') or 0:.1f}% economizados nesta requisição) · {line(_client)}")
        except Exception:  # noqa: BLE001
            pass
        return r
    raise KeyError(f"ferramenta desconhecida: {name}")


def handle(msg: dict) -> dict | None:
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:   # notificação
        return None
    try:
        if method == "initialize":
            global _client
            from .live import client_name
            _client = client_name((params.get("clientInfo") or {}).get("name"))
            res = {"protocolVersion": params.get("protocolVersion", PROTOCOL), "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "aetheria", "version": __version__},
                   "instructions": "AETHERIA: redução de tokens de contexto com a política P11 congelada (MORSM-AI). Use aetheria_optimize para contextos longos "
                                   "e envie ao LLM as messages devolvidas sem editar. Depois de cada uso, mostre ao usuário o campo `report` (economia ao vivo); "
                                   "use aetheria_report para o placar do dia por agente. Economia reportada é contrafactual. "
                                   "Contextos grandes: em sessões longas do Claude Code, aetheria_context_status mostra a zona (FULL/PREPARE/SELECTIVE/PRESSURE); "
                                   "em SELECTIVE ou PRESSURE ofereça aetheria_handoff ao usuário (sessão nova com contexto pequeno; evidência exploratória: "
                                   "menos tokens, custo não demonstrado). Para LLM local com sessões longas, use aetheria_session (merlyn-lh-1)."}
        elif method == "ping":
            res = {}
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            try:
                out = call_tool(params["name"], params.get("arguments") or {})
                res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, default=str)}], "isError": False}
            except Exception as e:  # noqa: BLE001  erro da ferramenta vira resultado com isError (o cliente decide)
                res = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"método não suportado: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    except Exception as e:  # noqa: BLE001
        print(traceback.format_exc(), file=sys.stderr)
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}


def main() -> int:
    if os.environ.get("AETHERIA_ALLOW_LLM") == "1":
        os.environ["MORSM_NO_REAL_LLM"] = "0"
    stdin = open(sys.stdin.fileno(), encoding="utf-8", errors="replace", closefd=False)
    out = open(sys.stdout.fileno(), "w", encoding="utf-8", closefd=False, newline="\n")
    real_stdout = sys.stdout
    sys.stdout = sys.stderr   # qualquer print acidental do motor vai para stderr
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            out.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            out.flush()
            continue
        for m in (msg if isinstance(msg, list) else [msg]):
            r = handle(m)
            if r is not None:
                out.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
                out.flush()
    sys.stdout = real_stdout
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
