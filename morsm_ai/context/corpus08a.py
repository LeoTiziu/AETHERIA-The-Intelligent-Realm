"""Gerador do corpus de contexto longo do 08A (determinístico, sem LLM; independente do 07).

Cada caso: contexto (arquétipo, tamanho-alvo), pergunta pública, respostas aceitas, fatos necessários e distratores.
Fatos são verificáveis em qualquer forma do contexto por `fact_present`: {"re": padrão} (tolerante a espaço em branco)
ou {"scoped": [âncora, alvo, parada]} (alvo dentro da unidade que começa na âncora).
"""
from __future__ import annotations

import json
import random
import re
from typing import Callable

CORPUS_VERSION = "morsm_ai.context.corpus08a-1.0.0"
ARCHETYPES = ("logs", "json_tool", "test_output", "code", "git_diff", "documentation", "conversation", "mixed")
KIND = {"logs": "log", "json_tool": "json", "test_output": "test_output", "code": "source_code", "git_diff": "git_diff", "documentation": "documentation",
        "conversation": "conversation_history", "mixed": "mixed"}
WORDS = ("alpha beta gamma delta orion vega lyra nova atlas helix quartz ember cobalt maple cedar river stone falcon raven tiger lotus"
         " harbor summit canyon prairie glacier meadow comet nebula pulsar quasar").split()
SVCS = ("payments", "orders", "auth", "search", "billing", "catalog", "shipping", "notify")
TEAMS = [f"team-{w}" for w in WORDS[:14]]
REGIONS = ("us-east", "us-west", "eu-west", "eu-central", "ap-south", "sa-east")


def ws(s: str) -> str:
    """Escapa e torna tolerante a espaço em branco entre tokens JSON/código."""
    return r"\s*".join(re.escape(p) for p in re.split(r"\s+", s.strip()))


def fact_present(text: str, f: dict) -> bool:
    if "re" in f:
        return re.search(f["re"], text, re.M) is not None
    anchor, target, stop = f["scoped"]
    for m in re.finditer(anchor, text, re.M):
        seg = text[m.end():]
        s = re.search(stop, seg, re.M)
        if re.search(target, seg[: s.start()] if s else seg, re.M):
            return True
    return False


class Sized:
    """Acumula linhas até o alvo de tokens."""

    def __init__(self, tl: Callable[[str], int], target: int):
        self.tl, self.target, self.lines, self.tokens = tl, target, [], 0

    def add(self, line: str) -> None:
        self.lines.append(line)
        self.tokens += self.tl(line) + 1

    def full(self, reserve: int = 0) -> bool:
        return self.tokens >= self.target - reserve


def hx(r: random.Random, n: int = 6) -> str:
    return "".join(r.choice("0123456789abcdef") for _ in range(n))


def insert_sorted(base: list[str], specials: list[str], r: random.Random, lo: float = 0.05, hi: float = 0.95) -> list[int]:
    """Insere `specials` em posições crescentes aleatórias; retorna os índices finais."""
    n = len(base)
    pos = sorted(r.randint(int(lo * n), max(int(lo * n), int(hi * n))) for _ in specials)
    out, k, idx = [], 0, []
    for i in range(n + 1):
        while k < len(pos) and pos[k] == i:
            idx.append(len(out))
            out.append(specials[k])
            k += 1
        if i < n:
            out.append(base[i])
    base[:] = out
    return idx


# ---------------------------------------------------------------------------------------------------------------- LOGS
def gen_logs(r: random.Random, target: int, diff: str, tl) -> dict:
    t = [0]

    def ts() -> str:
        t[0] += r.randint(5, 900)
        s, ms = divmod(t[0], 1000)
        return f"2026-11-14 {8 + s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}.{ms:03d}"

    codes = r.sample(range(100, 999), 12)
    tgt = codes[0]
    specials, ans, needed = [], None, []
    if diff == "easy":
        rid = f"req-{hx(r)}"
        specials = [("ERROR", f"[svc-{r.choice(SVCS)}] request {rid} failed code=E{tgt} user=u{r.randint(10000, 99999)}")]
        specials += [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{c} user=u{r.randint(10000, 99999)}") for c in codes[1:r.randint(4, 7)]]
        r.shuffle(specials)
        q, ans, needed = f"What is the request id of the request that failed with code E{tgt}?", [rid], [{"re": re.escape(f"request {rid} failed code=E{tgt}")}]
    elif diff == "medium":
        ver = f"v{r.randint(2, 9)}.{r.randint(0, 20)}.{r.randint(0, 9)}"
        before = [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{c} user=u{r.randint(10000, 99999)}") for c in codes[1:4]]
        uid = f"u{r.randint(10000, 99999)}"
        after = [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{codes[4]} user={uid}")]
        after += [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{c} user=u{r.randint(10000, 99999)}") for c in codes[5:8]]
        specials = before + [("INFO", f"[deployer] deployment started version={ver}")] + after
        q = f"Which user id appears in the first ERROR line logged after the deployment of version {ver} started?"
        ans, needed = [uid], [{"re": re.escape(f"deployment started version={ver}")}, {"re": re.escape(f"code=E{codes[4]} user={uid}")}]
    else:
        k = r.randint(3, 7)
        specials = [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{tgt} user=u{r.randint(10000, 99999)}") for _ in range(k)]
        specials += [("ERROR", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} failed code=E{c} user=u{r.randint(10000, 99999)}") for c in r.choices(codes[1:6], k=r.randint(3, 7))]
        r.shuffle(specials)
        q, ans = f"How many ERROR lines have code E{tgt}?", [str(k)]
        needed = [{"re": re.escape(s[1])} for s in specials if f"code=E{tgt} " in s[1]]
    S = Sized(tl, target)
    body: list[tuple[str, str]] = []
    reserve = sum(tl(s[1]) + 30 for s in specials)
    while not S.full(reserve):
        u = r.random()
        if u < 0.55:
            e = ("INFO", f"[svc-{r.choice(SVCS)}] request req-{hx(r)} completed status=200 in {r.randint(3, 900)}ms user=u{r.randint(10000, 99999)}")
        elif u < 0.75:
            e = ("DEBUG", f"[cache] lookup key={r.choice(WORDS)}:{r.randint(1, 9999)} hit={r.choice(['true', 'false'])}")
        elif u < 0.85:
            e = ("INFO", f"[health] check {r.choice(SVCS)} ok latency={r.randint(1, 80)}ms")
        elif u < 0.93:
            e = ("WARN", f"[db] slow query table={r.choice(WORDS)} duration={r.randint(300, 4000)}ms")
        else:
            n = r.randint(3, 8)
            for _ in range(n):
                body.append(("", "DEBUG [cache] no changes detected"))
                S.add("DEBUG [cache] no changes detected")
            continue
        body.append(e)
        S.add(f"2026-11-14 08:00:00.000 {e[0]:5s} {e[1]}")
    lines = [("", "x")] * 0 + body
    idx = insert_sorted(lines, specials, r)
    text = "\n".join(f"{ts()} {lv:5s} {msg}" if lv else msg for lv, msg in lines)
    return {"context": text, "question": q, "answers": ans, "needed": needed, "n_specials": len(specials)}


# ---------------------------------------------------------------------------------------------------------------- JSON
def _record(r: random.Random, i: int, **over) -> dict:
    d = {"id": f"item-{i:05d}", "name": f"{r.choice(WORDS)}-{r.choice(WORDS)}", "status": r.choices(["ok", "pending", "failed"], [0.8, 0.12, 0.08])[0],
         "owner": r.choice(TEAMS), "region": r.choice(REGIONS), "priority": r.randint(1, 50), "tags": r.sample(WORDS, r.randint(1, 3)),
         "updated": f"2026-11-{r.randint(1, 28):02d}T{r.randint(0, 23):02d}:{r.randint(0, 59):02d}:00Z"}
    d.update(over)
    return d


def _rec_re(d: dict, upto: str) -> str:
    keys = list(d)
    parts = []
    for k in keys[: keys.index(upto) + 1]:
        v = d[k]
        parts.append(f'"{k}"\\s*:\\s*' + (f'"{re.escape(v)}"' if isinstance(v, str) else re.escape(json.dumps(v))))
    return r"\s*,\s*".join(parts)


def gen_json(r: random.Random, target: int, diff: str, tl) -> dict:
    ids = r.sample(range(1, 99999), 4000)
    recs: list[dict] = []
    probe = json.dumps(_record(r, 1), indent=2)
    per = tl(probe) + 2
    n = max(8, (target - 60) // per)
    for i in range(n):
        recs.append(_record(r, ids[i]))
    for d in recs:   # as condições-alvo só existem onde o gerador as coloca
        if d["status"] == "failed" or (d["status"] == "pending" and d["region"] == "eu-west"):
            d["status"] = "ok"
    if diff == "easy":
        j = r.randrange(2, n)
        recs[j]["status"] = "ok"
        q, ans, needed = f"What is the owner of the item with id {recs[j]['id']}?", [recs[j]["owner"]], [{"re": _rec_re(recs[j], "owner")}]
    elif diff == "medium":
        js = r.sample(range(2, n), r.randint(3, 6))
        pr = r.sample(range(1, 50), len(js))
        for j, p in zip(js, pr):
            recs[j]["status"], recs[j]["priority"] = "failed", p
        top = js[pr.index(max(pr))]
        q = 'Among the items with status "failed", which one has the highest priority? Answer with its id.'
        ans, needed = [recs[top]["id"]], [{"re": _rec_re(recs[j], "priority")} for j in js]
    else:
        k = r.randint(2, 6)
        js = r.sample(range(2, n), k + 4)
        for j in js[:k]:
            recs[j]["status"], recs[j]["region"] = "pending", "eu-west"
        for j in js[k:]:
            recs[j]["status"], recs[j]["region"] = "pending", r.choice([x for x in REGIONS if x != "eu-west"])
        q, ans = 'How many items have status "pending" and region "eu-west"?', [str(k)]
        needed = [{"re": _rec_re(recs[j], "region")} for j in js[:k]]
    obj = {"source": "inventory-service", "generated": "2026-11-14T09:00:00Z", "meta": {"count": n, "page": 1, "schema": "inventory.v3"}, "items": recs}
    return {"context": json.dumps(obj, indent=2), "question": q, "answers": ans, "needed": needed, "n_specials": len(needed)}


# ---------------------------------------------------------------------------------------------------------------- TEST OUTPUT
def gen_tests(r: random.Random, target: int, diff: str, tl) -> dict:
    mods = [f"{a}_{b}" for a, b in zip(r.sample(WORDS, 12), r.sample(WORDS, 12))]
    fns = [f"test_{a}_{b}_{i}" for i, (a, b) in enumerate(zip(r.choices(WORDS, k=4000), r.choices(WORDS, k=4000)))]
    nf = {"easy": 1, "medium": r.randint(2, 3), "hard": r.randint(3, 4)}[diff]
    n0 = max(20, min(300, target // 40))
    fail_fns = r.sample(fns[:n0], nf)
    exc = ["AssertionError"] * nf if diff != "hard" else ["KeyError"] + r.sample(["AssertionError", "ValueError", "TypeError", "IndexError"], nf - 1)
    key = f"{r.choice(WORDS)}_{r.choice(WORDS)}_id"
    fails = []
    for f, e in zip(fail_fns, exc):
        src, ln = f"src/{r.choice(WORDS)}/{r.choice(WORDS)}.py", r.randint(20, 400)
        msg = {"AssertionError": f"assert {r.randint(1, 99)} == {r.randint(100, 199)}", "KeyError": f"'{key}'", "ValueError": "invalid literal for int() with base 10: 'x'",
               "TypeError": "unsupported operand type(s) for +: 'int' and 'str'", "IndexError": "list index out of range"}[e]
        fails.append({"fn": f, "mod": r.choice(mods), "src": src, "ln": ln, "exc": e, "msg": msg, "func": f"{r.choice(WORDS)}_{r.choice(WORDS)}"})
    S = Sized(tl, target)
    head = ["============================= test session starts ==============================", "platform linux -- Python 3.11.6, pytest-7.4.3, pluggy-1.3.0",
            "rootdir: /work/service", "plugins: cov-4.1.0, xdist-3.5.0"]
    tail_blocks = []
    for fl in fails:
        tail_blocks += [f"{'_' * 30} {fl['fn']} {'_' * 30}", "", f"    def {fl['fn']}():", f">       result = {fl['func']}(payload)", "",
                        f"tests/test_{fl['mod']}.py:{r.randint(10, 300)}: ", "_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _", "",
                        f"    def {fl['func']}(payload):", "        data = load(payload)", ">       return transform(data)", f"E       {fl['exc']}: {fl['msg']}", "",
                        f"{fl['src']}:{fl['ln']}: {fl['exc']}"]
    summary = ["=========================== short test summary info ============================"] + [
        f"FAILED tests/test_{fl['mod']}.py::{fl['fn']} - {fl['exc']}: {fl['msg']}" for fl in fails]
    reserve = sum(tl(x) + 1 for x in tail_blocks + summary + head) + 60
    body, i, fset = [], n0, {f["fn"] for f in fails}
    for f in fns[:n0]:
        if f not in fset:
            body.append(f"tests/test_{r.choice(mods)}.py::{f} PASSED")
    for x in body:
        S.add(x)
    while not S.full(reserve):
        u = r.random()
        if u < 0.8:
            x = f"tests/test_{r.choice(mods)}.py::{fns[i]} " + r.choices(["PASSED", "SKIPPED (requires gpu)"], [0.95, 0.05])[0]
            i += 1
            body.append(x)
            S.add(x)
        else:
            blk = ["----------------------------- Captured log call -------------------------------", "INFO     app.db:db.py:41 connection opened",
                   "INFO     app.db:db.py:41 connection opened", "INFO     app.db:db.py:41 connection opened", "DEBUG    app.cache:cache.py:88 warmup complete"]
            body += blk
            for x in blk:
                S.add(x)
    n_pass = sum(" PASSED" in x for x in body)
    pos = sorted(r.sample(range(len(body)), nf))
    for k, (p, fl) in enumerate(zip(pos, fails)):   # linha FAILED no lugar de execução
        body.insert(p + k, f"tests/test_{fl['mod']}.py::{fl['fn']} FAILED")
    lines = head + [f"collected {n_pass + nf} items", ""] + body + ["", "=================================== FAILURES ===================================" ] + tail_blocks + summary + [
        f"=========== {nf} failed, {n_pass} passed in {r.randint(10, 200)}.{r.randint(10, 99)}s ==========="]
    if diff == "easy":
        q, ans = "Which test function failed? Answer with the function name only.", [fails[0]["fn"]]
        needed = [{"re": re.escape(f"::{fails[0]['fn']} FAILED")}]
    elif diff == "medium":
        fl = fails[r.randrange(nf)]
        q = f"For the failing test {fl['fn']}, which source file and line raised the exception (the deepest frame)? Answer as path:line."
        ans = [f"{fl['src']}:{fl['ln']}"]
        needed = [{"scoped": [re.escape(f" {fl['fn']} _"), re.escape(f"{fl['src']}:{fl['ln']}:"), r"^_{10,} test_"]}]
    else:
        q, ans = "One failing test raised a KeyError. Which key was missing? Answer with the key only.", [key, f"'{key}'"]
        needed = [{"re": re.escape(f"KeyError: '{key}'")}]
    return {"context": "\n".join(lines), "question": q, "answers": ans, "needed": needed, "n_specials": nf}


# ---------------------------------------------------------------------------------------------------------------- CODE
def gen_code(r: random.Random, target: int, diff: str, tl) -> dict:
    names = [f"{r.choice(WORDS)}_{r.choice(WORDS)}{i}" for i in range(3000)]
    consts = [f"{a.upper()}_{b.upper()}_LIMIT" for a, b in zip(r.sample(WORDS, 16), r.sample(WORDS, 16))]
    cvals = r.sample(range(10, 9999), len(consts))
    head = ['"""Service helpers for the ingestion pipeline (generated module)."""', "from __future__ import annotations", "", "import json", "import logging",
            "import time", "from dataclasses import dataclass", "", "log = logging.getLogger(__name__)", ""] + [f"{c} = {v}" for c, v in zip(consts, cvals)] + [""]
    S = Sized(tl, target)
    for x in head:
        S.add(x)
    funcs, k = [], 0
    tgt_name, ans, needed = None, None, []
    empties = r.sample(range(-50, 500), 400)
    while not S.full(80):
        nm = names[k]
        kind = r.choice(["process", "compute", "fetch", "build"])
        if kind == "process":
            val = f"_validate_{r.choice(WORDS)}_{k}"
            body = [f"def process_{nm}(payload: dict, timeout: int = {r.randint(5, 120)}) -> dict:", f'    """Process a {nm} payload."""', f"    payload = {val}(payload)",
                    "    out = {}", "    for key, value in payload.items():", "        out[key] = value", "    log.debug('processed %s', len(out))", "    return out", "", ""]
            funcs.append(("process", nm, val))
        elif kind == "compute":
            ev = empties[k % 400]
            body = [f"def compute_{nm}(items: list[int]) -> int:", f'    """Compute the {nm} score."""', "    if not items:", f"        return {ev}",
                    "    total = 0", "    for x in items:", f"        total += x * {r.randint(2, 9)}", "    return total", "", ""]
            funcs.append(("compute", nm, ev))
        else:
            body = [f"def {kind}_{nm}(source: str, retries: int = {r.randint(1, 9)}) -> list:", f'    """{kind.title()} {nm} records."""', "    rows = []",
                    "    for attempt in range(retries):", "        rows.extend(json.loads(source))", "        if rows:", "            break", "        time.sleep(0.1)",
                    "    return rows", "", ""]
            funcs.append((kind, nm, None))
        for x in body:
            head.append(x)
            S.add(x)
        k += 1
    if diff == "easy":
        j = r.randrange(len(consts))
        q, ans, needed = f"What is the value of the constant {consts[j]}?", [str(cvals[j])], [{"re": rf"^{consts[j]} = {cvals[j]}$"}]
    elif diff == "medium":
        cand = [f for f in funcs if f[0] == "process"]
        f = cand[r.randrange(len(cand))]
        q = f"Which helper function does `process_{f[1]}` call to validate its payload? Answer with the function name only."
        ans, needed = [f[2]], [{"scoped": [re.escape(f"def process_{f[1]}("), re.escape(f"{f[2]}(payload)"), r"^def "]}]
    else:
        cand = [f for f in funcs if f[0] == "compute"]
        f = cand[r.randrange(len(cand))]
        q = f"What value does `compute_{f[1]}` return when `items` is empty? Answer with the literal value."
        ans, needed = [str(f[2])], [{"scoped": [re.escape(f"def compute_{f[1]}("), rf"return {re.escape(str(f[2]))}$", r"^def "]}]
    return {"context": "\n".join(head).rstrip() + "\n", "question": q, "answers": ans, "needed": needed, "n_specials": 1}


# ---------------------------------------------------------------------------------------------------------------- GIT DIFF
def gen_diff(r: random.Random, target: int, diff: str, tl) -> dict:
    S = Sized(tl, target)
    paths = list(dict.fromkeys(f"src/{a}/{b}_{i}.py" for i, (a, b) in enumerate(zip(r.choices(WORDS, k=400), r.choices(WORDS, k=400)))))
    old_fn, new_fn = f"{r.choice(WORDS)}_{r.choice(WORDS)}_handler", f"{r.choice(WORDS)}_{r.choice(WORDS)}_processor"
    key = f"{r.choice(WORDS)}_workers"
    new_val, mr_new = r.randint(2, 64), r.randint(4, 12)
    files = []
    while not S.full(60):
        p = paths[len(files)]
        h = [f"diff --git a/{p} b/{p}", f"index {hx(r, 7)}..{hx(r, 7)} 100644", f"--- a/{p}", f"+++ b/{p}"]
        for _ in range(r.randint(1, 3)):
            a = r.randint(1, 400)
            ctx = [f" {r.choice(['    ', '        '])}{r.choice(WORDS)} = {r.choice(WORDS)}_{r.choice(WORDS)}({r.randint(0, 99)})" for _ in range(r.randint(4, 9))]
            ch = [f"-    {r.choice(WORDS)}_{r.choice(WORDS)} = {r.randint(0, 99)}", f"+    {r.choice(WORDS)}_{r.choice(WORDS)} = {r.randint(0, 99)}"]
            h += [f"@@ -{a},{len(ctx) + 1} +{a},{len(ctx) + 1} @@ def {r.choice(WORDS)}_{r.choice(WORDS)}():"] + ctx[:len(ctx) // 2] + ch + ctx[len(ctx) // 2:]
        for x in h:
            S.add(x)
        files.append((p, h))
    j = r.randrange(len(files))
    j2 = (j + max(1, len(files) // 3)) % len(files)
    p = files[j][0]
    if diff == "easy":
        files[j][1].extend(["@@ -1,4 +1,4 @@", " import os", f"-MAX_RETRIES = {mr_new - 1}", f"+MAX_RETRIES = {mr_new}", " TIMEOUT = 30"])
        q, ans = "Which file changes the value of `MAX_RETRIES`? Answer with the file path.", [p]
        needed = [{"scoped": [re.escape(f"diff --git a/{p} "), re.escape(f"+MAX_RETRIES = {mr_new}"), r"^diff --git"]}]
    elif diff == "medium":
        files[j][1].extend([f"@@ -10,4 +10,4 @@ settings = {{", f'     "{key}_timeout": 30,', f'-    "{key}": {new_val + 3},', f'+    "{key}": {new_val},', '     "debug": False,'])
        if j2 != j:
            files[j2][1].extend([f"@@ -10,3 +10,3 @@", f'-    "{key}": {new_val + 7},', f'+    "{key}": {new_val + 11},', '     "debug": False,'])
        q, ans = f"In this diff, what is the new value of `{key}` in `{p}`?", [str(new_val)]
        needed = [{"scoped": [re.escape(f"diff --git a/{p} "), re.escape(f'+    "{key}": {new_val},'), r"^diff --git"]}]
    else:
        files[j][1].extend(["@@ -40,3 +40,3 @@", f"-def {old_fn}(event):", f"+def {new_fn}(event):", "     return dispatch(event)"])
        if j2 != j:
            files[j2][1].extend(["@@ -12,3 +12,3 @@", f"-def {r.choice(WORDS)}_legacy(event):", f"+def {r.choice(WORDS)}_current(event):", "     return route(event)"])
        q, ans = f"Which function was renamed to `{new_fn}` in this diff? Answer with the old function name.", [old_fn]
        needed = [{"re": re.escape(f"-def {old_fn}(event):") + r"\s*\n\s*" + re.escape(f"+def {new_fn}(event):")}]
    return {"context": "\n".join(x for _, h in files for x in h), "question": q, "answers": ans, "needed": needed, "n_specials": 1}


# ---------------------------------------------------------------------------------------------------------------- DOCUMENTATION
def gen_docs(r: random.Random, target: int, diff: str, tl) -> dict:
    S = Sized(tl, target)
    comps = ["upload service", "gateway", "scheduler", "audit service", "reporting module", "export job", "notification hub", "session manager"]
    reqs = r.sample(range(100, 999), 300)
    note = ["> Note: requirements in this section are normative.", "> Changes require approval by the architecture board.", "> See the glossary for term definitions."]
    lines = [f"# Platform Service Specification v{r.randint(2, 6)}.{r.randint(0, 9)}", ""]
    for x in lines:
        S.add(x)
    sec, ri = 1, 0
    tgt_req, sup_old, sup_new = reqs[0], reqs[1], reqs[2]
    size_mb, ret_days = r.randint(5, 500), r.randint(7, 400)
    placed = False
    special_sec = r.randint(2, max(2, target // 250))
    while not S.full(40) or not placed:
        blk = [f"## {sec}. {r.choice(WORDS).title()} {r.choice(['Handling', 'Policies', 'Limits', 'Operations', 'Interfaces'])}", ""]
        for _ in range(r.randint(3, 6)):
            blk.append(" ".join(r.choices(WORDS, k=r.randint(12, 22))).capitalize() + ".")
        for _ in range(r.randint(2, 4)):
            ri += 1
            rq = reqs[3 + ri % 290]
            blk.append(f"- **REQ-{rq}**: The {r.choice(comps)} MUST {r.choice(['log', 'reject', 'retry', 'encrypt', 'validate'])} "
                       f"{r.choice(['requests', 'payloads', 'sessions', 'events'])} {r.choice(['within', 'above', 'after'])} {r.randint(1, 500)} {r.choice(['ms', 'MB', 'seconds'])}.")
        if sec == special_sec:
            if diff == "easy":
                blk.append(f"- **REQ-{tgt_req}**: The upload service MUST reject files larger than {size_mb} MB.")
                blk.append(f"- **REQ-{reqs[290]}**: The export job MUST reject files larger than {size_mb + r.randint(5, 50)} MB.")
            elif diff == "medium":
                blk.append(f"- **REQ-{sup_new}**: The gateway MUST enforce mutual TLS for internal calls. This requirement supersedes REQ-{sup_old}.")
                blk.append(f"- **REQ-{reqs[291]}**: The scheduler MUST pause jobs during maintenance. This requirement supersedes REQ-{reqs[292]}.")
            else:
                blk.append(f"The default retention period for audit logs is {ret_days} days, after which entries are archived.")
                blk.append(f"The default retention period for access logs is {ret_days + r.randint(3, 90)} days.")
            placed = True
        blk += [""] + note + [""]
        for x in blk:
            lines.append(x)
            S.add(x)
        sec += 1
    if diff == "easy":
        q, ans, needed = f"According to REQ-{tgt_req}, what is the maximum upload file size in MB?", [str(size_mb), f"{size_mb} MB"], [{"re": re.escape(f"REQ-{tgt_req}**: The upload service MUST reject files larger than {size_mb} MB")}]
    elif diff == "medium":
        q, ans, needed = f"Which requirement supersedes REQ-{sup_old}? Answer with the requirement id.", [f"REQ-{sup_new}"], [{"re": re.escape(f"REQ-{sup_new}**") + r".*supersedes " + re.escape(f"REQ-{sup_old}.")}]
    else:
        q, ans, needed = "What is the default retention period for audit logs, in days?", [str(ret_days), f"{ret_days} days"], [{"re": re.escape(f"retention period for audit logs is {ret_days} days")}]
    return {"context": "\n".join(lines).rstrip(), "question": q, "answers": ans, "needed": needed, "n_specials": 1}


# ---------------------------------------------------------------------------------------------------------------- CONVERSATION
def gen_conv(r: random.Random, target: int, diff: str, tl) -> dict:
    S = Sized(tl, target)
    dbs = ["PostgreSQL", "MySQL", "SQLite", "MariaDB", "CockroachDB", "MongoDB"]
    db = r.choice(dbs[:3])
    p1, p2, pprod = r.sample(range(3000, 9900), 3)
    flag, flag2 = f"enable_{r.choice(WORDS)}_cache", f"enable_{r.choice(WORDS)}_tracing"
    paste = ["Traceback (most recent call last):", '  File "app/main.py", line 42, in <module>', "    run()", "ConnectionRefusedError: [Errno 111] Connection refused"]
    filler_q = ["Can you explain how the {w} module works?", "Why is the {w} step slow on my machine?", "How should I structure the {w} folder?", "Is it safe to remove {w}?"]
    turns: list[list[str]] = []
    special_at = None
    while not S.full(120):
        w = r.choice(WORDS)
        t = [f"User: {r.choice(filler_q).format(w=w)}"]
        a = [f"Assistant: Good question about {w}."] + [" ".join(r.choices(WORDS, k=r.randint(10, 20))).capitalize() + "." for _ in range(r.randint(2, 5))]
        if r.random() < 0.15:
            t += ["I get this error again:", ""] + paste + [""]
        turns += [t, a]
        for x in t + a:
            S.add(x)
    n = len(turns)
    i1 = r.randrange(2, max(3, n // 2)) // 2 * 2
    if diff == "easy":
        turns.insert(max(0, i1 - 2), [f"Assistant: For the database you could consider {dbs[3]} or {dbs[4]}, or something document-based like {dbs[5]}."])
        turns.insert(i1, [f"User: Let's go with {db} for the database."])
        q, ans, needed = "Which database engine did the user decide to use for the project?", [db], [{"re": re.escape(f"Let's go with {db} for the database.")}]
    elif diff == "medium":
        i2 = r.randrange(max(i1 + 2, n // 2), n - 2) // 2 * 2
        turns.insert(i2, [f"User: Change of plans: switch staging to port {p2}. Production stays on port {pprod}."])
        turns.insert(i1, [f"User: Let's use port {p1} for the staging server and port {pprod} for production."])
        q, ans, needed = "What port did the user finally choose for the staging server?", [str(p2)], [{"re": re.escape(f"switch staging to port {p2}.")}]
    else:
        i2 = r.randrange(max(i1 + 2, n // 2), n - 2) // 2 * 2
        turns.insert(i2, [f"Assistant: For observability, you can turn on the feature flag `{flag2}` in the config."])
        turns.insert(i1, [f"Assistant: For caching, I suggest enabling the feature flag `{flag}` and setting a short TTL."])
        q = "In the assistant's first suggestion about caching, which feature flag was proposed? Answer with the flag name."
        ans, needed = [flag, f"`{flag}`"], [{"re": re.escape(f"For caching, I suggest enabling the feature flag `{flag}`")}]
    return {"context": "\n".join(x for t in turns for x in t), "question": q, "answers": ans, "needed": needed, "n_specials": 1}


# ---------------------------------------------------------------------------------------------------------------- MIXED
def gen_mixed(r: random.Random, target: int, diff: str, tl) -> dict:
    parts = [("service.log", gen_logs), ("api_response.json", gen_json), ("changes.diff", gen_diff), ("notes.md", gen_docs)]
    tgt = {"easy": 0, "medium": 1, "hard": 3}[diff]
    sub_diff = {"easy": "easy", "medium": "easy", "hard": "hard"}[diff]
    out, res = [], None
    for k, (name, g) in enumerate(parts):
        d = g(r, target // 4, sub_diff if k == tgt else r.choice(["easy", "medium"]), tl)
        out += [f"=== {name} ===", d["context"], ""]
        if k == tgt:
            res = d
    return {"context": "\n".join(out).rstrip(), "question": f"In the file {parts[tgt][0]}: " + res["question"], "answers": res["answers"], "needed": res["needed"],
            "n_specials": res["n_specials"], "target_block": parts[tgt][0]}


GEN = {"logs": gen_logs, "json_tool": gen_json, "test_output": gen_tests, "code": gen_code, "git_diff": gen_diff, "documentation": gen_docs,
       "conversation": gen_conv, "mixed": gen_mixed}


def normalize_answer(s: str) -> str:
    s = s.strip().strip("`'\"").strip().rstrip(".").strip().strip("`'\"")
    return s.lower()


def extract_answer(response: str) -> str | None:
    m = re.search(r"ANSWER\s*:\s*(.+)", response)
    return m.group(1).strip().splitlines()[0] if m else None


def score(response: str, answers: list[str]) -> dict:
    a = extract_answer(response)
    ok = a is not None and normalize_answer(a) in {normalize_answer(x) for x in answers}
    return {"extracted": a, "format_ok": a is not None, "Y": int(ok)}
