"""Consumo de tokens dos AGENTES e dos MODELOS (Claude Code, Codex, Ollama local e cloud, Antigravity) — contagem do provedor, nunca estimada.

Fontes (todas locais, só metadados):
- Claude Code: transcript da sessão (campo `usage` de cada resposta), lido pelo hook Stop/SessionEnd;
- Codex: eventos `token_count` dos arquivos ~/.codex/sessions/**/rollout-*.jsonl (por chamada; conferidos contra o total acumulado da sessão);
- Ollama (modelos locais e `:cloud`): `prompt_eval_count`/`eval_count` das respostas, medidos pelo proxy local `ollama_meter` (nada de conteúdo);
- Antigravity: o formato é protobuf sem esquema publicado e os campos de tokens não puderam ser verificados → só atividade, tokens = null (nunca zero falso).
Nenhum texto de prompt, resposta ou ferramenta é gravado. Identificadores são HMAC com o sal local. Somente biblioteca padrão (os hooks precisam ser rápidos e não podem falhar).

Campos padronizados por chamada (provider_*): input = tokens NOVOS de entrada; cache_read = relidos de cache; cache_creation = gravados em cache; output = saída;
thinking = raciocínio (já incluído na saída quando o provedor o informa). Onde o provedor não informa um campo, ele fica null.
Trilhas append-only: telemetry/raw/claude_usage_AAAAMMDD.jsonl (Claude) e telemetry/raw/usage_<agente>_AAAAMMDD.jsonl (demais).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from pathlib import Path

ROOT = Path(os.environ.get("AETHERIA_ENGINE_ROOT") or Path(__file__).resolve().parents[2])
TEL = ROOT / "telemetry"
RAW = TEL / "raw"
STATE = TEL / "registry" / "claude_hook_state.json"
CODEX_STATE = TEL / "registry" / "codex_collect_state.json"
SALT = TEL / "registry" / "local_salt.key"
BIG_CONTEXT = 8000   # chamadas com contexto acima disso são as candidatas naturais ao AETHERIA (descritivo)
CLAUDE_DIR = Path.home() / ".claude" / "projects"
CODEX_DIR = Path.home() / ".codex" / "sessions"
AG_DIR = Path.home() / ".gemini" / "antigravity" / "conversations"
AG_BRAINS = [Path.home() / ".gemini" / d / "brain" for d in ("antigravity", "antigravity-cli", "antigravity-ide")]
AG_STATE = TEL / "registry" / "antigravity_tokens_state.json"
AGENT_LABEL = {"claude-code": "Claude Code", "codex": "Codex", "ollama": "Ollama", "antigravity": "Antigravity"}


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _salt() -> bytes:
    try:
        return bytes.fromhex(SALT.read_text(encoding="utf-8").strip())
    except Exception:  # noqa: BLE001
        return b"aetheria-no-salt"


def pseudo(v) -> str | None:
    return None if v is None else hmac.new(_salt(), str(v).encode(), hashlib.sha256).hexdigest()[:20]


def is_cloud(model: str | None) -> bool:
    m = (model or "").lower()
    return m.endswith(":cloud") or m.endswith("-cloud") or ":cloud" in m


def _jload(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _jsave(p: Path, s: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1), encoding="utf-8")
    for i in range(20):   # no Windows o replace falha enquanto outro processo (painel, linha de status, OneDrive) lê o destino
        try:
            tmp.replace(p)
            return
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.1)


def _state() -> dict:
    return _jload(STATE)


def _save_state(s: dict) -> None:
    _jsave(STATE, s)


# ============================================================ Claude Code
def _is_human_prompt(o: dict) -> bool:
    if o.get("type") != "user" or o.get("isSidechain"):
        return False
    c = (o.get("message") or {}).get("content")
    if isinstance(c, str):
        return bool(c.strip())
    return isinstance(c, list) and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c) and any(isinstance(b, dict) and b.get("type") == "text" for b in c)


def parse(path: Path, start: int = 0, prompt_id: str | None = None, source: str = "hook") -> tuple[list[dict], int, str | None]:
    """Lê o transcript do Claude Code a partir de `start` (bytes), só linhas completas. Devolve (registros, novo offset, prompt_id corrente)."""
    recs: dict[tuple, dict] = {}
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read()
    end = start + (data.rfind(b"\n") + 1 if b"\n" in data else 0)
    for raw in data[: end - start].splitlines():
        try:
            o = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        if _is_human_prompt(o):
            prompt_id = o.get("uuid")
            continue
        if o.get("type") != "assistant":
            continue
        m = o.get("message") or {}
        u = m.get("usage")
        if not isinstance(u, dict) or not m.get("id"):
            continue
        tools = sum(1 for b in (m.get("content") or []) if isinstance(b, dict) and b.get("type") == "tool_use") if isinstance(m.get("content"), list) else 0
        det = u.get("output_tokens_details") or {}
        k = (o.get("sessionId"), m["id"])
        r = {"ts_utc": o.get("timestamp"), "agent": "claude-code", "session": pseudo(o.get("sessionId")), "project": pseudo(o.get("cwd")), "model": m.get("model"),
             "is_cloud": False, "prompt": pseudo(prompt_id), "msg": pseudo(m["id"]), "sidechain": bool(o.get("isSidechain")), "provider_input_tokens": int(u.get("input_tokens") or 0),
             "provider_cache_creation_tokens": int(u.get("cache_creation_input_tokens") or 0), "provider_cache_read_tokens": int(u.get("cache_read_input_tokens") or 0),
             "provider_output_tokens": int(u.get("output_tokens") or 0), "thinking_tokens": int(det.get("thinking_tokens") or 0), "tool_calls": tools,
             "stop_reason": m.get("stop_reason"), "source": source}
        old = recs.get(k)
        if old:   # o mesmo id aparece em vários blocos: vale o maior output e a soma de ferramentas
            r["provider_output_tokens"] = max(r["provider_output_tokens"], old["provider_output_tokens"])
            r["thinking_tokens"] = max(r["thinking_tokens"], old["thinking_tokens"])
            r["tool_calls"] += old["tool_calls"]
        recs[k] = r
    return list(recs.values()), end, prompt_id


def append(records: list[dict]) -> int:
    if not records:
        return 0
    RAW.mkdir(parents=True, exist_ok=True)
    by_file: dict[str, list[str]] = {}
    for r in records:
        day = (r.get("ts_utc") or now())[:10].replace("-", "")
        ag = r.get("agent") or "claude-code"
        name = f"claude_usage_{day}.jsonl" if ag == "claude-code" else f"usage_{ag}_{day}.jsonl"
        by_file.setdefault(name, []).append(json.dumps(r, ensure_ascii=False))
    for name, lines in by_file.items():
        with open(RAW / name, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    return len(records)


def ingest(path: str | Path, backfill: bool = False) -> dict:
    """Ingestão incremental de um transcript do Claude Code. Na primeira vez, o hook começa 'de agora'; `backfill=True` lê o histórico."""
    p = Path(path)
    st = _state()
    key = os.path.normcase(str(p))   # o Claude Code grava o mesmo projeto como "C--" e "c--": uma chave só por arquivo
    cur = st.get(key)
    olds = [k for k in st if k != key and os.path.normcase(k) == key]
    if olds:   # migra chaves antigas com outra grafia, mantendo o maior offset
        cur = max([st.pop(k) for k in olds] + ([cur] if cur else []), key=lambda c: c.get("offset", 0))
    size = p.stat().st_size
    if cur is None and not backfill:
        st[key] = {"offset": size, "prompt_id": None, "started_utc": now()}
        _save_state(st)
        return {"novo": 0, "offset": size, "nota": "monitoramento iniciado (histórico não lido; use backfill)"}
    cur = cur or {"offset": 0, "prompt_id": None}
    if cur["offset"] > size:   # transcript recriado/compactado
        cur = {"offset": 0, "prompt_id": None}
    recs, end, pid = parse(p, cur["offset"], cur.get("prompt_id"), "backfill" if backfill else "hook")
    n = append(recs)
    st[key] = {**cur, "offset": end, "prompt_id": pid, "updated_utc": now()}
    _save_state(st)
    return {"novo": n, "offset": end}


# ============================================================ Codex
def _codex_norm(last: dict) -> dict:
    """Semântica OpenAI: input_tokens inclui os do cache. Padroniza: novos = input − cached; cache_read = cached; cache_creation = cache_write."""
    inp, cached = int(last.get("input_tokens") or 0), int(last.get("cached_input_tokens") or 0)
    return {"provider_input_tokens": max(0, inp - cached), "provider_cache_read_tokens": cached, "provider_cache_creation_tokens": int(last.get("cache_write_input_tokens") or 0),
            "provider_output_tokens": int(last.get("output_tokens") or 0), "thinking_tokens": int(last.get("reasoning_output_tokens") or 0)}


def parse_codex(path: Path, st: dict) -> tuple[list[dict], dict]:
    """Lê eventos novos de um rollout do Codex. `st` = {offset, total, session, model, cwd, n}. Conta a chamada quando o total acumulado da sessão muda."""
    recs = []
    with open(path, "rb") as f:
        f.seek(st.get("offset", 0))
        data = f.read()
    end = st.get("offset", 0) + (data.rfind(b"\n") + 1 if b"\n" in data else 0)
    total = st.get("total", 0)
    for raw in data[: end - st.get("offset", 0)].splitlines():
        try:
            o = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        t, p = o.get("type"), o.get("payload") or {}
        if t == "session_meta" and isinstance(p, dict):
            st["session"] = p.get("id") or st.get("session")
            st["cwd"] = p.get("cwd") or st.get("cwd")
        elif t == "turn_context" and isinstance(p, dict):
            st["model"] = p.get("model") or st.get("model")
        elif t == "event_msg" and isinstance(p, dict) and p.get("type") == "token_count":
            info = p.get("info")
            if not isinstance(info, dict):
                continue
            tot = (info.get("total_token_usage") or {}).get("total_tokens")
            last = info.get("last_token_usage")
            if tot is None or not isinstance(last, dict) or tot == total:
                continue   # evento repetido: o total acumulado não mudou
            total = tot
            st["n"] = st.get("n", 0) + 1
            recs.append({"ts_utc": o.get("timestamp"), "agent": "codex", "session": pseudo(st.get("session") or path.stem), "project": pseudo(st.get("cwd")), "model": st.get("model"),
                         "is_cloud": False, "prompt": None, "msg": pseudo(f"{st.get('session') or path.stem}:{o.get('ordinal', st['n'])}:{tot}"), "sidechain": False,
                         **_codex_norm(last), "tool_calls": 0, "stop_reason": None, "source": "collect", "context_window": info.get("model_context_window")})
    st.update({"offset": end, "total": total})
    return recs, st


def collect_codex(root: Path | None = None, backfill: bool = True) -> dict:
    """Coleta incremental de todos os rollouts do Codex. Seguro de rodar a qualquer momento (idempotente; estado por arquivo)."""
    base = Path(root or CODEX_DIR)
    if not base.exists():
        return {"arquivos": 0, "novos": 0}
    state = _jload(CODEX_STATE)
    new = files = 0
    for f in sorted(base.rglob("rollout-*.jsonl")):
        key = str(f)
        try:
            size = f.stat().st_size
        except OSError:
            continue
        st = state.get(key)
        if st is None and not backfill:   # primeira vez sem backfill: começa de agora
            state[key] = {"offset": size, "total": 0}
            continue
        st = st or {"offset": 0, "total": 0}
        if st.get("offset", 0) > size:
            st = {"offset": 0, "total": 0}
        if st.get("offset", 0) == size:
            continue
        recs, st = parse_codex(f, st)
        new += append(recs)
        state[key] = st
        files += 1
    _jsave(CODEX_STATE, state)
    return {"arquivos": files, "novos": new}


def verify_codex(root: Path | None = None) -> dict:
    """Conferência independente: soma das chamadas contadas = total acumulado final de cada sessão (onde o total só cresce)."""
    base = Path(root or CODEX_DIR)
    ok = bad = 0
    detail = []
    for f in sorted(base.rglob("rollout-*.jsonl")):
        last_total, s_in, s_out, mono = 0, 0, 0, True
        seen = None
        for raw in open(f, "rb"):
            try:
                o = json.loads(raw)
            except Exception:  # noqa: BLE001
                continue
            p = o.get("payload") or {}
            if o.get("type") == "event_msg" and isinstance(p, dict) and p.get("type") == "token_count" and isinstance(p.get("info"), dict):
                tot = (p["info"].get("total_token_usage") or {}).get("total_tokens")
                lt = p["info"].get("last_token_usage") or {}
                if tot is None or tot == seen:
                    continue
                if seen is not None and tot < seen:
                    mono = False
                seen = tot
                s_in += int(lt.get("total_tokens") or 0)
        if seen is None or not mono:
            continue
        if s_in == seen:
            ok += 1
        else:
            bad += 1
            detail.append({"arquivo": f.name, "soma_chamadas": s_in, "total_final": seen})
    return {"sessoes_conferidas": ok + bad, "iguais": ok, "divergentes": bad, "detalhe": detail[:5]}


# ============================================================ Antigravity (só atividade)
def collect_antigravity(root: Path | None = None) -> dict:
    """Formato protobuf sem esquema publicado: tokens NÃO verificáveis → registra só atividade (uma linha por conversa e dia), com tokens = null."""
    base = Path(root or AG_DIR)
    if not base.exists():
        return {"conversas": 0, "novos": 0}
    import sqlite3
    state = _jload(TEL / "registry" / "antigravity_collect_state.json")
    new = []
    for f in sorted(base.glob("*.db")):
        key = f"{f.name}:{time.strftime('%Y-%m-%d', time.gmtime(f.stat().st_mtime))}:{f.stat().st_size}"
        if key in state:
            continue
        try:
            c = sqlite3.connect(f"file:{f.as_posix()}?mode=ro", uri=True, timeout=1)
            n = c.execute("select count(*) from gen_metadata").fetchone()[0]
            c.close()
        except Exception:  # noqa: BLE001
            continue
        state[key] = n
        new.append({"ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(f.stat().st_mtime)), "agent": "antigravity", "session": pseudo(f.stem), "project": None, "model": None,
                    "is_cloud": None, "prompt": None, "msg": pseudo(key), "sidechain": False, "provider_input_tokens": None, "provider_cache_creation_tokens": None,
                    "provider_cache_read_tokens": None, "provider_output_tokens": None, "thinking_tokens": None, "tool_calls": 0, "stop_reason": None, "source": "activity",
                    "generation_records": int(n), "nota": "tokens não disponíveis: protobuf sem esquema publicado (NÃO SUPORTADO PELAS FONTES DISPONÍVEIS)"})
    _jsave(TEL / "registry" / "antigravity_collect_state.json", state)
    return {"conversas": len(list(base.glob("*.db"))), "novos": append(new)}


def collect_antigravity_tokens(roots: list[Path] | None = None) -> dict:
    """Tokens reais do Antigravity (IDE e CLI): brain/<conversa>/.system_generated/logs/transcript.jsonl, um registro por passo do
    modelo com `input_tokens`, `cache_read_tokens` e `output_tokens`. Verificado nos dados locais: em 913 de 921 passos com cache a
    entrada é menor que o cache lido, logo `input_tokens` já exclui o cache (mesma semântica do Claude). Raciocínio e criação de
    cache não são informados: ficam null. Incremental por arquivo (offset)."""
    state = _jload(AG_STATE)
    new = files = 0
    for base in (roots or AG_BRAINS):
        if not base.exists():
            continue
        client = "cli" if base.parent.name == "antigravity-cli" else "ide"
        for f in base.glob("*/.system_generated/logs/transcript.jsonl"):
            conv, key = f.parents[2].name, os.path.normcase(str(f))
            try:
                size = f.stat().st_size
            except OSError:
                continue
            off = state.get(key, 0)
            if off > size:   # transcript recriado
                off = 0
            if off == size:
                continue
            with open(f, "rb") as fh:
                fh.seek(off)
                data = fh.read()
            end = off + (data.rfind(b"\n") + 1 if b"\n" in data else 0)
            recs = []
            for raw in data[: end - off].splitlines():
                try:
                    o = json.loads(raw)
                except Exception:  # noqa: BLE001
                    continue
                if not isinstance(o, dict) or ("input_tokens" not in o and "output_tokens" not in o):
                    continue
                recs.append({"ts_utc": o.get("created_at"), "agent": "antigravity", "client": client, "session": pseudo(conv), "project": None, "model": o.get("model"),
                             "is_cloud": False, "prompt": None, "msg": pseudo(f"{conv}:{o.get('step_index')}"), "sidechain": False,
                             "provider_input_tokens": int(o.get("input_tokens") or 0), "provider_cache_creation_tokens": None,
                             "provider_cache_read_tokens": int(o.get("cache_read_tokens") or 0), "provider_output_tokens": int(o.get("output_tokens") or 0),
                             "thinking_tokens": None, "tool_calls": len(o.get("tool_calls") or []), "stop_reason": None, "source": "transcript"})
            new += append(recs)
            state[key] = end
            files += 1
    _jsave(AG_STATE, state)
    return {"arquivos": files, "novos": new}


def collect_claude(root: Path | None = None, max_age_h: float = 24) -> dict:
    """Coleta incremental dos transcripts do Claude Code alterados nas últimas `max_age_h` horas, sem depender do hook
    (que só dispara no fim da resposta e não dispara em sessões abertas antes da instalação). Sobreposição com o hook é
    eliminada na leitura (deduplicação por sessão e mensagem)."""
    base = Path(root or CLAUDE_DIR)
    if not base.exists():
        return {"arquivos": 0, "novos": 0}
    cut = time.time() - max_age_h * 3600
    new = files = 0
    for f in base.glob("*/*.jsonl"):
        try:
            if f.stat().st_mtime < cut:
                continue
        except OSError:
            continue
        new += ingest(f, backfill=True)["novo"]
        files += 1
    return {"arquivos": files, "novos": new}


def collect_all(min_interval: float = 0) -> dict:
    """Coleta Claude Code, Codex e Antigravity. `min_interval` (s) evita varrer de novo em chamadas muito próximas (status line)."""
    stamp = TEL / "registry" / "collect_stamp"
    try:
        if min_interval and time.time() - stamp.stat().st_mtime < min_interval:
            return {"pulado": "coleta recente"}
    except OSError:
        pass
    try:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(now(), encoding="utf-8")
    except OSError:
        pass
    out = {}
    for name, fn in (("claude-code", collect_claude), ("codex", collect_codex), ("antigravity", collect_antigravity), ("antigravity-tokens", collect_antigravity_tokens)):
        try:
            out[name] = fn()
        except Exception as e:  # noqa: BLE001
            out[name] = {"erro": f"{type(e).__name__}: {e}"[:200]}
    return out


# ============================================================ leitura e relatórios
def load(days: int | None = None) -> list[dict]:
    """Todos os registros (todos os agentes), deduplicados por (agente, sessão, mensagem) com o maior output."""
    out: dict[tuple, dict] = {}
    files = sorted(list(RAW.glob("claude_usage_*.jsonl")) + list(RAW.glob("usage_*.jsonl"))) if RAW.exists() else []
    if days:
        files = files[-days:]
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            k = (r.get("agent", "claude-code"), r.get("session"), r.get("msg"))
            if k in out and (out[k].get("provider_output_tokens") or 0) >= (r.get("provider_output_tokens") or 0):
                continue
            out[k] = r
    with_tokens = {r.get("session") for r in out.values() if r.get("agent") == "antigravity" and r.get("source") == "transcript"}
    return [r for r in out.values() if not (r.get("source") == "activity" and r.get("session") in with_tokens)]   # atividade só onde não há tokens


def _v(r: dict, k: str) -> int:
    return int(r.get(k) or 0)


def _ctx(r: dict) -> int:
    return _v(r, "provider_input_tokens") + _v(r, "provider_cache_creation_tokens") + _v(r, "provider_cache_read_tokens")


def _sum(rs: list[dict]) -> dict:
    n = len(rs)
    inp, cc, cr, out = (sum(_v(r, k) for r in rs) for k in ("provider_input_tokens", "provider_cache_creation_tokens", "provider_cache_read_tokens", "provider_output_tokens"))
    ctx = inp + cc + cr
    with_tokens = [r for r in rs if r.get("provider_input_tokens") is not None or r.get("provider_output_tokens") is not None]
    return {"calls": n, "calls_with_tokens": len(with_tokens), "prompts": len({r["prompt"] for r in rs if r.get("prompt")}), "input_tokens": inp, "cache_creation_tokens": cc,
            "cache_read_tokens": cr, "output_tokens": out, "context_tokens_total": ctx, "fresh_input_tokens": inp + cc,
            "cache_hit_pct": round(100 * cr / ctx, 1) if ctx and any(r.get("provider_cache_read_tokens") is not None for r in rs) else None,
            "tool_calls": sum(_v(r, "tool_calls") for r in rs), "mean_context_per_call": round(ctx / len(with_tokens)) if with_tokens else None,
            "calls_over_8k": sum(1 for r in rs if _ctx(r) > BIG_CONTEXT), "tokens_in_calls_over_8k": sum(_ctx(r) for r in rs if _ctx(r) > BIG_CONTEXT),
            "thinking_tokens": sum(_v(r, "thinking_tokens") for r in rs), "subagent_calls": sum(1 for r in rs if r.get("sidechain")),
            "cloud_calls": sum(1 for r in rs if r.get("is_cloud")), "first_utc": min((r["ts_utc"] for r in rs if r.get("ts_utc")), default=None),
            "last_utc": max((r["ts_utc"] for r in rs if r.get("ts_utc")), default=None)}


def report(agent: str | None = None) -> dict:
    """agent=None: todos; ou 'claude-code' | 'codex' | 'ollama' | 'antigravity'."""
    allr = load()
    rs = [r for r in allr if agent is None or r.get("agent", "claude-code") == agent]
    from .live import local_day
    day_of = lambda r: local_day(r["ts_utc"]) if r.get("ts_utc") else ""  # noqa: E731
    today = local_day()
    days: dict[str, list] = {}
    models: dict[tuple, list] = {}
    prompts: dict[str, list] = {}
    agents: dict[str, list] = {}
    for r in rs:
        days.setdefault(day_of(r), []).append(r)
        models.setdefault((r.get("agent", "claude-code"), r.get("model") or "?", bool(r.get("is_cloud"))), []).append(r)
        if r.get("prompt"):
            prompts.setdefault(r["prompt"], []).append(r)
    for r in allr:
        agents.setdefault(r.get("agent", "claude-code"), []).append(r)
    top = sorted(({"prompt": k, **_sum(v)} for k, v in prompts.items()), key=lambda x: -x["context_tokens_total"])[:10]
    return {"agent": agent, "today_local": today, "today": _sum(days.get(today, [])), "all_time": _sum(rs),
            "by_day": [{"day": d, **_sum(v)} for d, v in sorted(days.items()) if d],
            "by_model": sorted(({"agent": a, "model": m, "cloud": c, **_sum(v)} for (a, m, c), v in models.items()), key=lambda x: -x["context_tokens_total"]),
            "by_agent": [{"agent": a, "label": AGENT_LABEL.get(a, a), "today": _sum([x for x in v if day_of(x) == today]), "all_time": _sum(v)} for a, v in sorted(agents.items())],
            "top_prompts": top,
            "note": "tokens contados pelo provedor; sem texto; null = indisponível (nunca zero falso); a economia do AETHERIA é medida à parte; cloud = modelo :cloud do Ollama (custo não informado)"}


def fmt_k(n) -> str:
    return "—" if n is None else (f"{n / 1e6:.1f}M" if abs(n) >= 1e6 else f"{n / 1e3:.1f}k" if abs(n) >= 1e3 else str(n))


def line() -> str:
    r = report()
    parts = []
    for a in r["by_agent"]:
        t = a["today"]
        if not t["calls"]:
            continue
        if a["agent"] == "claude-code":
            parts.append(f"Claude hoje {t['calls']} chamadas · novos {fmt_k(t['fresh_input_tokens'])} · cache {t['cache_hit_pct']:.0f}% · saída {fmt_k(t['output_tokens'])}" if t["cache_hit_pct"] is not None
                         else f"Claude hoje {t['calls']} chamadas")
        elif a["agent"] == "antigravity" and not t["calls_with_tokens"]:
            parts.append(f"{a['label']} {t['calls']} conversas ativas")
        else:
            cl = f" ({t['cloud_calls']} cloud)" if t["cloud_calls"] else ""
            parts.append(f"{a['label']} {t['calls']} chamadas · {fmt_k(t['context_tokens_total'] + t['output_tokens'])} tok{cl}")
    return " │ ".join(parts)


def backfill(projects_dir: str | Path | None = None, all_projects: bool = False, cwd_hint: str | None = None) -> dict:
    base = Path(projects_dir or Path.home() / ".claude" / "projects")
    dirs = [d for d in base.iterdir() if d.is_dir()] if all_projects else [d for d in base.iterdir() if d.is_dir() and (cwd_hint or "MORSM-AI").lower() in d.name.lower()]
    tot = files = 0
    for d in dirs:
        for f in d.glob("*.jsonl"):
            tot += ingest(f, backfill=True)["novo"]
            files += 1
    return {"arquivos": files, "registros_novos": tot}
