"""Extrator de características operacionais (F1: antes da compressão; F2: após a compressão, antes da inferência) e medidas informacionais.

Só usa texto PÚBLICO (contexto, pergunta, contexto entregue). Nunca recebe gabarito, fatos necessários ou FR (teste automatizado de proibição).
Medidas informacionais (alfabeto = ids do tokenizador do 7B para tokens; caracteres Unicode para caracteres; palavras = [A-Za-z_]+|\\d+ em minúsculas):
  Shannon H = −Σ p log2 p (bits); H_norm = H / log2(K) com K = nº de categorias observadas (estimador plug-in, sem correção de viés: declarado);
  Tsallis S_q = (1 − Σ p^q)/(q − 1), q ≠ 1; para q = 1 o limite é a entropia em nats (unidade DIFERENTE da de Shannon em bits: não somar nem comparar sem converter);
  JS e KL (bits) entre a distribuição de palavras da pergunta e a do contexto, com suavização aditiva ε = 1e-3 sobre o vocabulário da união;
  compressibilidade = bytes zlib(nível 9) / bytes; redundância = 1 − H_norm(tokens). Nada disto mede significado semântico.
"""
from __future__ import annotations

import math
import re
import zlib
from collections import Counter
from typing import Callable

import numpy as np

from morsm_ai.context import detector, recovery

FEATURES_VERSION = "morsm_ai.rsm.features-1.0.0"
Q_GRID = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
KINDS = ("source_code", "log", "stack_trace", "test_output", "json", "tabular", "git_diff", "documentation", "conversation_history", "tool_output", "mixed")
_W = re.compile(r"[A-Za-z_]+|\d+")
FORBIDDEN = ("answers", "needed", "FR", "gabarito", "hidden", "Y", "Y_M0", "case_id", "family_id", "T_out")   # nomes que nunca podem ser característica operacional


def shannon(counts: Counter) -> tuple[float, float]:
    n = sum(counts.values())
    if n == 0:
        return 0.0, 0.0
    p = np.array(list(counts.values()), float) / n
    H = float(-(p * np.log2(p)).sum())
    K = len(p)
    return H, (H / math.log2(K) if K > 1 else 0.0)


def tsallis(counts: Counter, q: float) -> float:
    n = sum(counts.values())
    if n == 0:
        return 0.0
    p = np.array(list(counts.values()), float) / n
    if abs(q - 1) < 1e-12:
        return float(-(p * np.log(p)).sum())          # nats
    return float((1 - (p ** q).sum()) / (q - 1))


def js_kl(a: Counter, b: Counter, eps: float = 1e-3) -> tuple[float, float, float]:
    vocab = set(a) | set(b)
    if not vocab or not a or not b:
        return 0.0, 0.0, 0.0
    pa = np.array([a.get(w, 0) + eps for w in vocab], float)
    pb = np.array([b.get(w, 0) + eps for w in vocab], float)
    pa, pb = pa / pa.sum(), pb / pb.sum()
    m = 0.5 * (pa + pb)
    kl = lambda x, y: float((x * np.log2(x / y)).sum())  # noqa: E731
    return 0.5 * kl(pa, m) + 0.5 * kl(pb, m), kl(pa, pb), kl(pb, pa)


def line_class(ln: str) -> str:
    s = ln.strip()
    if not s:
        return "blank"
    if re.match(r'^("[\w\-]+"\s*:|[{}\[\]],?$)', s):
        return "json"
    if re.match(r"^(def |class |import |from \w+ import|return |@|\s{4,}\S)|[;{}]\s*$|\w+\(.*\)", ln):
        return "code"
    return "text"


def f1(context: str, question: str, ids_fn: Callable[[str], list[int]]) -> dict:
    """Características F1 (antes da compressão)."""
    det = detector.detect(context)
    lines = context.split("\n")
    nonblank = [ln for ln in lines if ln.strip()]
    toks = ids_fn(context)
    tc = Counter(toks)
    ch = Counter(context)
    words = [w.lower() for w in _W.findall(context)]
    wc = Counter(words)
    qw = [w.lower() for w in _W.findall(question)]
    qids = recovery.identifiers(question)
    Ht, Htn = shannon(tc)
    Hc, Hcn = shannon(ch)
    Hw, Hwn = shannon(wc)
    js, klqc, klcq = js_kl(Counter(qw), wc)
    cls = Counter(line_class(ln) for ln in nonblank)
    n_nb = max(len(nonblank), 1)
    sc = np.array(recovery.score_lines(lines, question, qids))
    pos = np.sort(sc[sc > 0])[::-1]
    top = pos[:20]
    pn = top / top.sum() if len(top) else top
    data = context.encode("utf-8")
    out = {"T_context": len(toks), "n_lines": len(lines), "n_words": len(words), "n_units": sum(1 for i, ln in enumerate(lines) if ln.strip() and (i == 0 or not lines[i - 1].strip())),
           "len_question_words": len(qw), "n_ids": len(qids), "id_density": len(qids) / max(len(qw), 1),
           "ids_in_context_frac": (sum(i in context for i in qids) / len(qids)) if qids else 1.0,
           "prop_code": cls["code"] / n_nb, "prop_json": cls["json"] / n_nb, "prop_text": cls["text"] / n_nb,
           "dup_line_frac": 1 - len(set(nonblank)) / n_nb, "ttr": len(wc) / max(len(words), 1), "compressibility": len(zlib.compress(data, 9)) / max(len(data), 1),
           "H_tok": Ht, "H_tok_norm": Htn, "H_char": Hc, "H_char_norm": Hcn, "H_word": Hw, "H_word_norm": Hwn, "redundancy_tok": 1 - Htn,
           "JS_q_ctx": js, "KL_q_ctx": klqc, "KL_ctx_q": klcq,
           "bm25_top1": float(pos[0]) if len(pos) else 0.0, "bm25_top10_mean": float(pos[:10].mean()) if len(pos) else 0.0,
           "bm25_entropy_top20": float(-(pn * np.log2(pn + 1e-12)).sum()) if len(pn) else 0.0, "n_candidates": int((sc > 0).sum()),
           "bm25_gini": float(1 - 2 * np.sum(np.cumsum(np.sort(pos)) / max(pos.sum(), 1e-12)) / max(len(pos), 1) + 1 / max(len(pos), 1)) if len(pos) else 0.0}
    for q in Q_GRID:
        out[f"Tsallis_tok_q{str(q).replace('.', '')}"] = tsallis(tc, q)
        out[f"Tsallis_word_q{str(q).replace('.', '')}"] = tsallis(wc, q)
    for k in KINDS:
        out[f"kind_{k}"] = int(det["type"] == k)
    out["kind"] = det["type"]
    return out


def f2(original: str, delivered_ctx: str, recovered: str, question: str, meta: dict, ids_fn: Callable[[str], list[int]]) -> dict:
    """Características F2 (após a compressão; sem gabarito)."""
    qids = recovery.identifiers(question)
    full = delivered_ctx + "\n" + recovered
    ow, dw = set(w.lower() for w in _W.findall(original)), set(w.lower() for w in _W.findall(full))
    ot = meta["T_context_original"]
    kept = meta.get("L1_kept_lines")
    nl = max(len(original.split("\n")), 1)
    return {"T_delivered": meta["T_context_delivered"], "T_recovery": meta["T_recovery"], "frac_retained": meta["T_context_delivered"] / max(ot, 1),
            "frac_recovered": meta["T_recovery"] / max(ot, 1), "n_chunks": len(meta["recovery"]["chunks"]),
            "id_coverage": (sum(i in full for i in qids) / len(qids)) if qids else 1.0, "jaccard_words": len(ow & dw) / max(len(ow | dw), 1),
            "lex_coverage": len(ow & dw) / max(len(ow), 1), "struct_coverage": (len(kept) / nl) if kept is not None else 1.0}


def validate_feature_names(cols) -> list[str]:
    """Nomes proibidos como entrada operacional (retorna os violadores)."""
    bad = []
    for c in cols:
        if c in FORBIDDEN or c.startswith("Y") or c.endswith("_hidden") or c.startswith("FR"):
            bad.append(c)
    return bad
