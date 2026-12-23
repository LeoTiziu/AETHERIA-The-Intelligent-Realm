"""Monta a árvore de publicação do repositório AETHERIA (lista de permissões): produto + motor MORSM-AI mínimo + política P11 congelada + relatórios resumidos.
NÃO entram: corpora e respostas ocultas dos testes confirmatórios (planning/), saídas brutas por chamada (raw/, eval/, ledger/), telemetria local, backups, sal local, ambientes.
Uso: python build_publish_tree.py <destino>"""
import fnmatch
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

AETH = Path(__file__).resolve().parents[1]
ROOT = AETH.parent
DEST = Path(sys.argv[1]).resolve()
R = "runs/MORSM_MASTER_CONTINUATION"

COPY = [  # (origem relativa à raiz de pesquisa, padrões, destino relativo)
    ("AETHERIA", ["aetheria/*.py", "bi/app.py", "docs/*.md", "models/*", "prompts/*", "examples/*", "assets/*", "scripts/*.py", "tests/*.py", ".streamlit/config.toml", "aeth.cmd", "pyproject.toml",
                  "openapi.json", "README.md", "realm/*.*", "realm/img/*.*", "realm/img/sprites/*.*", "realm/fonts/*.*", "realm/brand/*.*", "assets/screens/*.png", "vscode/*.*", "vscode/media/*.*"], ""),
    ("morsm_ai", ["**/*.py", "**/*.md", "static/STATIC_CONFIG.json", "static/versions/**/*.json"], "morsm_ai"),
    ("config", ["morsm.yaml"], "config"),
    ("runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models", ["P11_FROZEN.joblib", "P11_FROZEN_PARAMS.json"], "runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models"),
]
for sd in ("08B1S_SPECIALISTS/reports", "08B2_CONFIRMATORY/analysis", "08B2_CONFIRMATORY/reports", "09_MIXTURE/analysis", "09_MIXTURE/reports", "10_ROBUST/analysis", "10_ROBUST/reports",
           "10_ROBUST/audit", "11_CROSS_LLM/analysis", "11_CROSS_LLM/reports", "11_CROSS_LLM/audit", "12_STATIC/reports", "12_STATIC/audit", "13_ADAPTIVE/analysis", "13_ADAPTIVE/reports",
           "14_CONF_P11G/analysis", "14_CONF_P11G/reports", "14_CONF_P11G/audit", "MASTER"):
    COPY.append((f"{R}/{sd}", ["*.json", "*.csv", "*.md"], f"{R}/{sd}"))
COPY.append((f"{R}/RELATORIO_COMPLETO", ["MORSM_AI_RELATORIO_COMPLETO_MASTER.pdf", "MORSM_AI_RELATORIO_COMPLETO_MASTER.md", "figuras/*.png"], "docs/relatorio_completo"))
# HORIZON (0.2.0): só o necessário para verificar os freezes e ler a evidência — sem transcripts, dados brutos nem clones de trabalho
COPY.append(("15-LONG-HORIZON", ["05_MODELS/STATIC_LH_FROZEN.json", "05_MODELS/ood_lh_1.0.1.json", "09_CONFIG/long_horizon_static_1.0.0.yaml",
                                 "07_REPORTS/data/RESULTS_15LH.json", "07_REPORTS/data/RESULTS_15LH_EXTRA.json", "07_REPORTS/*.md"], "15-LONG-HORIZON"))
COPY.append(("16-CLAUDE-REAL-HORIZON", ["10_MODELS/*", "07_ANALYSIS/hidden_checker.py", "07_ANALYSIS/constraint_checker.py", "05_PILOT/POOLED_RESULTS.json", "08_REPORTS/*.md"],
             "16-CLAUDE-REAL-HORIZON"))
COPY.append(("telemetry/registry/adaptive/cycles", ["*/CYCLE_RESULT.json"], "telemetry/registry/adaptive/cycles"))
COPY.append(("UPGRADE", ["MORSM_AI_UPGRADE_FINAL_REPORT.md", "TEST_REPORT.md", "SECURITY_AUDIT.md", "MIGRATION_REPORT.md"], "docs/upgrade"))
EXCLUDE = ["*__pycache__*", "*.pyc", "*local_salt*", "*HIDDEN*", "*/eval/*", "*/raw/*", "*/ledger/*", "*/backup/*", "*.sqlite*", "*STATS_GRUPOS*", "*CONF_CASE_LEVEL*"]
MAX_MB = 6


ALLOW = {"16-CLAUDE-REAL-HORIZON/07_ANALYSIS/hidden_checker.py"}   # verificador sem gabaritos; "*HIDDEN*" casaria (fnmatch é insensível a maiúsculas no Windows)


def excluded(rel: str) -> bool:
    if rel in ALLOW:
        return False
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch("/" + rel, p) for p in EXCLUDE)


if DEST.exists():
    sys.exit(f"destino já existe: {DEST}")
n = 0
for src, pats, dst in COPY:
    base = ROOT.parent / "MORSM-AI" if False else None
    sroot = (AETH.parent if src == "AETHERIA" else ROOT) / ("" if src == "AETHERIA" else src)
    if src == "AETHERIA":
        sroot = AETH
    files = set()
    for pat in pats:
        files |= {p for p in sroot.glob(pat) if p.is_file()}
    for p in sorted(files):
        rel = str(p.relative_to(sroot)).replace("\\", "/")
        full = (dst + "/" if dst else "") + rel
        if excluded(full) or p.stat().st_size > MAX_MB * 2**20:
            continue
        out = DEST / full
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
        n += 1
# HORIZON: a config congelada do 16CRH tem o caminho local de trabalho (com o usuário do Windows). Só na CÓPIA publicada o caminho vira
# %LOCALAPPDATA% e o hash correspondente é recalculado na cópia do freeze, com nota e o hash original (o arquivo de pesquisa não muda).
_cfg_rel = "16-CLAUDE-REAL-HORIZON/10_MODELS/HYBRID_CONFIG_FROZEN.yaml"
_cfg, _fz = DEST / _cfg_rel, DEST / "16-CLAUDE-REAL-HORIZON/10_MODELS/HYBRID_FROZEN.json"
if _cfg.exists() and _fz.exists():
    _orig = hashlib.sha256(_cfg.read_bytes()).hexdigest()
    _txt = re.sub(r"C:/Users/[^/]+/AppData/Local", "%LOCALAPPDATA%", _cfg.read_text(encoding="utf-8"))
    _cfg.write_bytes(_txt.encode("utf-8"))
    _f = json.loads(_fz.read_text(encoding="utf-8"))
    if _f["hashes"].get(_cfg_rel) == _orig:
        _f["hashes"][_cfg_rel] = hashlib.sha256(_cfg.read_bytes()).hexdigest()
        _f["publish_note"] = {"sanitized_file": _cfg_rel, "change": "paths.work: caminho local → %LOCALAPPDATA% (não afeta o AETHERIA)",
                              "research_sha256": _orig}
        _fz.write_text(json.dumps(_f, indent=1, ensure_ascii=False), encoding="utf-8")
# arquivos de topo
(DEST / ".gitignore").write_text("__pycache__/\n*.pyc\n.pytest_cache/\n.venv/\n/telemetry/raw/\n/telemetry/db/\n/telemetry/parquet/\n/telemetry/reports/\n/telemetry/snapshots/\n/telemetry/registry/local_salt.key\n/telemetry/registry/*.jsonl\n/registry/\n/install/backup/\n/bi/results_warehouse.sqlite\n*.sqlite\n*.sqlite-wal\n*.sqlite-shm\n.env\n", encoding="utf-8")
(DEST / "requirements.txt").write_text("# o motor foi validado com estas versões (ver docs/upgrade); instale num venv Python 3.11\n"
                                       "transformers==4.57.1\nhuggingface-hub==0.36.0\nsafetensors==0.6.2\ntorch\nscikit-learn\npandas\nnumpy\nscipy\njoblib\npyyaml\npyarrow\n", encoding="utf-8")
(DEST / "requirements-bi.txt").write_text("streamlit==1.52.*\nstreamlit>=1.52\naltair\npandas\npyarrow\n", encoding="utf-8")
(DEST / ".gitattributes").write_text("# os hashes do motor congelado dependem dos bytes exatos: nenhuma conversão de quebra de linha\n* -text\n", encoding="utf-8")
# ---- varredura: segredos, caminhos e e-mails pessoais
bad = []
pat = [re.compile(r"C:\\\\?Users\\\\?leona", re.I), re.compile(r"C:/Users/leo[n]a", re.I), re.compile(r"[A-Za-z0-9._-]+@interativamente\.com"), re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
       re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")]
for p in DEST.rglob("*"):
    if p.is_file() and p.suffix.lower() in (".py", ".md", ".json", ".csv", ".yaml", ".toml", ".txt", ".cmd"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for rx in pat:
            m = rx.search(txt)
            if m:
                bad.append((str(p.relative_to(DEST)), rx.pattern[:30], m.group(0)[:30]))
size = sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file())
print(json.dumps({"dest": str(DEST), "arquivos": n, "MB": round(size / 2**20, 1), "achados_sensiveis": bad[:40], "n_achados": len(bad)}, ensure_ascii=False, indent=1))
sys.exit(1 if bad else 0)
