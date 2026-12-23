"""Memória em três níveis da sessão e montagem do prompt de cada chamada.

HOT  : o que vai inteiro no prompt (fatos críticos fixados, eventos mais recentes dentro do orçamento, últimos turnos de pergunta/resposta).
WARM : resumos estruturais determinísticos dos arquivos que saíram do HOT (caminho, linhas, nomes de topo em ordem).
COLD : conteúdo integral de tudo (em memória e em `cold.jsonl` redigido), recuperável por busca lexical BM25.

Ações registradas (cada uma com action, reason, features, predicted_gain, predicted_risk, confidence):
KEEP, DEDUPLICATE, COMPRESS, SUMMARIZE, CHECKPOINT, RETRIEVE, ARCHIVE, DROP_SAFE, CONSERVATIVE (essa no controlador).
Sem LLM em nenhuma etapa (resumo, recuperação e compressão são determinísticos). Conteúdo crítico nunca sai do HOT.
O prompt nunca passa do teto do provedor: se não couber, o HOT encolhe (BUDGET_SHRINK) e, no limite, ContextOverflow — nunca truncamento silencioso.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import re
from collections import Counter as Bag
from pathlib import Path

from morsm_ai.context import lossless
from morsm_ai.long_horizon.config import prompt_ceiling
from morsm_ai.long_horizon.facts import FactLedger
from morsm_ai.telemetry import redact as RD

SYSTEM = ("You are a coding assistant in a long working session. Use the session context to answer the question. "
          "Reply with only the answer (a single identifier or value), no explanation.")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
PATHLIKE = re.compile(r"`([^`]+\.[A-Za-z0-9]+)`")
RULE_RISK = {"ARCHIVE": 0.10, "DROP_SAFE": 0.02, "DEDUPLICATE": 0.0, "COMPRESS": 0.0, "SUMMARIZE": 0.0, "RETRIEVE": 0.0, "KEEP": 0.0, "CHECKPOINT": 0.0,
             "BUDGET_SHRINK": 0.25}


class ContextOverflow(RuntimeError):
    pass


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def terms(s: str) -> list[str]:
    out = []
    for w in WORD.findall(s):
        w = w.lower()
        out.append(w)
        if "_" in w:
            out.extend(p for p in w.split("_") if len(p) > 2)
    return out


def outline(path: str, content: str) -> str:
    n = content.count("\n") + 1
    try:
        names = [nd.name for nd in ast.parse(content).body if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        return f"{path}: {n} lines; top-level definitions in order: {', '.join(names) if names else '(none)'}"
    except SyntaxError:
        head = [ln.strip() for ln in content.splitlines() if ln.strip()][:3]
        return f"{path}: {n} lines; begins: {' | '.join(head)[:200]}"


def chunks(content: str) -> list[tuple[int, int, str]]:
    """Blocos contíguos: um por definição de topo (com decoradores) e o cabeçalho; sem AST, janelas de 40 linhas."""
    lines = content.splitlines()
    try:
        body = ast.parse(content).body
    except SyntaxError:
        return [(i + 1, min(i + 40, len(lines)), "\n".join(lines[i:i + 40])) for i in range(0, len(lines), 40)]
    spans, prev = [], 1
    for nd in body:
        start = min([nd.lineno] + [d.lineno for d in getattr(nd, "decorator_list", [])])
        end = getattr(nd, "end_lineno", nd.lineno)
        if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if start > prev:
                spans.append((prev, start - 1))
            spans.append((start, end))
            prev = end + 1
    if prev <= len(lines):
        spans.append((prev, len(lines)))
    return [(a, b, "\n".join(lines[a - 1:b])) for a, b in spans if "\n".join(lines[a - 1:b]).strip()]


def decision(action: str, reason: str, features: dict | None = None, gain: int = 0, risk: float | None = None, confidence: float = 1.0) -> dict:
    return {"action": action, "reason": reason, "features": features or {}, "predicted_gain": int(gain),
            "predicted_risk": RULE_RISK.get(action, 0.0) if risk is None else risk, "confidence": confidence, "risk_source": "rule" if risk is None else "model"}


class TieredMemory:
    def __init__(self, counter, cfg: dict, session_id: str, run_dir: Path | None = None):
        self.c, self.cfg, self.session_id = counter, cfg, session_id
        self.run_dir = Path(run_dir) if run_dir else None
        self.ledger = FactLedger(session_id, (self.run_dir / "critical_facts.jsonl") if self.run_dir else None)
        self.events: list[dict] = []        # trajetória bruta (é o que os baselines enviam)
        self.segments: list[dict] = []      # memória gerida
        self.pending: list[dict] = []       # decisões desde a última montagem
        self.prev_hot: set[str] = set()
        self.summarized: set[str] = set()
        self.stats = {"dedup_tokens_saved": 0, "dedup_segments": 0, "dedup_false_positive": 0, "compress_tokens_saved": 0, "checkpoints": 0,
                      "tokens_archived": 0, "tokens_dropped_safe": 0}

    # ------------------------------------------------------------------ entrada de eventos
    def _seg(self, kind: str, step: int, content: str, path: str | None = None) -> dict:
        tok = self.c.count(content)
        text, ctok = content, tok
        if kind == "file" and self.cfg["context"]["compress_lossless"]:
            comp, meta = lossless.compress(content)
            if lossless.verify(content, comp, meta):
                k = self.c.count(comp)
                if k < tok:
                    text, ctok = comp, k
                    self.stats["compress_tokens_saved"] += tok - k
                    self.pending.append(decision("COMPRESS", "L0 sem perda verificado por reconstrução", {"path": path, "tokens": tok}, tok - k))
        s = {"sid": f"S{len(self.segments) + 1:04d}", "kind": kind, "step": step, "touch": step, "path": path, "sha": sha(content), "content": content,
             "text": text, "tokens": tok, "text_tokens": ctok, "superseded": False,
             "chunks": [(a, b, t, self.c.count(t)) for a, b, t in chunks(content)] if kind == "file" else []}
        self.segments.append(s)
        self._cold(s)
        return s

    def _cold(self, s: dict) -> None:
        if not self.run_dir:
            return
        red, n = RD.redact(s["content"])
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with open(self.run_dir / "cold.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"sid": s["sid"], "kind": s["kind"], "step": s["step"], "path": s["path"], "sha": s["sha"], "redacted": n > 0, "content": red},
                                ensure_ascii=False) + "\n")

    def add_file(self, path: str, content: str, step: int) -> dict:
        self.events.append({"step": step, "kind": "file", "path": path, "content": content})
        live = [s for s in self.segments if s["kind"] == "file" and s["path"] == path and not s["superseded"]]
        if live and self.cfg["context"]["dedup"] and live[-1]["sha"] == sha(content):
            s = live[-1]
            if s["content"] != content:          # colisão de hash: nunca deduplicar conteúdo diferente
                self.stats["dedup_false_positive"] += 1
            else:
                s["touch"] = step
                self.stats["dedup_tokens_saved"] += s["tokens"]
                self.stats["dedup_segments"] += 1
                self.pending.append(decision("DEDUPLICATE", "releitura com conteúdo idêntico (SHA-256 e bytes iguais); mantida uma cópia, recência atualizada",
                                             {"path": path, "first_step": s["step"]}, s["tokens"]))
                return self._seg("note", step, f"[step {step}] read_file `{path}` → unchanged since step {s['step']} (content shown once).")
        for s in live:
            s["superseded"] = True
            self.pending.append(decision("ARCHIVE", "versão substituída por releitura com conteúdo diferente (fica no COLD, fora da recuperação)",
                                         {"path": path, "old_step": s["step"]}, s["text_tokens"]))
        return self._seg("file", step, content, path)

    def add_user(self, text: str, step: int) -> dict:
        self.events.append({"step": step, "kind": "user", "content": text})
        if self.cfg["safety"]["preserve_critical_facts"]:
            self.ledger.detect(text, "user_message", step)
        return self._seg("user", step, f"[step {step}] user: {text}")

    def add_qa(self, question: str, answer: str, step: int) -> dict:
        self.events.append({"step": step, "kind": "qa", "question": question, "content": answer})
        return self._seg("qa", step, f"[step {step}] Q: {question}\nA: {answer}")

    # ------------------------------------------------------------------ renderização
    @staticmethod
    def render_seg(s: dict) -> str:
        if s["kind"] == "file":
            return f"[step {s['touch']}] read_file `{s['path']}`:\n{s['text']}"
        return s["text"]

    def _retrieve(self, question: str, hot_ids: set, budget: int, k: int) -> tuple[list[tuple], list[dict]]:
        cand = [(s, a, b, t, n) for s in self.segments if s["kind"] == "file" and not s["superseded"] and s["sid"] not in hot_ids for (a, b, t, n) in s["chunks"]]
        if not cand or budget <= 0 or k <= 0:
            return [], []
        named = {p for p in PATHLIKE.findall(question)}
        if named and any(s["path"] in named for s, *_ in cand):
            cand = [x for x in cand if x[0]["path"] in named]
        q = terms(question)
        docs = [Bag(terms(t)) for _, _, _, t, _ in cand]
        N, avg = len(docs), (sum(sum(d.values()) for d in docs) / len(docs)) or 1
        df = Bag(w for d in docs for w in d)
        scores = []
        for i, d in enumerate(docs):
            L = sum(d.values())
            sc = sum(math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5)) * d[w] * 2.2 / (d[w] + 1.2 * (0.25 + 0.75 * L / avg)) for w in set(q) if d[w])
            scores.append(sc)
        order = sorted(range(N), key=lambda i: -scores[i])
        out, used, dec = [], 0, []
        for i in order:
            if len(out) >= k or scores[i] <= 0:
                break
            s, a, b, t, n = cand[i]
            if used + n > budget:
                continue
            out.append((s, a, b, t, n))
            used += n
        if out:
            dec.append(decision("RETRIEVE", "BM25 lexical sobre blocos do COLD (restrito ao arquivo citado, se houver)",
                                {"n_chunks": len(out), "paths": sorted({x[0]["path"] for x in out}), "top_score": round(scores[order[0]], 3)}, -used))
        return out, dec

    def build(self, question: str, budgets: dict, step: int) -> dict:
        ceiling = prompt_ceiling(self.cfg)
        qa_keep = int(self.cfg["context"]["qa_keep"])
        decs = list(self.pending)
        self.pending = []
        live = [s for s in self.segments if not s["superseded"]]
        qas = [s for s in live if s["kind"] == "qa"]
        old_qa = {s["sid"] for s in qas[:-qa_keep]} if qa_keep >= 0 else set()
        hot_budget = int(budgets["hot_budget"])
        facts_txt = self.ledger.render()
        self.ledger.mark_used(step)
        while True:
            hot, used = [], 0
            for s in sorted(live, key=lambda s: (-s["touch"], s["sid"])):
                if s["sid"] in old_qa or s["kind"] == "user" and self.ledger.pinned() and any(f["text"] in s["content"] for f in self.ledger.pinned()):
                    continue                     # fatos fixados já estão no bloco de fatos; turnos antigos de Q/A saem com DROP_SAFE
                n = s["text_tokens"] + 12
                if used + n > hot_budget:
                    continue
                hot.append(s)
                used += n
            hot_ids = {s["sid"] for s in hot}
            warm_lines, wused = [], 0
            for s in sorted([s for s in live if s["kind"] == "file" and s["sid"] not in hot_ids], key=lambda s: -s["touch"]):
                line = outline(s["path"], s["content"])
                n = self.c.count(line) + 2
                if wused + n > int(budgets["warm_budget"]):
                    break
                warm_lines.append(line)
                wused += n
            retrieved, rdec = self._retrieve(question, hot_ids, int(budgets["retrieval_budget"]), int(self.cfg["context"]["retrieval_chunks"]))
            parts = []
            if facts_txt:
                parts.append("## " + facts_txt)
            if warm_lines:
                parts.append("## Session memory (summaries of files read earlier)\n" + "\n".join(warm_lines))
            if retrieved:
                parts.append("## Retrieved excerpts from files read earlier\n" + "\n\n".join(
                    f"`{s['path']}` lines {a}-{b} (read at step {s['touch']}):\n{t}" for s, a, b, t, _ in retrieved))
            parts.append("## Recent session (oldest first)\n" + "\n\n".join(self.render_seg(s) for s in sorted(hot, key=lambda s: (s["touch"], s["sid"]))))
            parts.append(f"## Question\n{question}")
            user = "\n\n".join(parts)
            logical = self.c.chat(SYSTEM, user)
            if logical <= ceiling:
                break
            if hot_budget <= 0:
                raise ContextOverflow(f"prompt mínimo ({logical}) acima do teto ({ceiling}); fatos fixados + pergunta não cabem")
            new_budget = max(0, hot_budget - (logical - ceiling) - 256)
            decs.append(decision("BUDGET_SHRINK", "prompt acima do teto do provedor: HOT reduzido (nunca truncamento silencioso)",
                                 {"logical": logical, "ceiling": ceiling, "hot_budget": hot_budget, "new_hot_budget": new_budget}, logical - ceiling))
            hot_budget = new_budget
        # movimentos entre camadas desde a última chamada
        for s in live:
            if s["sid"] in self.prev_hot and s["sid"] not in hot_ids:
                if s["kind"] == "qa":
                    self.stats["tokens_dropped_safe"] += s["text_tokens"]
                    decs.append(decision("DROP_SAFE", "turno antigo de pergunta/resposta sai do HOT (íntegro no COLD)", {"sid": s["sid"]}, s["text_tokens"]))
                else:
                    self.stats["tokens_archived"] += s["text_tokens"]
                    decs.append(decision("ARCHIVE", "HOT → COLD por orçamento; recuperável por BM25", {"sid": s["sid"], "path": s["path"], "kind": s["kind"]}, s["text_tokens"]))
                if s["kind"] == "file" and s["sid"] not in self.summarized:
                    self.summarized.add(s["sid"])
                    decs.append(decision("SUMMARIZE", "resumo estrutural determinístico (WARM)", {"sid": s["sid"], "path": s["path"]}, 0))
        decs.append(decision("KEEP", "eventos no HOT", {"n_hot": len(hot), "hot_tokens": used}, 0))
        decs.extend(rdec)
        self.prev_hot = hot_ids
        tok_warm = self.c.count("\n".join(warm_lines)) if warm_lines else 0
        return {"system": SYSTEM, "user": user, "logical_in": logical, "hot_ids": sorted(hot_ids), "hot_tokens": used, "warm_tokens": tok_warm,
                "retrieval_tokens": sum(x[4] for x in retrieved), "retrieval_count": len(retrieved), "facts_tokens": self.c.count(facts_txt) if facts_txt else 0,
                "critical_fact_count": len(self.ledger.pinned()), "decisions": decs, "hot_budget_effective": hot_budget}

    # ------------------------------------------------------------------ checkpoint
    def state_hash(self) -> str:
        st = [(s["sid"], s["sha"], s["touch"], s["superseded"]) for s in self.segments] + [f["content_hash"] for f in self.ledger.facts]
        return sha(json.dumps(st))

    def checkpoint(self, step: int) -> dict:
        self.stats["checkpoints"] += 1
        ck = {"session_id": self.session_id, "step": step, "state_hash": self.state_hash(), "stats": dict(self.stats),
              "segments": [{k: s[k] for k in ("sid", "kind", "step", "touch", "path", "sha", "tokens", "superseded")} for s in self.segments],
              "facts": [{k: v for k, v in f.items()} for f in self.ledger.facts], "prev_hot": sorted(self.prev_hot)}
        p = None
        if self.run_dir:
            p = self.run_dir / "checkpoints" / f"ckpt_step{step:03d}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(ck, ensure_ascii=False), encoding="utf-8")
        self.pending.append(decision("CHECKPOINT", "intervalo de checkpoint", {"step": step, "path": str(p) if p else None}, 0))
        return {"path": p, "state_hash": ck["state_hash"]}

    @classmethod
    def restore(cls, counter, cfg: dict, run_dir: Path, ckpt: Path) -> "TieredMemory":
        """Reconstrói a memória a partir do checkpoint + cold.jsonl e confere o state_hash (conteúdo redigido é sinalizado)."""
        ck = json.loads(Path(ckpt).read_text(encoding="utf-8"))
        cold = {}
        for ln in (Path(run_dir) / "cold.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(ln)
            cold[r["sid"]] = r
        m = cls(counter, cfg, ck["session_id"], None)
        for meta in ck["segments"]:
            r = cold[meta["sid"]]
            if not r["redacted"] and sha(r["content"]) != meta["sha"]:
                raise RuntimeError(f"COLD corrompido em {meta['sid']}")
            s = {**meta, "content": r["content"], "text": r["content"], "text_tokens": meta["tokens"],
                 "chunks": [(a, b, t, counter.count(t)) for a, b, t in chunks(r["content"])] if meta["kind"] == "file" else []}
            m.segments.append(s)
        m.ledger.facts = ck["facts"]
        m.prev_hot = set(ck["prev_hot"])
        if m.state_hash() != ck["state_hash"]:
            raise RuntimeError("state_hash diferente após restauração")
        return m
