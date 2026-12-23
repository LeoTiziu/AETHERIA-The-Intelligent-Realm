"""B_HYBRID — política de contexto em zonas para o Claude Code (decisão determinística, na fronteira entre turnos do usuário).

Mecanismo (só interfaces documentadas da CLI): continuar a sessão (`--resume`) ou TROCAR de sessão com um handoff montado sem LLM.
Zonas sobre o contexto de CONVERSA = contexto ativo da última chamada − piso da 1.ª chamada do braço (system + ferramentas):
  FULL       conv < full_below            → continuar (idêntico ao nativo)
  PREPARE    < prepare_until              → continuar; gravar checkpoint/ledger em disco (sem mudar o prompt)
  SELECTIVE  < selective_until            → trocar de sessão: HOT = pedidos do usuário verbatim + estado do repositório + última resposta
                                            + lista de arquivos lidos (recuperação sob demanda pelo próprio Read do Claude)
  PRESSURE   ≥ selective_until            → trocar de sessão com handoff mínimo (sem a última resposta; só arquivos modificados)
CONSERVATIVE não é usado no PILOT (OOD = DESCRIPTIVE_ONLY).
Ledger de fatos críticos SEM regex: todos os pedidos do usuário entram verbatim (são pequenos), com a origem (turno). Assim nenhuma
restrição em linguagem natural depende de detecção.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ZONES = ("FULL", "PREPARE", "SELECTIVE", "PRESSURE")


def zone(conv_tokens: int | None, th: dict) -> str:
    if conv_tokens is None:
        return "FULL"
    if conv_tokens < th["full_below"]:
        return "FULL"
    if conv_tokens < th["prepare_until"]:
        return "PREPARE"
    if conv_tokens < th["selective_until"]:
        return "SELECTIVE"
    return "PRESSURE"


def action_for(z: str) -> str:
    return {"FULL": "KEEP", "PREPARE": "CHECKPOINT", "SELECTIVE": "ROLLOVER_SELECTIVE", "PRESSURE": "ROLLOVER_PRESSURE"}[z]


def _git(repo: Path, *a) -> str:
    r = subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return r.stdout.strip()


def checkpoint(repo: Path, base_commit: str, run_tests: list[str], out: Path | None, turn: int) -> dict:
    t0 = time.perf_counter()
    status = _git(repo, "status", "--porcelain")
    stat = _git(repo, "diff", "--stat", base_commit)
    names = [x for x in _git(repo, "diff", "--name-only", base_commit).splitlines() if x] + [ln[3:] for ln in status.splitlines() if ln.startswith("??")]
    try:
        r = subprocess.run(run_tests, cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        tests = {"returncode": r.returncode, "tail": "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])}
    except subprocess.TimeoutExpired:
        tests = {"returncode": None, "tail": "visible tests timed out after 300 s"}
    ck = {"turn": turn, "git_status": status, "diff_stat": stat, "changed_files": sorted(set(names)), "visible_tests": tests,
          "overhead_latency_ms": (time.perf_counter() - t0) * 1000}
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(ck, indent=1, ensure_ascii=False), encoding="utf-8")
    return ck


def handoff(z: str, ledger: list[dict], ck: dict, last_result: str | None, files_read: list[str], new_prompt: str, repo: Path, max_summary_chars: int) -> str:
    parts = ["[MORSM-AI session handoff] You are continuing an ongoing task in this repository. The earlier conversation was cleared to keep the "
             "context small; all earlier changes are already on disk. Everything the user asked so far is reproduced below verbatim — every "
             "instruction and constraint in it still applies."]
    parts.append("## Everything the user asked so far (verbatim, oldest first)\n" + "\n\n".join(f"### Request {e['turn']}\n{e['text']}" for e in ledger))
    parts.append("## Current repository state\n`git status --porcelain`:\n" + (ck["git_status"] or "(clean)") + "\n\n`git diff --stat` against the initial commit:\n"
                 + (ck["diff_stat"] or "(no changes)"))
    parts.append(f"## Last run of the visible tests (exit code {ck['visible_tests']['returncode']})\n" + ck["visible_tests"]["tail"])
    if z == "SELECTIVE" and last_result:
        s = last_result if len(last_result) <= max_summary_chars else last_result[:max_summary_chars] + " […cut by MORSM-AI at a fixed length]"
        parts.append("## The assistant's last reply\n" + s)
    rel = []
    for p in (files_read if z == "SELECTIVE" else ck["changed_files"]):
        try:
            rel.append(str(Path(p).resolve().relative_to(repo.resolve())))
        except ValueError:
            rel.append(str(p))
    if rel:
        parts.append("## Files relevant so far (re-open them with Read when you need their content)\n" + "\n".join(f"- {x}" for x in rel[:60]))
    parts.append("## New request\n" + new_prompt)
    return "\n\n".join(parts)
