"""HORIZON — contextos grandes no AETHERIA (camada sobre os estudos 15-LONG-HORIZON e 16-CLAUDE-REAL-HORIZON).

Três capacidades, todas determinísticas (nenhum LLM extra) e com o código congelado dos estudos (hashes conferidos antes do uso):
1. `status`   (aelyn-hybrid-1): lê o transcript do Claude Code e devolve o contexto ativo da última chamada
                (F1 = input + cache_read + cache_creation), o piso da sessão, o contexto de conversa e a zona do B_HYBRID 1.0.0
                (FULL < 30k · PREPARE < 60k · SELECTIVE < 100k · PRESSURE ≥ 100k de conversa) com a recomendação.
2. `handoff`  (aelyn-hybrid-1): monta o texto para continuar numa sessão NOVA (pedidos do usuário verbatim + estado do git +
                testes opcionais + última resposta + arquivos lidos), o mesmo mecanismo testado no 16CRH.
3. `LHSessions` (merlyn-lh-1): memória HOT/WARM/COLD + ledger + BM25 do Static LH 1.0.1 para sessões longas com LLM local.

Evidência (lida dos relatórios em `models.evidence()`): exploratória. 16CRH: tokens do provedor −44 % nos 3 pares em que houve troca
de sessão; custo de tabela NÃO distinguível do ruído; qualidade sem diferença (saturada). 15LH (qwen local): ≈ 60–71 % menos tokens que
históricos integrais; qualidade −0,03 vs. o melhor baseline (não inferioridade não demonstrada). Nada disso é garantia de economia.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .paths import AETH, ENGINE_ROOT

CRH = ENGINE_ROOT / "16-CLAUDE-REAL-HORIZON"
LH = ENGINE_ROOT / "15-LONG-HORIZON"
FROZEN_HYBRID = CRH / "10_MODELS" / "HYBRID_FROZEN.json"
FROZEN_LH = LH / "05_MODELS" / "STATIC_LH_FROZEN.json"
PROJECTS = Path.home() / ".claude" / "projects"
HANDOFFS = AETH / "registry" / "handoffs"
LH_SESSIONS = AETH / "registry" / "lh_sessions"
EVENTS = ENGINE_ROOT / "telemetry" / "raw"      # horizon_AAAAMMDD.jsonl: só números (nunca texto), lido pelo painel
DEFAULT_TH = {"full_below": 30000, "prepare_until": 60000, "selective_until": 100000}
MAX_REQUEST_CHARS = 30000         # pedido muito longo (ex.: prompt anexado) é cortado no handoff, com aviso e ponteiro para o transcript
MAX_LEDGER_CHARS = 80000          # ≈ 20k tokens de pedidos; o resto fica no transcript
RECO = {"FULL": "Continue normalmente: o contexto ainda é pequeno.",
        "PREPARE": "Continue; se a próxima etapa for longa, considere preparar um handoff (aeth handoff).",
        "SELECTIVE": "Contexto grande: gere o handoff (aeth handoff / aetheria_handoff), abra uma sessão nova (/clear) e cole o texto.",
        "PRESSURE": "Contexto muito grande: troque de sessão com o handoff antes do próximo pedido (aeth handoff → /clear → colar)."}


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(event: dict) -> None:
    """Registra um uso do HORIZON para o painel. Falha de telemetria nunca derruba a função."""
    try:
        EVENTS.mkdir(parents=True, exist_ok=True)
        ts = utc()
        with open(EVENTS / f"horizon_{ts[:10].replace('-', '')}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts_utc": ts, **event}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def activity() -> dict:
    """Usos do HORIZON, hoje (dia local) e no total. A memória de sessão tem economia contrafactual por pergunta; o handoff mostra só o
    tamanho do contexto antes e do texto gerado: a economia dele depende de o usuário abrir a sessão nova, então não é somada."""
    from .live import local_day
    ev = []
    for p in sorted(EVENTS.glob("horizon_*.jsonl")):
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                ev.append(json.loads(ln))
            except ValueError:
                continue

    def agg(rows: list[dict]) -> dict:
        ask = [r for r in rows if r.get("event") == "session_ask"]
        full, sent = sum(r["full_tokens"] for r in ask), sum(r["sent_tokens"] for r in ask)
        return {"handoffs": sum(r.get("event") == "handoff" for r in rows), "session_asks": len(ask), "tokens_full_history_cf": full, "tokens_sent": sent,
                "tokens_saved_cf": full - sent, "saving_pct_cf": round(100 * (1 - sent / full), 1) if full else None}
    today = local_day()
    return {"today": agg([r for r in ev if local_day(r["ts_utc"]) == today]), "all_time": agg(ev),
            "last_handoffs": [r for r in reversed(ev) if r.get("event") == "handoff"][:5]}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(frozen: Path) -> dict:
    """Confere os SHA-256 do freeze de um estudo. Mudou um arquivo → não usar (como o Static)."""
    if not frozen.exists():
        return {"ok": False, "reason": f"freeze ausente: {frozen}"}
    fz = json.loads(frozen.read_text(encoding="utf-8"))
    files = dict(fz.get("hashes") or fz.get("code") or {})
    if fz.get("config_path"):
        files[fz["config_path"]] = fz["config_sha256"]
    bad = [p for p, h in files.items() if not (ENGINE_ROOT / p).exists() or _sha(ENGINE_ROOT / p) != h]
    return {"ok": not bad, "version": fz.get("version"), "mismatch": bad[:5], "n_files": len(files)}


def thresholds() -> dict:
    try:
        import yaml
        c = yaml.safe_load((CRH / "10_MODELS" / "HYBRID_CONFIG_FROZEN.yaml").read_text(encoding="utf-8"))
        return {k: int(c["hybrid"][k]) for k in DEFAULT_TH}
    except Exception:  # noqa: BLE001
        return dict(DEFAULT_TH)


def zone(conv: int | None, th: dict | None = None) -> str:
    th = th or thresholds()
    if conv is None or conv < th["full_below"]:
        return "FULL"
    if conv < th["prepare_until"]:
        return "PREPARE"
    return "SELECTIVE" if conv < th["selective_until"] else "PRESSURE"


# ------------------------------------------------------------------ transcript do Claude Code
def project_dir(cwd: str | Path) -> Path:
    return PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(Path(cwd).resolve()))


def find_transcript(session_id: str | None = None, cwd: str | Path | None = None, transcript_path: str | None = None) -> Path | None:
    if transcript_path and Path(transcript_path).exists():
        return Path(transcript_path)
    if session_id:
        hits = sorted(PROJECTS.glob(f"*/{session_id}.jsonl"))
        return hits[0] if hits else None
    if cwd:
        d = project_dir(cwd)
        files = sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime) if d.exists() else []
        return files[-1] if files else None
    return None


def _usage(o: dict) -> dict | None:
    if o.get("type") != "assistant" or o.get("isSidechain"):
        return None
    m = o.get("message") or {}
    u = m.get("usage")
    if not isinstance(u, dict):
        return None
    try:
        act = int(u.get("input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0)
    except (TypeError, ValueError):
        return None
    return {"active": act, "model": m.get("model"), "id": m.get("id")}


def _parse_usage(raw: bytes) -> dict | None:
    try:
        return _usage(json.loads(raw))
    except Exception:  # noqa: BLE001
        return None


def _scan(path: Path, from_end: bool, nbytes: int = 600_000) -> dict | None:
    """Primeira ou última chamada do assistente com usage. Lê só o necessário, mas nunca desiste antes de percorrer o arquivo: um anexo
    grande pode empurrar a 1.ª chamada para além de qualquer pedaço fixo (e sem o piso a zona sairia errada)."""
    with open(path, "rb") as f:
        if not from_end:
            return next((u for u in map(_parse_usage, f) if u), None)
        size = path.stat().st_size
        while True:
            start = max(0, size - nbytes)
            f.seek(start)
            lines = f.read(size - start).splitlines()
            if start:
                lines = lines[1:]          # a primeira linha pode estar cortada
            u = next((u for u in map(_parse_usage, reversed(lines)) if u), None)
            if u or not start:
                return u
            nbytes *= 4


def status(session_id: str | None = None, cwd: str | Path | None = None, transcript_path: str | None = None) -> dict:
    """Contexto ativo e zona do B_HYBRID para uma sessão do Claude Code. Não grava nada e não devolve conteúdo."""
    p = find_transcript(session_id, cwd, transcript_path)
    if p is None:
        return {"ok": False, "reason": "transcript do Claude Code não encontrado (passe session_id, transcript_path ou cwd)"}
    last, first = _scan(p, True), _scan(p, False)
    if not last:
        return {"ok": False, "reason": "transcript sem chamadas com usage ainda", "session_id": p.stem}
    th = thresholds()
    floor = first["active"] if first else None
    conv = (last["active"] - floor) if floor is not None else None
    z = zone(conv, th)
    return {"ok": True, "session_id": p.stem, "model": last["model"], "active_context_tokens": last["active"], "floor_tokens": floor,
            "conversation_tokens": conv, "zone": z, "recommendation": RECO[z], "thresholds_conversation": th, "policy": "aelyn-hybrid-1 (MORSM-AI-CLAUDE-HYBRID-1.0.0)",
            "formula": "ativo = input + cache_read + cache_creation da última chamada; conversa = ativo − ativo da 1.ª chamada",
            "evidence": "16CRH (piloto, 3 pares com troca): −44 % tokens do provedor; custo de tabela não distinguível do ruído; qualidade sem diferença observada"}


_NOISE = re.compile(r"<(system-reminder|ide_opened_file|ide_selection|local-command-caveat|command-name|command-message|command-args|local-command-stdout|task-notification)>.*?</\1>", re.S)


def request_text(o: dict) -> str | None:
    """Texto do pedido do usuário numa linha do transcript, sem avisos do IDE nem saída de comandos locais; None se não for um pedido."""
    if o.get("type") != "user" or o.get("isSidechain") or o.get("isMeta") or o.get("isCompactSummary"):
        return None
    c = (o.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        parts = []
        for b in c:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text":
                parts.append(b.get("text", ""))
            elif b.get("type") == "document":     # prompt/arquivo anexado: é parte do pedido do usuário
                src = b.get("source") or {}
                data = src.get("data") if isinstance(src.get("data"), str) else ""
                parts.append(f"[documento anexado: {b.get('title') or 'sem título'}]\n{data}" if data else f"[documento anexado: {b.get('title') or 'sem título'} — conteúdo não textual]")
        c = "\n".join(parts)
    if not isinstance(c, str):
        return None
    t = _NOISE.sub("", c).strip()
    return None if not t or t.startswith(("Caveat:", "[Request interrupted")) else t


def user_requests(path: Path) -> list[str]:
    out = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            t = request_text(json.loads(ln))
        except ValueError:
            continue
        if t:
            out.append(t)
    return out


def _last_reply(path: Path) -> str | None:
    last = None
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(ln)
        except Exception:  # noqa: BLE001
            continue
        if o.get("type") == "assistant" and not o.get("isSidechain"):
            txt = "\n".join(b.get("text", "") for b in ((o.get("message") or {}).get("content") or []) if isinstance(b, dict) and b.get("type") == "text").strip()
            if txt:
                last = txt
    return last


def _files_read(path: Path) -> list[str]:
    """Arquivos abertos com Read, em caminho ABSOLUTO (caminhos relativos resolvidos pelo cwd gravado na própria linha do transcript)."""
    seen = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(ln)
        except Exception:  # noqa: BLE001
            continue
        if o.get("type") != "assistant" or o.get("isSidechain"):
            continue
        for b in ((o.get("message") or {}).get("content") or []):
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Read":
                fp = (b.get("input") or {}).get("file_path")
                if not fp:
                    continue
                q = Path(fp)
                if not q.is_absolute() and o.get("cwd"):
                    q = Path(o["cwd"]) / q
                s = str(q)
                if s not in seen:
                    seen.append(s)
    return seen


def _git(repo: Path, *a, keep_leading: bool = False) -> str:
    try:
        out = subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout
    except Exception:  # noqa: BLE001
        return ""
    return out.rstrip() if keep_leading else out.strip()     # porcelain começa com espaço significativo (" M arquivo")


def handoff(session_id: str | None = None, cwd: str | Path | None = None, transcript_path: str | None = None, repo: str | Path | None = None,
            test_command: list[str] | None = None, next_request: str | None = None, save: bool = True) -> dict:
    """Texto de handoff do B_HYBRID para continuar numa sessão nova do Claude Code (sem LLM)."""
    v = verify(FROZEN_HYBRID)
    if not v["ok"]:
        raise RuntimeError(f"B_HYBRID congelado não íntegro: {v}")
    from morsm_ai.claude_horizon import hybrid as HY
    p = find_transcript(session_id, cwd, transcript_path)
    if p is None:
        raise FileNotFoundError("transcript do Claude Code não encontrado")
    st = status(transcript_path=str(p))
    repo = Path(repo or cwd or ".").resolve()
    reqs, cut, total = [], 0, 0
    for i, t in enumerate(user_requests(p), 1):
        if len(t) > MAX_REQUEST_CHARS:
            t, cut = t[:MAX_REQUEST_CHARS] + f"\n[… pedido cortado pelo AETHERIA em {MAX_REQUEST_CHARS} caracteres; íntegra no transcript {p.name}]", cut + 1
        if total + len(t) > MAX_LEDGER_CHARS:
            reqs.append({"turn": i, "text": f"[pedidos a partir deste ponto omitidos por tamanho; íntegra no transcript {p.name}]"})
            break
        reqs.append({"turn": i, "text": t})
        total += len(t)
    is_git = bool(_git(repo, "rev-parse", "--is-inside-work-tree"))
    status_txt = _git(repo, "status", "--porcelain", "--", ".", keep_leading=True) if is_git else "(não é um repositório git)"
    stat = _git(repo, "diff", "--stat", "HEAD", "--", ".") if is_git else ""
    top = Path(_git(repo, "rev-parse", "--show-toplevel")) if is_git else repo
    changed = [str(top / ln[3:].strip().strip('"')) for ln in status_txt.splitlines() if is_git and len(ln) > 3]   # caminhos da porcelain são relativos à raiz do git
    if test_command:
        try:
            r = subprocess.run(test_command, cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
            tests = {"returncode": r.returncode, "tail": "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])}
        except Exception as e:  # noqa: BLE001
            tests = {"returncode": None, "tail": f"testes não executados: {type(e).__name__}: {e}"}
    else:
        tests = {"returncode": None, "tail": "(nenhum comando de teste informado ao AETHERIA)"}
    ck = {"git_status": status_txt, "diff_stat": stat, "changed_files": changed, "visible_tests": tests}
    z = st.get("zone") if st.get("ok") else "SELECTIVE"
    z_h = "PRESSURE" if z == "PRESSURE" else "SELECTIVE"
    files = _files_read(p)
    text = HY.handoff(z_h, reqs, ck, _last_reply(p), files, next_request or "(continue a partir daqui; o próximo pedido do usuário vem a seguir)", repo, 3000)
    out = {"handoff": text, "chars": len(text), "tokens_estimate_chars4": len(text) // 4, "zone": st.get("zone"), "status": st, "requests_included": len(reqs),
           "requests_cut": cut, "files_listed": min(60, len(files)), "how_to_use": "abra uma sessão nova (/clear) e cole o texto como primeira mensagem",
           "frozen": v["version"]}
    if save:
        record({"event": "handoff", "session": p.stem[:8], "zone": st.get("zone"), "active_context_tokens": st.get("active_context_tokens"),
                "handoff_tokens_estimate": out["tokens_estimate_chars4"]})
        HANDOFFS.mkdir(parents=True, exist_ok=True)
        f = HANDOFFS / f"{utc().replace(':', '')}_{p.stem[:8]}.md"
        from morsm_ai.telemetry.redact import redact
        f.write_text(redact(text)[0], encoding="utf-8")          # o arquivo fica em disco: segredos colados nos pedidos são redigidos
        out["saved_to"] = str(f)
    return out


# ------------------------------------------------------------------ merlyn-lh-1: memória de sessão para LLM local
class LHSessions:
    """Sessões longas com a memória do Static LH 1.0.1 (HOT/WARM/COLD + ledger de fatos + recuperação BM25 + checkpoint).
    O OOD do LH não é usado aqui (nunca disparou no DEV do 15LH); o orçamento é o do modo congelado `balanced`."""

    def __init__(self):
        v = verify(FROZEN_LH)
        if not v["ok"]:
            raise RuntimeError(f"Static LH não íntegro: {v}")
        from morsm_ai.long_horizon import config as LHC
        from morsm_ai.long_horizon.tokens import Counter
        fz = json.loads(FROZEN_LH.read_text(encoding="utf-8"))
        self.version = fz["version"]
        self.cfg = LHC.load(ENGINE_ROOT / fz["config_path"])
        self.counter = Counter()
        self.sessions: dict[str, dict] = {}

    def start(self, session_id: str | None = None) -> dict:
        from morsm_ai.long_horizon.memory import TieredMemory
        sid = session_id or uuid.uuid4().hex[:12]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", sid):
            raise ValueError("session_id: use só letras, dígitos, _ e - (até 64)")
        d = LH_SESSIONS / sid
        if d.exists() and sid not in self.sessions:
            raise FileExistsError(f"sessão {sid} já existe em disco; use outro id")
        self.sessions[sid] = {"mem": TieredMemory(self.counter, self.cfg, sid, d), "step": 0, "created": utc()}
        return {"session_id": sid, "engine": self.version, "budgets": self.cfg["modes"][self.cfg["context"]["mode"]]}

    def _get(self, sid: str) -> dict:
        if sid not in self.sessions:
            raise KeyError(f"sessão desconhecida: {sid} (crie com action=start)")
        return self.sessions[sid]

    def add(self, sid: str, content: str, kind: str = "file", path: str | None = None) -> dict:
        s = self._get(sid)
        s["step"] += 1
        m = s["mem"]
        if kind == "file":
            m.add_file(path or f"item_{s['step']}", content, s["step"])
        elif kind == "user":
            m.add_user(content, s["step"])
        else:
            raise ValueError("kind: file | user")
        if s["step"] % int(self.cfg["context"]["checkpoint_interval"]) == 0:
            m.checkpoint(s["step"])
        return {"session_id": sid, "step": s["step"], "critical_facts": len(m.ledger.pinned()), "dedup_tokens_saved": m.stats["dedup_tokens_saved"]}

    def ask(self, sid: str, question: str, run_llm: bool = False, llm_model: str | None = None) -> dict:
        from morsm_ai.long_horizon.harness import baseline_prompt
        s = self._get(sid)
        s["step"] += 1
        m = s["mem"]
        t0 = time.perf_counter()
        b = m.build(question, self.cfg["modes"][self.cfg["context"]["mode"]], s["step"])
        _, full, _ = baseline_prompt(m.events, question, self.counter)     # contrafactual: histórico integral
        out = {"session_id": sid, "step": s["step"], "model": "merlyn-lh-1", "engine": self.version,
               "messages": [{"role": "system", "content": b["system"]}, {"role": "user", "content": b["user"]}],
               "usage": {"input_tokens_logical": b["logical_in"], "full_history_tokens_logical_cf": full, "tokens_saved_cf": full - b["logical_in"],
                         "saving_pct_cf": round(100 * (1 - b["logical_in"] / full), 1) if full else None, "counterfactual": True},
               "memory": {"hot_tokens": b["hot_tokens"], "warm_tokens": b["warm_tokens"], "retrieval_tokens": b["retrieval_tokens"], "retrieval_count": b["retrieval_count"],
                          "critical_facts": b["critical_fact_count"], "actions": sorted({d["action"] for d in b["decisions"]})},
               "decision_ms": round((time.perf_counter() - t0) * 1000, 1)}
        record({"event": "session_ask", "session": sid[:8], "full_tokens": full, "sent_tokens": b["logical_in"]})
        answer = None
        if run_llm:
            from morsm_ai.long_horizon.adapters import OllamaAdapter
            cfg = json.loads(json.dumps(self.cfg))
            if llm_model:
                cfg["provider"]["model"] = llm_model
            r = OllamaAdapter(cfg, self.counter).execute(b["system"], b["user"], seed=s["step"])
            answer = r.get("response")
            out["answer"] = answer
            out["llm"] = {"provider_input_tokens": r["usage"].get("input_tokens"), "provider_output_tokens": r["usage"].get("output_tokens"), "finish_reason": r.get("finish_reason")}
        m.add_qa(question, (answer or "(answer not recorded)").strip()[:200], s["step"])
        return out

    def info(self, sid: str) -> dict:
        s = self._get(sid)
        m = s["mem"]
        return {"session_id": sid, "step": s["step"], "events": len(m.events), "segments": len(m.segments), "critical_facts": len(m.ledger.pinned()), "stats": dict(m.stats)}
