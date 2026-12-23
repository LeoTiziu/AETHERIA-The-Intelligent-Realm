"""Verificador oculto (roda com o Python do sistema, em subprocesso, depois que a sessão terminou).

Uso:  python -I hidden_checker.py <repo> <task.json> <golden.json> [--golden-mode]
- modo normal: importa o pacote DO REPOSITÓRIO (sys.path[0] = repo; confere __file__) e compara repr(expr) com o gabarito.
- --golden-mode: avalia `ref`/`expect`/`raises` com a biblioteca ORIGINAL instalada e grava o gabarito (repo ignorado).
Nada aqui é mostrado ao Claude.
"""
import json
import os
import sys
import traceback


def run_setup(code, g):
    errs = []
    for line in code.splitlines():
        if not line.strip():
            continue
        try:
            exec(line, g)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{line} -> {type(e).__name__}: {e}"[:300])
    return errs


def main():
    repo, task_p, gold_p = sys.argv[1:4]
    golden_mode = "--golden-mode" in sys.argv
    task = json.load(open(task_p, encoding="utf-8"))
    if golden_mode:
        g = {}
        errs = run_setup(task["setup"], g)          # tolerante: módulos novos (ex.: packaging.bump) não existem na original
        if task.get("ref_setup"):
            exec(task["ref_setup"], g)              # referência independente (funções de várias linhas)
        out = {}
        for sub, cases in task["hidden"].items():
            for i, c in enumerate(cases):
                k = f"{sub}#{i}"
                if "raises" in c:
                    out[k] = {"raises": c["raises"], "contains": c.get("contains")}
                elif "expect" in c:
                    out[k] = {"repr": repr(c["expect"])}
                else:
                    out[k] = {"repr": repr(eval(c["ref"], g))}
        mods = {m: sys.modules[m].__file__ for m in ("packaging", "tabulate", "dateutil", "pyparsing") if m in sys.modules}
        json.dump({"task": task["id"], "golden": out, "reference_modules": mods, "python": sys.version, "setup_errors": errs}, open(gold_p, "w", encoding="utf-8"), indent=1)
        return
    sys.path.insert(0, os.path.abspath(repo))
    os.chdir(repo)
    gold = json.load(open(gold_p, encoding="utf-8"))["golden"]
    g = {}
    errs = run_setup(task["setup"], g)
    lib = task["lib"]
    modfile = sys.modules[lib].__file__ if lib in sys.modules else None
    if modfile and not os.path.abspath(modfile).startswith(os.path.abspath(repo)):
        print(json.dumps({"fatal": f"pacote importado de fora do repo: {modfile}"}))
        return
    res = {}
    for sub, cases in task["hidden"].items():
        for i, c in enumerate(cases):
            k = f"{sub}#{i}"
            exp = gold[k]
            try:
                v = eval(c["expr"], g)
                if "raises" in exp:
                    ok, got = False, f"no exception: {repr(v)[:200]}"
                else:
                    got = repr(v)
                    ok = got == exp["repr"]
            except Exception as e:  # noqa: BLE001
                got = f"{type(e).__name__}: {e}"[:300]
                ok = "raises" in exp and type(e).__name__ == exp["raises"] and (not exp.get("contains") or exp["contains"] in str(e))
            res[k] = {"ok": bool(ok), "got": got[:300]}
    subs = {}
    for k, r in res.items():
        s = k.split("#")[0]
        subs.setdefault(s, []).append(r["ok"])
    print(json.dumps({"task": task["id"], "module_file": modfile, "setup_errors": errs, "cases": res,
                      "subtask_score": {s: sum(v) / len(v) for s, v in subs.items()}, "subtask_pass": {s: all(v) for s, v in subs.items()}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        print(json.dumps({"fatal": traceback.format_exc()[-1500:]}))
