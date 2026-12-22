"""Servidor MCP (stdio, JSON-RPC 2.0, sem dependências) do AETHERIA para Claude Code, Codex e Antigravity.

Ferramentas: aetheria_optimize, aetheria_chat (só se AETHERIA_ALLOW_LLM=1; Ollama local), aetheria_models, aetheria_usage, aetheria_feedback.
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

TOOLS = [
    {"name": "aetheria_optimize", "description": "Reduz os tokens de um contexto longo antes de perguntar a um LLM (política P11 congelada do MORSM-AI). "
     "Devolve as messages (system+user) validadas para enviar ao LLM e o uso de tokens (economia contrafactual vs contexto completo). "
     "Use para perguntas objetivas sobre logs, código, JSON, diffs ou documentos longos.",
     "inputSchema": {"type": "object", "required": ["context", "question"], "properties": {
         "context": {"type": "string", "description": "contexto bruto"}, "question": {"type": "string", "description": "pergunta objetiva sobre o contexto"},
         "model": {"type": "string", "description": "auto | aetheria-trim-1 | aetheria-guard-1 | aetheria-lossless-0 | aetheria-passthrough", "default": "auto"},
         "include_prompt": {"type": "boolean", "default": True}, "project": {"type": "string"}}}},
    {"name": "aetheria_chat", "description": "Otimiza o contexto com o AETHERIA e responde com o LLM LOCAL (Ollama 127.0.0.1). Formato de resposta: 'ANSWER: <valor>'.",
     "inputSchema": {"type": "object", "required": ["context", "question"], "properties": {
         "context": {"type": "string"}, "question": {"type": "string"}, "model": {"type": "string", "default": "auto"},
         "llm_model": {"type": "string", "description": "modelo Ollama local (padrão qwen2.5-coder:7b)"}, "project": {"type": "string"}}}},
    {"name": "aetheria_models", "description": "Catálogo de modelos do AETHERIA com a evidência confirmatória (qualidade, não inferioridade, economia).",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}},
    {"name": "aetheria_usage", "description": "Uso acumulado na telemetria local (por origem): tokens, economia contrafactual, qualidade observada.",
     "inputSchema": {"type": "object", "properties": {}}},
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
        return {"models": [{k: c[k] for k in ("id", "policy", "status", "summary")} | {"confirmatory": [e for e in c["evidence"] if e["type"] == "confirmatory"]}
                           for c in MD.list_models()]}
    if name == "aetheria_usage":
        return engine().usage()
    if name == "aetheria_feedback":
        engine().feedback(a["request_id"], float(a["value"]), a.get("source", "user_feedback"))
        return {"ok": True}
    if name in ("aetheria_optimize", "aetheria_chat"):
        chat = name == "aetheria_chat"
        if chat and os.environ.get("AETHERIA_ALLOW_LLM") != "1":
            raise PermissionError("aetheria_chat desabilitado: defina AETHERIA_ALLOW_LLM=1 na configuração do servidor MCP")
        r = engine().optimize(a["context"], a["question"], model=a.get("model"), origin="real_world", project=a.get("project"), run_llm=chat, llm_model=a.get("llm_model"))
        if not chat and not a.get("include_prompt", True):
            r.pop("messages", None)
        r.pop("context_view", None)
        return r
    raise KeyError(f"ferramenta desconhecida: {name}")


def handle(msg: dict) -> dict | None:
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:   # notificação
        return None
    try:
        if method == "initialize":
            res = {"protocolVersion": params.get("protocolVersion", PROTOCOL), "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "aetheria", "version": __version__},
                   "instructions": "AETHERIA: redução de tokens de contexto com a política P11 congelada (MORSM-AI). Use aetheria_optimize para contextos longos "
                                   "e envie ao LLM as messages devolvidas sem editar. Economia reportada é contrafactual."}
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
