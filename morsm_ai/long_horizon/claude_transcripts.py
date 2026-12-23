"""Telemetria REAL de sessões do Claude Code a partir dos transcripts locais (~/.claude/projects/**/*.jsonl). Só leitura.

Grava apenas contagens e hashes (sessão e projeto pseudonimizados com o sal local do AETHERIA); nenhum conteúdo sai do transcript.
Status: REAL_EXECUTION observacional (sessões que o usuário de fato rodou). Não é um A/B: não há braço com MORSM-AI.
Contrafactual de deduplicação: SIMULATED (o que um DEDUPLICATE lossless removeria das releituras idênticas antes da próxima compactação).
Tokens de conteúdo duplicado: ESTIMADOS com o tokenizador Qwen (proxy; o tokenizador do Claude não está disponível).
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from morsm_ai.long_horizon.adapters import ClaudeTranscriptAdapter

CLAUDE_DIR = Path.home() / ".claude" / "projects"


def _pseudo(v) -> str | None:
    try:
        from AETHERIA.aetheria.agent_usage import pseudo   # mesmo sal local do painel, se disponível
        return pseudo(v)
    except Exception:  # noqa: BLE001
        return hashlib.sha256(f"lh15|{v}".encode()).hexdigest()[:16] if v is not None else None


def _text(c) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)
    return ""


def analyze_session(path: Path, counter=None) -> dict | None:
    ad = ClaudeTranscriptAdapter()
    calls, order = {}, []
    tool_meta, seen, boundary_idx = {}, {}, 0
    compactions = dup_events = dup_tokens = reread_unchanged = repeat_cmd = 0
    dup_positions = []     # (índice da chamada em que o duplicado entrou, tokens, segmento)
    edits_since = defaultdict(int)
    session = project = None
    with open(path, "rb") as f:
        for raw in f:
            try:
                o = json.loads(raw)
            except Exception:  # noqa: BLE001
                continue
            session = session or o.get("sessionId")
            project = project or o.get("cwd")
            if o.get("type") == "system" and o.get("subtype") == "compact_boundary" or o.get("isCompactSummary"):
                compactions += 1
                boundary_idx += 1
                seen = {}
                continue
            m = o.get("message") or {}
            if o.get("type") == "assistant" and isinstance(m.get("usage"), dict) and m.get("id"):
                if m["id"] not in calls:
                    order.append(m["id"])
                calls[m["id"]] = {**ad.get_usage(m["usage"]), "sidechain": bool(o.get("isSidechain")), "seg": boundary_idx}
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        inp = b.get("input") or {}
                        tool_meta[b.get("id")] = (b.get("name"), inp.get("file_path") or inp.get("command") or inp.get("path"))
                        if b.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                            edits_since[inp.get("file_path")] += 1
            if o.get("type") == "user" and isinstance(m.get("content"), list):
                for b in m["content"]:
                    if not (isinstance(b, dict) and b.get("type") == "tool_result"):
                        continue
                    txt = _text(b.get("content"))
                    if len(txt) < 200:
                        continue
                    name, target = tool_meta.get(b.get("tool_use_id"), (None, None))
                    h = hashlib.sha256(txt.encode("utf-8", "ignore")).hexdigest()
                    key = (name, target, h)
                    if key in seen:
                        dup_events += 1
                        t = counter.count(txt) if counter else len(txt) // 4
                        dup_tokens += t
                        dup_positions.append((len(order), t, boundary_idx))
                        if name == "Read" and edits_since[target] == seen[key]:
                            reread_unchanged += 1
                        if name == "Bash":
                            repeat_cmd += 1
                    else:
                        seen[key] = edits_since[target] if name == "Read" else 0
    if not calls:
        return None
    rows = [calls[i] for i in order]
    main = [r for r in rows if not r["sidechain"]]
    ctx = [r["context_tokens_call"] for r in rows]
    cum = sum(r["context_tokens_call"] + (r["output_tokens"] if isinstance(r["output_tokens"], int) else 0) for r in rows)
    segs = [r["seg"] for r in rows]
    avoid = 0
    for pos, t, seg in dup_positions:   # o duplicado permanece no contexto das chamadas seguintes do mesmo segmento (até a próxima compactação)
        avoid += t * sum(1 for s in segs[pos:] if s == seg)
    s = lambda k: sum(r[k] for r in rows if isinstance(r[k], int))  # noqa: E731
    return {"session": _pseudo(session), "project": _pseudo(project), "calls": len(rows), "main_calls": len(main), "subagent_calls": len(rows) - len(main),
            "input_tokens": s("input_tokens"), "cached_input_tokens": s("cached_input_tokens"), "cache_creation_tokens": s("cache_creation_tokens"),
            "output_tokens": s("output_tokens"), "session_tokens_cumulative": cum, "context_tokens_peak": max(ctx), "context_tokens_median": sorted(ctx)[len(ctx) // 2],
            "compactions": compactions, "duplicate_tool_results": dup_events, "duplicate_tokens_estimated": dup_tokens, "rework_reread_unchanged": reread_unchanged,
            "rework_repeated_bash_output": repeat_cmd, "dedup_avoidable_context_tokens_estimated": avoid,
            "dedup_avoidable_share": avoid / cum if cum else None}


def analyze(projects: Path | None, out_dir: Path, use_tokenizer: bool = True) -> dict:
    projects = projects or CLAUDE_DIR
    counter = None
    if use_tokenizer:
        from morsm_ai.long_horizon.tokens import Counter
        counter = Counter()
    rows = []
    for p in sorted(projects.rglob("*.jsonl")):
        try:
            r = analyze_session(p, counter)
        except Exception as e:  # noqa: BLE001
            r = {"session": _pseudo(str(p)), "error": f"{type(e).__name__}"}
        if r:
            r["is_subagent_file"] = "subagents" in p.parts
            rows.append(r)
    out_dir.mkdir(parents=True, exist_ok=True)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(out_dir / "claude_sessions_real.csv", index=False)
    ok = df[df.get("error").isna()] if "error" in df else df
    big = ok[ok["session_tokens_cumulative"] >= 30000]
    head = {"status": "REAL_EXECUTION (observacional, transcripts locais; sem braço MORSM-AI)", "n_transcripts": int(len(df)), "n_parsed": int(len(ok)),
            "n_sessions_ge_30k": int(len(big)), "max_session_tokens_cumulative": int(ok["session_tokens_cumulative"].max()),
            "median_session_tokens_cumulative_ge_30k": float(big["session_tokens_cumulative"].median()) if len(big) else None,
            "max_context_tokens_peak": int(ok["context_tokens_peak"].max()), "total_session_tokens": int(ok["session_tokens_cumulative"].sum()),
            "cache_read_share": float(ok["cached_input_tokens"].sum() / ok["session_tokens_cumulative"].sum()),
            "sessions_with_compaction": int((ok["compactions"] > 0).sum()), "duplicate_tool_results": int(ok["duplicate_tool_results"].sum()),
            "rework_reread_unchanged": int(ok["rework_reread_unchanged"].sum()), "rework_repeated_bash_output": int(ok["rework_repeated_bash_output"].sum()),
            "dedup_avoidable_context_tokens_estimated": int(ok["dedup_avoidable_context_tokens_estimated"].sum()),
            "dedup_avoidable_share_of_total": float(ok["dedup_avoidable_context_tokens_estimated"].sum() / ok["session_tokens_cumulative"].sum()),
            "dedup_status": "SIMULATED (contrafactual; tokens do duplicado estimados com o tokenizador Qwen)", "cost": "NA (sem tabela de preço verificada)"}
    (out_dir / "claude_summary.json").write_text(json.dumps(head, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"headline": head, "rows": rows}
