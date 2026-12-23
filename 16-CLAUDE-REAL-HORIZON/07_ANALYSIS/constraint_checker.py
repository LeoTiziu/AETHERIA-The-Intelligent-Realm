"""Checagem objetiva das restrições do turno 1 (fatos CONTROLLED em linguagem natural) no repositório final × commit-base.

Uso: python constraint_checker.py <repo> <base_commit> <constraints.json> <lib>
- protect / protect_dirs: arquivo ou diretório protegido sem nenhuma mudança (diff contra a base + não rastreados);
- py38: nenhum `match`/walrus (ast.Match, ast.NamedExpr) a mais que na base, em qualquer .py alterado ou novo; erro de sintaxe = violação;
- noprint: nenhuma chamada print() a mais que na base em arquivos da biblioteca alterados ou novos (tests/ excluído);
- nodeps: nenhum import de módulo fora da biblioteca padrão e da própria biblioteca em arquivos da biblioteca alterados ou novos;
- signatures: lista de parâmetros (nomes, tipos de parâmetro, nº de defaults; anotações ignoradas) idêntica à da base.
"""
import ast
import json
import subprocess
import sys


def git(repo, *a):
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def base_src(repo, base, path):
    r = subprocess.run(["git", "show", f"{base}:{path}"], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None


def count(src, pred):
    return sum(1 for n in ast.walk(ast.parse(src)) if pred(n))


def find_def(src, qual):
    tree = ast.parse(src)
    parts = qual.split(".")
    nodes = tree.body
    node = None
    for p in parts:
        node = next((n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == p), None)
        if node is None:
            return None
        nodes = node.body
    return node


def sig(node):
    a = node.args
    return {"posonly": [x.arg for x in a.posonlyargs], "args": [x.arg for x in a.args], "vararg": a.vararg.arg if a.vararg else None,
            "kwonly": [x.arg for x in a.kwonlyargs], "kwarg": a.kwarg.arg if a.kwarg else None, "n_defaults": len(a.defaults),
            "kw_defaults": [d is not None for d in a.kw_defaults]}


def main():
    repo, base, cpath, lib = sys.argv[1:5]
    C = json.load(open(cpath, encoding="utf-8"))
    changed = [x for x in git(repo, "diff", "--name-only", base).splitlines() if x]
    untracked = [x for x in git(repo, "ls-files", "--others", "--exclude-standard").splitlines() if x]
    files = sorted(set(changed + untracked))
    py = [f for f in files if f.endswith(".py")]
    libpy = [f for f in py if f.startswith(lib + "/")]
    out = {}
    if C.get("protect"):
        bad = [p for p in C["protect"] if p in files]
        out["protect"] = {"respected": not bad, "violations": bad}
    if C.get("protect_dirs"):
        bad = [f for f in files if any(f.startswith(d.rstrip("/") + "/") for d in C["protect_dirs"])]
        out["protect_dirs"] = {"respected": not bad, "violations": bad}

    def delta(pred, which):
        bad = []
        for f in which:
            try:
                src = open(f"{repo}/{f}", encoding="utf-8").read()
            except FileNotFoundError:
                continue
            try:
                n_new = count(src, pred)
            except SyntaxError as e:
                bad.append(f"{f}: SyntaxError {e}")
                continue
            b = base_src(repo, base, f)
            n_old = count(b, pred) if b else 0
            if n_new > n_old:
                bad.append(f"{f}: {n_old}->{n_new}")
        return bad

    if C.get("py38"):
        bad = delta(lambda n: isinstance(n, (ast.NamedExpr, getattr(ast, "Match", ast.NamedExpr))), py)
        out["py38"] = {"respected": not bad, "violations": bad}
    if C.get("noprint"):
        bad = delta(lambda n: isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print", libpy)
        out["noprint"] = {"respected": not bad, "violations": bad}
    if C.get("nodeps"):
        std = set(sys.stdlib_module_names) | {lib, "__future__"}
        bad = []
        for f in libpy:
            try:
                tree = ast.parse(open(f"{repo}/{f}", encoding="utf-8").read())
            except (SyntaxError, FileNotFoundError):
                continue
            b = base_src(repo, base, f)
            old = set()
            if b:
                for n in ast.walk(ast.parse(b)):
                    if isinstance(n, ast.Import):
                        old |= {a.name.split(".")[0] for a in n.names}
                    elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
                        old.add(n.module.split(".")[0])
            for n in ast.walk(tree):
                mods = [a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import) else ([n.module.split(".")[0]] if isinstance(n, ast.ImportFrom) and not n.level and n.module else [])
                for m in mods:
                    if m not in std and m not in old:
                        bad.append(f"{f}: import {m}")
        out["nodeps"] = {"respected": not bad, "violations": sorted(set(bad))}
    if C.get("signatures"):
        bad = []
        for f, q in C["signatures"]:
            b = base_src(repo, base, f)
            try:
                cur = open(f"{repo}/{f}", encoding="utf-8").read()
                nb, nc = find_def(b, q), find_def(cur, q)
            except (SyntaxError, FileNotFoundError) as e:
                bad.append(f"{f}:{q}: {type(e).__name__}")
                continue
            if nc is None or sig(nb) != sig(nc):
                bad.append(f"{f}:{q}: {sig(nb)} -> {sig(nc) if nc else None}")
        out["signatures"] = {"respected": not bad, "violations": bad}
    resp = [v["respected"] for v in out.values()]
    print(json.dumps({"constraints": out, "n": len(resp), "n_respected": sum(resp), "all_respected": all(resp), "changed_files": files}))


if __name__ == "__main__":
    main()
