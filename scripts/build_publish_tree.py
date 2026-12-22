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
                  "openapi.json", "README.md", "realm/*.*", "realm/img/*.*", "realm/img/sprites/*.*", "assets/screens/*.png"], ""),
    ("morsm_ai", ["**/*.py", "**/*.md", "static/STATIC_CONFIG.json", "static/versions/**/*.json"], "morsm_ai"),
    ("config", ["morsm.yaml"], "config"),
    ("runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models", ["P11_FROZEN.joblib", "P11_FROZEN_PARAMS.json"], "runs/08B1R_CONTEXTUAL_POLICY_ENGINE/models"),
]
for sd in ("08B1S_SPECIALISTS/reports", "08B2_CONFIRMATORY/analysis", "08B2_CONFIRMATORY/reports", "09_MIXTURE/analysis", "09_MIXTURE/reports", "10_ROBUST/analysis", "10_ROBUST/reports",
           "10_ROBUST/audit", "11_CROSS_LLM/analysis", "11_CROSS_LLM/reports", "11_CROSS_LLM/audit", "12_STATIC/reports", "12_STATIC/audit", "13_ADAPTIVE/analysis", "13_ADAPTIVE/reports",
           "14_CONF_P11G/analysis", "14_CONF_P11G/reports", "14_CONF_P11G/audit", "MASTER"):
    COPY.append((f"{R}/{sd}", ["*.json", "*.csv", "*.md"], f"{R}/{sd}"))
COPY.append((f"{R}/RELATORIO_COMPLETO", ["MORSM_AI_RELATORIO_COMPLETO_MASTER.pdf", "MORSM_AI_RELATORIO_COMPLETO_MASTER.md", "figuras/*.png"], "docs/relatorio_completo"))
COPY.append(("telemetry/registry/adaptive/cycles", ["*/CYCLE_RESULT.json"], "telemetry/registry/adaptive/cycles"))
COPY.append(("UPGRADE", ["MORSM_AI_UPGRADE_FINAL_REPORT.md", "TEST_REPORT.md", "SECURITY_AUDIT.md", "MIGRATION_REPORT.md"], "docs/upgrade"))
EXCLUDE = ["*__pycache__*", "*.pyc", "*local_salt*", "*HIDDEN*", "*/eval/*", "*/raw/*", "*/ledger/*", "*/backup/*", "*.sqlite*", "*STATS_GRUPOS*", "*CONF_CASE_LEVEL*"]
MAX_MB = 6


def excluded(rel: str) -> bool:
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
# arquivos de topo
(DEST / ".gitignore").write_text("__pycache__/\n*.pyc\n.pytest_cache/\n.venv/\n/telemetry/raw/\n/telemetry/db/\n/telemetry/parquet/\n/telemetry/reports/\n/telemetry/snapshots/\n/telemetry/registry/local_salt.key\n/telemetry/registry/*.jsonl\n/registry/\n/install/backup/\n/bi/results_warehouse.sqlite\n*.sqlite\n*.sqlite-wal\n*.sqlite-shm\n.env\n", encoding="utf-8")
(DEST / "requirements.txt").write_text("# o motor foi validado com estas versões (ver docs/upgrade); instale num venv Python 3.11\n"
                                       "transformers==4.57.1\nhuggingface-hub==0.36.0\nsafetensors==0.6.2\ntorch\nscikit-learn\npandas\nnumpy\nscipy\njoblib\npyyaml\npyarrow\n", encoding="utf-8")
(DEST / "requirements-bi.txt").write_text("streamlit==1.52.*\nstreamlit>=1.52\naltair\npandas\npyarrow\n", encoding="utf-8")
(DEST / ".gitattributes").write_text("# os hashes do motor congelado dependem dos bytes exatos: nenhuma conversão de quebra de linha\n* -text\n", encoding="utf-8")
# ---- varredura: segredos, caminhos e e-mails pessoais
bad = []
pat = [re.compile(r"C:\\\\?Users\\\\?leona", re.I), re.compile(r"[A-Za-z0-9._-]+@interativamente\.com"), re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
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
