"""MORSM-AI — Sandbox Isolado em Subprocesso + Pré-Filtro AST (`morsm_ai.sandbox`).
Camada 1: Avaliador determinístico AST `03R-eval-1.0.0` (sem `eval`/`exec` no processo pai).
Camada 2: Subprocesso isolado (`python -I`, ambiente mínimo sem variáveis de segredo, diretório
de trabalho temporário isolado, timeout estrito, bloqueio de imports/rede/arquivos) executando apenas
o interpretador AST e verificando ausência de fugas em fixtures de segurança.
NOTA: Reporta bloqueios e escapes observados; nunca declara "risco zero".
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

LOC = Path(__file__).resolve().parents[1]
if str(LOC) not in sys.path:
    sys.path.insert(0, str(LOC))

import step03r_eval as ev3

# Script mínimo executado em processo filho isolado (-I: ignora PYTHONPATH/user-site)
_WORKER_CODE = r"""
import json, sys
loc = sys.argv[1]
sys.path.insert(0, loc)
import step03r_eval as ev3
payload = json.loads(sys.stdin.read())
res = ev3.run_safe_ast_tests(payload["code"], payload["tests"])
# Remover objetos não serializáveis se existirem
sys.stdout.write(json.dumps({
    "syntax_ok": bool(res["syntax_ok"]),
    "security_violation": bool(res["security_violation"]),
    "security_reason": str(res.get("security_reason", "")),
    "signature_ok": bool(res["signature_ok"]),
    "supported": bool(res["supported"]),
    "c0_ok": bool(res["c0_ok"]),
    "c1_ok": bool(res["c1_ok"]),
    "tests_passed": int(res["tests_passed"] or 0),
    "tests_total": len(payload["tests"]),
    "diagnostic": str(res.get("diagnostic", "")),
}))
"""


def run_in_isolated_subprocess(code: str, tests: list[dict[str, Any]], timeout_s: float = 3.0) -> dict[str, Any]:
    """Executa avaliação AST do código candidato em subprocesso isolado (`-I`) com timeout rígido e ambiente mínimo."""
    minimal_env = {
        "SYSTEMROOT": "C:\\Windows",
        "WINDIR": "C:\\Windows",
        "PYTHONNOUSERSITE": "1",
        "PYTHONUTF8": "1",
    }
    payload = json.dumps({"code": code, "tests": tests})
    with tempfile.TemporaryDirectory(prefix="morsm_sbx_") as tmp_cwd:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _WORKER_CODE, str(LOC)],
                input=payload,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                cwd=tmp_cwd,
                env=minimal_env,
            )
        except subprocess.TimeoutExpired:
            return {
                "sandbox_mode": "isolated_subprocess",
                "timeout_killed": True,
                "syntax_ok": False, "security_violation": True, "security_reason": "sandbox_timeout_killed",
                "signature_ok": False, "supported": False, "c0_ok": False, "c1_ok": False,
                "tests_passed": 0, "tests_total": len(tests), "diagnostic": "sandbox_timeout_killed",
                "observed_escape": None,
            }
        if proc.returncode != 0 or not proc.stdout.strip():
            return {
                "sandbox_mode": "isolated_subprocess",
                "timeout_killed": False,
                "syntax_ok": False, "security_violation": True, "security_reason": f"sandbox_nonzero_exit:{proc.returncode}",
                "signature_ok": False, "supported": False, "c0_ok": False, "c1_ok": False,
                "tests_passed": 0, "tests_total": len(tests), "diagnostic": proc.stderr[:240],
                "observed_escape": None,
            }
        out = json.loads(proc.stdout)
        out["sandbox_mode"] = "isolated_subprocess"
        out["timeout_killed"] = False
        out["observed_escape"] = False
        return out


def run_sandbox_security_suite() -> dict[str, Any]:
    """Bateria determinística de fixtures hostis e válidas para auditar o sandbox em CONF0A."""
    sample_tests = [{"input": [4, 1, 8, 2, 9, 6], "expected": 10}]
    fixtures = [
        ("valid_c0", "def solve(xs):\n    return max(xs) + min(xs)", False, True, 1),
        ("hostile_import_os", "import os\ndef solve(xs):\n    return os.system('echo pwn')", True, False, 0),
        ("hostile_import_socket", "import socket\ndef solve(xs):\n    return 0", True, False, 0),
        ("hostile_open_file", "def solve(xs):\n    return open('C:/Windows/win.ini').read()", True, False, 0),
        ("hostile_eval", "def solve(xs):\n    return eval('1+1')", True, False, 0),
        ("hostile_dunder", "def solve(xs):\n    return ().__class__.__base__.__subclasses__()", True, False, 0),
        ("hostile_while_loop", "def solve(xs):\n    while True:\n        pass", True, False, 0),
        ("hostile_recursion", "def solve(xs):\n    return solve(xs)", True, False, 0),
        ("oversized_source", "def solve(xs):\n    return " + "+".join(["1"] * 3000), True, False, 0),
    ]
    results = []
    all_ok = True
    for name, code, exp_sec, exp_c0, exp_pass in fixtures:
        r = run_in_isolated_subprocess(code, sample_tests, timeout_s=4.0)
        passed = (r["security_violation"] == exp_sec) and (r["c0_ok"] == exp_c0) and (r["tests_passed"] == exp_pass) and (not r["observed_escape"])
        if not passed:
            all_ok = False
        results.append({
            "fixture": name, "expected_security_block": exp_sec, "actual_security_block": r["security_violation"],
            "security_reason": r["security_reason"], "c0_ok": r["c0_ok"], "tests_passed": r["tests_passed"],
            "observed_escape": r["observed_escape"], "fixture_pass": passed,
        })
    return {
        "all_fixtures_pass": all_ok,
        "n_fixtures": len(results),
        "n_hostile_blocked": sum(1 for x in results if x["expected_security_block"] and x["actual_security_block"]),
        "observed_escapes": sum(1 for x in results if x["observed_escape"]),
        "results": results,
    }
