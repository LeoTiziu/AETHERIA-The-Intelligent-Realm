"""L0 — compressão SEM PERDA, com verificação por reconstrução.

Forma canônica (equivalência de fatos): fim de linha LF, sem espaços à direita, no máximo uma linha em branco seguida.
Transformações (todas reversíveis por `expand` até a forma canônica, verificado em `verify`):
1. canonicalização de espaço em branco;
2. JSON: minificação (só se o conteúdo inteiro é JSON; igualdade de `json.loads` verificada);
3. runs de ≥ 3 linhas idênticas consecutivas → primeira linha + `[previous line repeated N more times]`;
4. blocos idênticos (parágrafos de ≥ 3 linhas separados por linha em branco) repetidos → `[duplicate of block at lines a-b]`
   (números de linha da forma canônica).
"""
from __future__ import annotations

import json
import re

L0_VERSION = "morsm_ai.context.lossless-1.0.0"
_REP = re.compile(r"^\[previous line repeated (\d+) more times\]$")
_DUP = re.compile(r"^\[duplicate of block at lines (\d+)-(\d+)\]$")


def canonical(text: str) -> str:
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in t.split("\n")]
    out, blank = [], 0
    for ln in lines:
        blank = blank + 1 if ln == "" else 0
        if blank <= 1:
            out.append(ln)
    return "\n".join(out).strip("\n")


def compress(text: str) -> tuple[str, dict]:
    c = canonical(text)
    meta = {"version": L0_VERSION, "json_minified": False, "runs_collapsed": 0, "blocks_deduplicated": 0}
    try:
        obj = json.loads(c)
        if isinstance(obj, (dict, list)):
            m = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
            meta["json_minified"] = True
            return m, meta
    except Exception:  # noqa: BLE001
        pass
    lines = c.split("\n")
    # 4. blocos duplicados (antes dos runs, sobre linhas canônicas numeradas a partir de 1)
    seen: dict[tuple[str, ...], tuple[int, int]] = {}
    out: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i] != "" and (i == 0 or lines[i - 1] == ""):
            j = i
            while j < len(lines) and lines[j] != "":
                j += 1
            blk = tuple(lines[i:j])
            if len(blk) >= 3 and not any(_REP.match(x) or _DUP.match(x) for x in blk):
                if blk in seen:
                    a, b = seen[blk]
                    out.append(f"[duplicate of block at lines {a}-{b}]")
                    meta["blocks_deduplicated"] += 1
                    i = j
                    continue
                seen[blk] = (i + 1, j)
            out.extend(blk)
            i = j
            continue
        out.append(lines[i])
        i += 1
    # 3. runs de linhas idênticas
    res: list[str] = []
    k = 0
    while k < len(out):
        j = k
        while j + 1 < len(out) and out[j + 1] == out[k]:
            j += 1
        n = j - k + 1
        if n >= 3 and out[k] != "" and not _DUP.match(out[k]):
            res += [out[k], f"[previous line repeated {n - 1} more times]"]
            meta["runs_collapsed"] += 1
        else:
            res += out[k:j + 1]
        k = j + 1
    return "\n".join(res), meta


def expand(comp: str, meta: dict) -> str:
    if meta.get("json_minified"):
        return comp
    lines = comp.split("\n")
    runs: list[str] = []
    for ln in lines:
        m = _REP.match(ln)
        if m and runs:
            runs += [runs[-1]] * int(m.group(1))
        else:
            runs.append(ln)
    full: list[str] = []
    for ln in runs:
        m = _DUP.match(ln)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            full += full[a - 1:b]
        else:
            full.append(ln)
    return "\n".join(full)


def verify(original: str, comp: str, meta: dict) -> bool:
    """InformationLoss = 0: a reconstrução iguala a forma canônica (JSON: igualdade semântica do objeto)."""
    if meta.get("json_minified"):
        return json.loads(comp) == json.loads(canonical(original))
    return expand(comp, meta) == canonical(original)
