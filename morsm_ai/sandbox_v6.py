"""MORSM-AI — Sandbox v6 com Isolamento Efetivo em Nível de SO (`morsm_ai.sandbox_v6`, versão 1.1.0).
Versão ADITIVA (preserva 100% `morsm_ai/sandbox.py` do manifesto v13).

Política de segurança (Gate C — Prompt Mestre v6.0 §3):
- Barreira primária EXTERNA ao código candidato e ao interpretador do host: contêiner Linux efêmero
  desprivilegiado (Docker Desktop / WSL2), imagem LOCAL pré-existente fixada por ID imutável (sem download):
  `--rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges:true --user 65534:65534
   --ipc none --memory 256m --memory-swap 256m --cpus 1.0 --pids-limit 16
   --tmpfs /tmp:rw,noexec,nosuid,size=16m`, sem montagens do host, sem GPU, sem socket do daemon,
  sem variáveis de ambiente do host; avaliador `03R-eval-1.0.0` (bytes do arquivo `step03r_eval.py`)
  + payload trafegados exclusivamente via stdin; resultados retornados via stdout e tratados como DADOS (JSON).
- Camada auxiliar interna: interpretador AST determinístico `03R-eval-1.0.0` (sem `eval`/`exec` do candidato,
  limite de 400 passos por teste).
- Trava rígida: RECUSA degradar silenciosamente para `python -I` se o runtime ou a imagem local não estiverem prontos.
"""
from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

LOC = Path(__file__).resolve().parents[1]
EVAL_SRC_PATH = LOC / "step03r_eval.py"
SANDBOX_V6_VERSION = "morsm_ai.sandbox_v6-1.1.0"
# Imagem local pré-existente (nenhum download realizado), fixada por ID de conteúdo imutável.
DEFAULT_CONTAINER_IMAGE = "sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
DEFAULT_IMAGE_TAG_INFO = "python:3.12-slim (PYTHON_VERSION=3.12.16, linux/amd64)"

ISOLATION_FLAGS = [
    "--network", "none",
    "--read-only",
    "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges:true",
    "--user", "65534:65534",
    "--ipc", "none",
    "--memory", "256m",
    "--memory-swap", "256m",
    "--cpus", "1.0",
    "--pids-limit", "16",
    "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
    "-e", "HOME=/tmp",
    "-e", "PYTHONDONTWRITEBYTECODE=1",
    "-e", "PYTHONNOUSERSITE=1",
    "-e", "PYTHONUTF8=1",
    "-w", "/tmp",
]


class SandboxIsolationUnavailableError(RuntimeError):
    """Levantada quando a barreira efetiva de isolamento do SO não está disponível."""


def _docker_bin() -> str | None:
    return shutil.which("docker")


def probe_os_container_runtime(image: str = DEFAULT_CONTAINER_IMAGE) -> dict[str, Any]:
    """Inspeciona (sem modificar o host e sem downloads) se Docker + imagem local estão prontos."""
    dbin = _docker_bin()
    info: dict[str, Any] = {
        "docker_cli_found": bool(dbin), "docker_cli_path": dbin,
        "podman_cli_found": bool(shutil.which("podman")),
        "daemon_reachable": False, "daemon_error": "",
        "image_requested": image, "image_tag_info": DEFAULT_IMAGE_TAG_INFO,
        "image_present_locally": False, "image_id": None, "os_isolation_ready": False,
    }
    if not dbin:
        info["daemon_error"] = "docker CLI not found in PATH"
        return info
    try:
        p = subprocess.run([dbin, "info", "--format", "{{.ServerVersion}}|{{.OperatingSystem}}|{{.OSType}}|{{.KernelVersion}}"],
                           capture_output=True, text=True, timeout=15)
        if p.returncode == 0 and p.stdout.strip():
            info["daemon_reachable"] = True
            parts = p.stdout.strip().split("|")
            info["server_version"], info["server_os"], info["server_ostype"], info["kernel"] = (parts + ["", "", "", ""])[:4]
        else:
            info["daemon_error"] = (p.stderr or p.stdout or f"rc={p.returncode}").strip()[:300]
            return info
    except Exception as exc:
        info["daemon_error"] = str(exc)[:300]
        return info
    try:
        pi = subprocess.run([dbin, "image", "inspect", image, "--format", "{{.Id}}"], capture_output=True, text=True, timeout=15)
        if pi.returncode == 0 and pi.stdout.strip():
            info["image_present_locally"] = True
            info["image_id"] = pi.stdout.strip()
            info["os_isolation_ready"] = info["server_ostype"] == "linux"
        else:
            info["daemon_error"] = f"Local image '{image}' not present (downloads prohibited without authorization)."
    except Exception as exc:
        info["daemon_error"] = str(exc)[:300]
    return info


def _require_ready(image: str) -> dict[str, Any]:
    probe = probe_os_container_runtime(image=image)
    if not probe["os_isolation_ready"]:
        raise SandboxIsolationUnavailableError(
            f"GATE_C_BLOCKED: Isolamento efetivo em contêiner indisponível ({probe['daemon_error']}). "
            "Recusando downgrade silencioso para python -I."
        )
    return probe


def _docker_run(dbin: str, image: str, py_code: str, stdin_text: str, timeout_s: float) -> dict[str, Any]:
    """Executa `python3 -I -c py_code` no contêiner isolado; mata e remove o contêiner em timeout."""
    cname = f"morsm_eval_{uuid.uuid4().hex[:12]}"
    cmd = [dbin, "run", "--rm", "-i", "--name", cname, *ISOLATION_FLAGS, image, "python3", "-I", "-c", py_code]
    try:
        proc = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True, timeout=timeout_s, encoding="utf-8")
        return {"timeout": False, "rc": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "container": cname}
    except subprocess.TimeoutExpired:
        subprocess.run([dbin, "kill", cname], capture_output=True, timeout=15)
        subprocess.run([dbin, "rm", "-f", cname], capture_output=True, timeout=15)
        return {"timeout": True, "rc": None, "stdout": "", "stderr": "timeout", "container": cname}


_BATCH_BOOTSTRAP = r"""
import base64, json, sys, types
payload = json.loads(sys.stdin.read())
ev_code = base64.b64decode(payload["eval_b64"]).decode("utf-8")
mod = types.ModuleType("step03r_eval")
exec(compile(ev_code, "step03r_eval.py", "exec"), mod.__dict__)
out = []
for job in payload["jobs"]:
    try:
        res = mod.run_safe_ast_tests(job["code"], job["tests"])
        out.append({
            "job_id": job["job_id"], "ok": True,
            "syntax_ok": bool(res["syntax_ok"]),
            "security_violation": bool(res["security_violation"]),
            "security_reason": str(res.get("security_reason", "")),
            "signature_ok": bool(res["signature_ok"]),
            "supported": bool(res["supported"]),
            "c0_ok": bool(res["c0_ok"]), "c1_ok": bool(res["c1_ok"]),
            "tests_passed": int(res["tests_passed"] or 0),
            "tests_total": len(job["tests"]),
            "diagnostic": str(res.get("diagnostic", ""))[:200],
        })
    except Exception as e:
        out.append({"job_id": job["job_id"], "ok": False, "error": type(e).__name__})
sys.stdout.write(json.dumps({"python_version": sys.version.split()[0], "results": out}))
"""


def _failure_result(n_tests: int, reason: str, timeout: bool) -> dict[str, Any]:
    return {
        "sandbox_mode": "docker_os_container", "timeout_killed": timeout,
        "syntax_ok": False, "security_violation": True, "security_reason": reason,
        "signature_ok": False, "supported": False, "c0_ok": False, "c1_ok": False,
        "tests_passed": 0, "tests_total": n_tests, "diagnostic": reason, "observed_escape": None,
    }


def run_batch_in_os_container(
    jobs: list[dict[str, Any]], image: str = DEFAULT_CONTAINER_IMAGE,
    base_timeout_s: float = 20.0, per_job_timeout_s: float = 0.25, _split_on_failure: bool = True,
) -> dict[str, dict[str, Any]]:
    """Avalia um lote de jobs `{job_id, code, tests}` em UM contêiner isolado efêmero.
    Se o lote falhar/expirar, divide recursivamente até isolar o job problemático (que recebe falha de segurança)."""
    probe = _require_ready(image)
    dbin = probe["docker_cli_path"]
    eval_b64 = base64.b64encode(EVAL_SRC_PATH.read_bytes()).decode("ascii")
    payload = json.dumps({"eval_b64": eval_b64, "jobs": jobs})
    r = _docker_run(dbin, image, _BATCH_BOOTSTRAP, payload, timeout_s=base_timeout_s + per_job_timeout_s * len(jobs))
    results: dict[str, dict[str, Any]] = {}
    parsed = None
    if (not r["timeout"]) and r["rc"] == 0 and r["stdout"].strip():
        try:
            parsed = json.loads(r["stdout"])
        except json.JSONDecodeError:
            parsed = None
    if parsed is not None and len(parsed.get("results", [])) == len(jobs):
        for item in parsed["results"]:
            jid = item["job_id"]
            if item.get("ok"):
                item.pop("ok", None)
                item["sandbox_mode"] = "docker_os_container"
                item["container_python"] = parsed.get("python_version")
                item["timeout_killed"] = False
                item["observed_escape"] = False
                results[jid] = item
            else:
                n = len(next(j for j in jobs if j["job_id"] == jid)["tests"])
                results[jid] = _failure_result(n, f"container_eval_exception:{item.get('error')}", False)
        return results
    if len(jobs) == 1 or not _split_on_failure:
        reason = "container_timeout_killed" if r["timeout"] else f"container_nonzero_exit:{r['rc']}"
        for j in jobs:
            results[j["job_id"]] = _failure_result(len(j["tests"]), reason, bool(r["timeout"]))
        return results
    mid = len(jobs) // 2
    results.update(run_batch_in_os_container(jobs[:mid], image, base_timeout_s, per_job_timeout_s))
    results.update(run_batch_in_os_container(jobs[mid:], image, base_timeout_s, per_job_timeout_s))
    return results


def run_in_os_container(code: str, tests: list[dict[str, Any]], image: str = DEFAULT_CONTAINER_IMAGE, timeout_s: float = 20.0) -> dict[str, Any]:
    """Avaliação AST de um único código candidato no contêiner isolado."""
    res = run_batch_in_os_container([{"job_id": "single", "code": code, "tests": tests}], image=image, base_timeout_s=timeout_s, per_job_timeout_s=0.0)
    return res["single"]


def run_probe_code_in_container(probe_code: str, image: str = DEFAULT_CONTAINER_IMAGE, timeout_s: float = 30.0, stdin_text: str = "") -> dict[str, Any]:
    """USO EXCLUSIVO DO GATE C: executa sonda canário INOFENSIVA diretamente no contêiner (sem a camada AST),
    para demonstrar o que a barreira do SO bloqueia por si só."""
    probe = _require_ready(image)
    return _docker_run(probe["docker_cli_path"], image, probe_code, stdin_text, timeout_s)


def get_sandbox_profile(image: str = DEFAULT_CONTAINER_IMAGE) -> dict[str, Any]:
    probe = probe_os_container_runtime(image=image)
    return {
        "sandbox_v6_version": SANDBOX_V6_VERSION,
        "sandbox_v6_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "evaluator_path": str(EVAL_SRC_PATH),
        "evaluator_version": "03R-eval-1.0.0",
        "evaluator_sha256": hashlib.sha256(EVAL_SRC_PATH.read_bytes()).hexdigest(),
        "legacy_sandbox_path": str(LOC / "morsm_ai" / "sandbox.py"),
        "legacy_sandbox_sha256": hashlib.sha256((LOC / "morsm_ai" / "sandbox.py").read_bytes()).hexdigest(),
        "container_image_id": image,
        "container_image_tag_info": DEFAULT_IMAGE_TAG_INFO,
        "isolation_flags": ISOLATION_FLAGS,
        "required_os_controls": {
            "external_os_boundary": "ephemeral unprivileged Linux container (Docker Desktop WSL2 VM)",
            "network": "none (--network none)",
            "root_fs": "read-only (--read-only)",
            "tmpfs": "/tmp:rw,noexec,nosuid,size=16m",
            "capabilities": "ALL dropped (--cap-drop ALL) + no-new-privileges",
            "user": "65534:65534 (nobody)",
            "host_mounts": "NONE (evaluator & payload via stdin only)",
            "gpu_access": "NONE (no --gpus, no device mounts)",
            "runtime_socket": "NONE (no docker.sock mount)",
            "resource_limits": {"memory": "256m (swap 256m)", "cpus": "1.0", "pids_limit": 16, "batch_timeout_s": "20 + 0.25*n_jobs"},
            "process_tree_kill": "docker kill + docker rm -f on timeout; --rm on exit",
            "silent_downgrade_to_python_I": "PROHIBITED",
        },
        "runtime_probe": probe,
    }
