"""Redação de segredos antes de qualquer gravação (chaves de API, tokens, senhas, chaves privadas, bearer, cookies, connection strings)."""
from __future__ import annotations

import re

PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-._~+/]{12,}=*")),
    ("auth_header", re.compile(r"(?i)\b(authorization|x-api-key|api-key)\s*[:=]\s*\S{8,}")),
    ("cookie", re.compile(r"(?i)\b(set-)?cookie\s*:\s*[^\n]+")),
    ("conn_string", re.compile(r"(?i)\b[a-z][a-z0-9+.\-]*://[^\s:/@]+:[^\s@/]+@[^\s]+")),
    ("password_kv", re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api_key|apikey|access_key|client_secret)\s*[:=]\s*['\"]?[^\s'\",;]{4,}")),
    ("openai_like", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b")),
    ("hf_token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
]


def redact(text: str | None) -> tuple[str | None, int]:
    """Devolve (texto redigido, número de ocorrências). Nunca devolve o segredo."""
    if text is None:
        return None, 0
    n = 0
    out = text
    for name, rx in PATTERNS:
        out, k = rx.subn(f"[REDACTED:{name}]", out)
        n += k
    return out, n


def count(text: str | None) -> int:
    return redact(text)[1]


def scrub(obj):
    """Redige recursivamente todas as strings de um objeto (payloads de telemetria)."""
    if isinstance(obj, str):
        return redact(obj)[0]
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [scrub(v) for v in obj]
    return obj
