"""Empacota a extensão AETHERIA · guardiões (vscode/) num .vsix, sem npm nem vsce: só biblioteca padrão.

Os sprites vêm de realm/img/sprites (fonte única com o painel do reino). Saída: dist/aetheria-guardioes-<versão>.vsix.
Instalar: code --install-extension <vsix>   |   antigravity-ide --install-extension <vsix>
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

AETH = Path(__file__).resolve().parents[1]
SRC = AETH / "vscode"
SPRITES = AETH / "realm" / "img" / "sprites"
WHO = ("merlyn", "forge", "aelyn")

CONTENT_TYPES = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension=".json" ContentType="application/json"/><Default Extension=".js" ContentType="application/javascript"/>
<Default Extension=".css" ContentType="text/css"/><Default Extension=".png" ContentType="image/png"/>
<Default Extension=".svg" ContentType="image/svg+xml"/><Default Extension=".md" ContentType="text/markdown"/>
<Default Extension=".vsixmanifest" ContentType="text/xml"/>
</Types>"""


def manifest(pkg: dict) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id="{escape(pkg['name'])}" Version="{escape(pkg['version'])}" Publisher="{escape(pkg['publisher'])}"/>
    <DisplayName>{escape(pkg['displayName'])}</DisplayName>
    <Description xml:space="preserve">{escape(pkg['description'])}</Description>
    <Categories>{escape(','.join(pkg.get('categories', [])))}</Categories>
    <Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{escape(pkg['engines']['vscode'])}"/></Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
  </Assets>
</PackageManifest>"""


def files() -> list[tuple[Path, str]]:
    out = [(p, "extension/" + p.relative_to(SRC).as_posix()) for p in sorted(SRC.rglob("*")) if p.is_file() and "node_modules" not in p.parts]
    for who in WHO:
        for kind in ("idle", "act"):
            p = SPRITES / f"{who}_{kind}.png"
            if not p.exists():
                raise SystemExit(f"sprite ausente: {p} (rode scripts/build_sprites.py)")
            out.append((p, f"extension/media/sprites/{p.name}"))
    return out


def build(dest_dir: Path | None = None) -> Path:
    pkg = json.loads((SRC / "package.json").read_text(encoding="utf-8"))
    dest = (dest_dir or AETH / "dist") / f"{pkg['name']}-{pkg['version']}.vsix"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("extension.vsixmanifest", manifest(pkg))
        for p, arc in files():
            z.write(p, arc)
    return dest


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
