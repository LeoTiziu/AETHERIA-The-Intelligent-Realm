"""Instalação do AETHERIA em Claude Code, Codex e Antigravity (skill + servidor MCP), com backup de tudo que for substituído.

- Claude Code: ~/.claude/skills/aetheria/SKILL.md + `claude mcp add -s user aetheria …`
- Codex:       ~/.codex/skills/aetheria/SKILL.md + bloco [mcp_servers.aetheria] em ~/.codex/config.toml
- Antigravity: ~/.gemini/config/skills/aetheria/SKILL.md + mcpServers.aetheria em ~/.gemini/config/mcp_config.json
A skill antiga `morsm-ai-static` (v0.1.0, prompt experimental, NÃO é a P11 validada) é MOVIDA para AETHERIA/install/backup/ (reversível)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .paths import AETH, WORKSPACE_ROOT

HOME = Path.home()
PY = Path(os.environ.get("LOCALAPPDATA", "")) / "morsm_ai" / "venv" / "Scripts" / "python.exe"
BK = AETH / "install" / "backup"
LOG = AETH / "install" / "INSTALL_LOG.jsonl"
ENV = {"PYTHONPATH": str(AETH), "PYTHONIOENCODING": "utf-8", "AETHERIA_ALLOW_LLM": "1"}
OLD = "morsm-ai-static"
OLD_LOCATIONS = [HOME / ".claude" / "skills" / OLD, HOME / ".gemini" / "config" / "skills" / OLD] + ([WORKSPACE_ROOT / ".agents" / "skills" / OLD] if WORKSPACE_ROOT else [])


def ts() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def log(rec: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"utc": ts(), **rec}, ensure_ascii=False) + "\n")


def skill_text() -> str:
    t = (AETH / "prompts" / "SKILL.md").read_text(encoding="utf-8")
    extra = (f"\n## Caminhos nesta máquina\n\n- CLI: `{AETH / 'aeth.cmd'}`\n- Ferramentas MCP (servidor `aetheria`): `aetheria_optimize`, `aetheria_chat`, `aetheria_models`, "
             f"`aetheria_usage`, `aetheria_feedback`\n- Motor: política P11 congelada (SHA256 bc1f097c…), Static 1.1.0; documentação em `{AETH / 'README.md'}`\n")
    return t + extra


def backup(p: Path, tag: str) -> Path | None:
    if not p.exists():
        return None
    d = BK / f"{tag}_{ts()}" / p.name
    d.parent.mkdir(parents=True, exist_ok=True)
    (shutil.copytree if p.is_dir() else shutil.copy2)(p, d)
    return d


def write_skill(dirp: Path) -> Path:
    out = dirp / "aetheria" / "SKILL.md"
    if out.exists():
        backup(out.parent, f"skill_aetheria_{dirp.parent.name}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(skill_text(), encoding="utf-8")
    return out


def retire_old() -> list[dict]:
    res = []
    for p in OLD_LOCATIONS:
        if p.exists():
            b = backup(p, f"old_{OLD}_{p.parents[1].name}")
            shutil.rmtree(p)
            res.append({"removed": str(p), "backup": str(b)})
    return res


def claude() -> dict:
    sk = write_skill(HOME / ".claude" / "skills")
    exe = shutil.which("claude")
    mcp = {"registered": False}
    if exe:
        subprocess.run([exe, "mcp", "remove", "aetheria", "-s", "user"], capture_output=True, text=True)
        cmd = [exe, "mcp", "add", "aetheria", "-s", "user"] + sum([["-e", f"{k}={v}"] for k, v in ENV.items()], []) + ["--", str(PY), "-m", "aetheria.mcp_server"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        mcp = {"registered": r.returncode == 0, "stdout": r.stdout.strip()[-300:], "stderr": r.stderr.strip()[-300:]}
    return {"skill": str(sk), "mcp": mcp, **claude_statusline(), **{"hook": claude_hook(True)["alterado"]}}


def claude_statusline() -> dict:
    p = HOME / ".claude" / "settings.json"
    cfg = json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}
    cur = (cfg.get("statusLine") or {}).get("command", "")
    if cur and "aetheria" not in cur:
        return {"statusline": "já existe uma status line do usuário; não substituída", "atual": cur[:120]}
    b = backup(p, "claude_settings")
    cfg["statusLine"] = {"type": "command", "command": f"\"{PY.as_posix()}\" \"{(AETH / 'aetheria' / 'statusline.py').as_posix()}\"", "padding": 0}
    p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"statusline": "instalada", "backup": str(b)}


CLAUDE_EVENTS = {"PostToolUse": "Bash|PowerShell|Grep|Glob|WebFetch|WebSearch|Task|Agent|mcp__.*", "Stop": None, "SessionEnd": None, "SessionStart": "compact|clear"}


def claude_autocompact(tokens: int | None) -> dict:
    """Teto de contexto por conversa: o Claude Code compacta sozinho perto dele (configuração oficial `autoCompactWindow`). None remove."""
    p = HOME / ".claude" / "settings.json"
    cfg = json.loads(p.read_text(encoding="utf-8-sig"))
    if tokens is not None and tokens < 100_000:
        raise ValueError("o Claude Code aceita no mínimo 100000")
    b, old = backup(p, "claude_settings_autocompact"), cfg.pop("autoCompactWindow", None)
    if tokens is not None:
        cfg["autoCompactWindow"] = tokens
    p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"autoCompactWindow": tokens, "anterior": old, "backup": str(b)}


def claude_hook(enable: bool = True) -> dict:
    """Acrescenta (ou remove) os hooks do AETHERIA em ~/.claude/settings.json, sem tocar nos hooks existentes (ver aetheria/hook.py)."""
    p = HOME / ".claude" / "settings.json"
    cfg = json.loads(p.read_text(encoding="utf-8-sig"))
    cmd = f"\"{PY.as_posix()}\" \"{(AETH / 'aetheria' / 'hook.py').as_posix()}\""
    b = backup(p, "claude_settings_hook")
    changed = []
    for ev, matcher in CLAUDE_EVENTS.items():
        groups = cfg.setdefault("hooks", {}).setdefault(ev, [])
        mine = lambda g: any("aetheria" in (h.get("command") or "") and "hook.py" in (h.get("command") or "") for h in g.get("hooks", []))  # noqa: E731
        has = any(mine(g) for g in groups)
        if enable and not has:
            groups.append({**({"matcher": matcher} if matcher else {}), "hooks": [{"type": "command", "command": cmd, "timeout": 15, "shell": "bash"}]})
            changed.append(f"+{ev}")
        if not enable and has:
            cfg["hooks"][ev] = [g for g in groups if not mine(g)]
            changed.append(f"-{ev}")
    p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"hook": "instalado" if enable else "removido", "alterado": changed, "backup": str(b), "command": cmd}


def codex() -> dict:
    sk = write_skill(HOME / ".codex" / "skills")
    cfg = HOME / ".codex" / "config.toml"
    txt = cfg.read_text(encoding="utf-8") if cfg.exists() else ""
    if "[mcp_servers.aetheria]" in txt:
        return {"skill": str(sk), "mcp": "já registrado"}
    b = backup(cfg, "codex_config")
    q = lambda s: json.dumps(str(s))  # noqa: E731  (string TOML básica com escapes)
    block = (f"\n# AETHERIA (instalado em {ts()}; backup em {b})\n[mcp_servers.aetheria]\ncommand = {q(PY)}\nargs = [\"-m\", \"aetheria.mcp_server\"]\n\n"
             f"[mcp_servers.aetheria.env]\n" + "".join(f"{k} = {q(v)}\n" for k, v in ENV.items()))
    with open(cfg, "a", encoding="utf-8") as f:
        f.write(block)
    return {"skill": str(sk), "mcp": "registrado em config.toml", "backup": str(b)}


def antigravity() -> dict:
    base = HOME / ".gemini" / "config"
    sk = write_skill(base / "skills")
    ws = (WORKSPACE_ROOT / ".agents" / "skills") if WORKSPACE_ROOT else None
    wsk = write_skill(ws) if ws is not None and ws.parent.exists() else None
    mp = base / "mcp_config.json"
    b = backup(mp, "antigravity_mcp_config")
    try:
        cur = json.loads(mp.read_text(encoding="utf-8-sig")) if mp.exists() and mp.read_text(encoding="utf-8-sig").strip() else {}
    except json.JSONDecodeError:
        raise SystemExit(f"{mp} não é JSON válido; nada alterado")
    cur.setdefault("mcpServers", {})["aetheria"] = {"command": str(PY), "args": ["-m", "aetheria.mcp_server"], "env": ENV}
    mp.write_text(json.dumps(cur, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"skill": str(sk), "workspace_skill": str(wsk) if wsk else None, "mcp": str(mp), "backup": str(b) if b else None}


def install(targets=("claude", "codex", "antigravity")) -> dict:
    out = {"retired_old_skill": retire_old()}
    for t in targets:
        try:
            out[t] = {"claude": claude, "codex": codex, "antigravity": antigravity}[t]()
        except Exception as e:  # noqa: BLE001
            out[t] = {"erro": f"{type(e).__name__}: {e}"}
    log({"event": "install", **out})
    return out


def status() -> dict:
    exe = shutil.which("claude")
    cl = subprocess.run([exe, "mcp", "get", "aetheria"], capture_output=True, text=True).stdout.strip()[:400] if exe else None
    return {"claude_skill": (HOME / ".claude/skills/aetheria/SKILL.md").exists(), "claude_mcp": cl,
            "codex_skill": (HOME / ".codex/skills/aetheria/SKILL.md").exists(),
            "codex_mcp": "[mcp_servers.aetheria]" in (HOME / ".codex/config.toml").read_text(encoding="utf-8") if (HOME / ".codex/config.toml").exists() else False,
            "antigravity_skill": (HOME / ".gemini/config/skills/aetheria/SKILL.md").exists(),
            "antigravity_mcp": "aetheria" in json.loads((HOME / ".gemini/config/mcp_config.json").read_text(encoding="utf-8-sig") or "{}").get("mcpServers", {}),
            "old_morsm_ai_static_presente": [str(p) for p in OLD_LOCATIONS if p.exists()]}
