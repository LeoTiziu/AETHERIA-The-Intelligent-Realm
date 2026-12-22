"""Especificação OpenAPI 3.1 da API local do AETHERIA."""
from __future__ import annotations

from . import __version__


def spec() -> dict:
    err = {"$ref": "#/components/schemas/Error"}
    req = {"type": "object", "required": ["context", "question"], "properties": {
        "context": {"type": "string", "description": "contexto bruto (código, logs, JSON, diff, documento…)"},
        "question": {"type": "string", "description": "pergunta/tarefa sobre o contexto"},
        "model": {"type": "string", "description": "aetheria-trim-1 | aetheria-guard-1 | aetheria-lossless-0 | aetheria-passthrough | auto", "default": "auto"},
        "origin": {"type": "string", "enum": ["synthetic", "benchmark", "replay", "real_world"], "default": "real_world"},
        "project": {"type": "string", "description": "id do projeto (gravado só como HMAC)"}, "session": {"type": "string", "description": "id da sessão (HMAC)"},
        "llm_model": {"type": "string", "description": "/v1/chat: modelo Ollama local (padrão qwen2.5-coder:7b)"},
        "include_prompt": {"type": "boolean", "default": True}}}
    usage = {"type": "object", "properties": {k: {"type": ["integer", "number", "null"]} for k in ("input_tokens_logical", "baseline_input_tokens_logical_cf", "tokens_saved_cf",
                                                                                                    "saving_pct_cf", "provider_input_tokens", "provider_output_tokens", "logical_output_tokens")}}
    usage["properties"]["counterfactual"] = {"type": "boolean"}
    opt = {"type": "object", "properties": {"id": {"type": "string"}, "object": {"type": "string"}, "model": {"type": "string"}, "policy": {"type": "string"},
                                            "action": {"type": "string"}, "kind": {"type": "string"}, "ood": {"type": "boolean"},
                                            "messages": {"type": "array", "items": {"type": "object", "properties": {"role": {"type": "string"}, "content": {"type": "string"}}}},
                                            "prompt_sha256": {"type": "string"}, "usage": usage, "answer": {"type": "string"}, "timing_ms": {"type": "object"}}}
    r = lambda s, d: {"description": d, "content": {"application/json": {"schema": s}}}  # noqa: E731
    e4 = {"4XX": r(err, "erro"), "5XX": r(err, "erro interno")}
    return {"openapi": "3.1.0", "info": {"title": "AETHERIA local API", "version": __version__,
                                         "description": "Redução de tokens de contexto (motor MORSM-AI). Somente 127.0.0.1. Economia reportada é contrafactual."},
            "servers": [{"url": "http://127.0.0.1:8799"}],
            "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "description": "opcional: ativo se AETHERIA_API_TOKEN estiver definido"}},
                           "schemas": {"OptimizeRequest": req, "Optimization": opt,
                                       "Error": {"type": "object", "properties": {"error": {"type": "object", "properties": {"type": {"type": "string"}, "code": {"type": "string"},
                                                                                                                         "message": {"type": "string"}, "request_id": {"type": "string"}}}}}}},
            "paths": {
                "/health/live": {"get": {"summary": "liveness", "security": [], "responses": {"200": r({"type": "object"}, "ok")}}},
                "/health/ready": {"get": {"summary": "motor carregado", "security": [], "responses": {"200": r({"type": "object"}, "pronto"), "503": r({"type": "object"}, "degradado")}}},
                "/v1/system/version": {"get": {"summary": "versão", "security": [], "responses": {"200": r({"type": "object"}, "versão")}}},
                "/v1/models": {"get": {"summary": "catálogo com evidência", "responses": {"200": r({"type": "object"}, "lista"), **e4}}},
                "/v1/models/{id}": {"get": {"summary": "model card", "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
                                            "responses": {"200": r({"type": "object"}, "card"), **e4}}},
                "/v1/optimize": {"post": {"summary": "otimiza o prompt (sem chamar LLM)", "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/OptimizeRequest"}}}},
                                          "responses": {"200": r({"$ref": "#/components/schemas/Optimization"}, "prompt otimizado e contabilidade"), **e4}}},
                "/v1/chat": {"post": {"summary": "otimiza e chama o LLM local (Ollama 127.0.0.1)", "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/OptimizeRequest"}}}},
                                      "responses": {"200": r({"$ref": "#/components/schemas/Optimization"}, "resposta + uso"), **e4}}},
                "/v1/feedback": {"post": {"summary": "rótulo de qualidade observado", "requestBody": {"required": True, "content": {"application/json": {"schema": {
                    "type": "object", "required": ["request_id", "value"], "properties": {"request_id": {"type": "string"}, "value": {"type": "number"}, "source": {"type": "string"}}}}}},
                    "responses": {"200": r({"type": "object"}, "ok"), **e4}}},
                "/v1/usage": {"get": {"summary": "uso agregado por origem", "responses": {"200": r({"type": "object"}, "uso"), **e4}}},
                "/v1/adaptive": {"get": {"summary": "estado do Adaptive (SHADOW)", "responses": {"200": r({"type": "object"}, "estado"), **e4}}},
                "/openapi.json": {"get": {"summary": "esta especificação", "security": [], "responses": {"200": r({"type": "object"}, "OpenAPI")}}}},
            "security": [{"bearer": []}]}
