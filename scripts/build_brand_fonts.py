"""Fontes da marca AETHERIA para o painel (somente local, sem CDN).

1) Subconjunto latino (WOFF) das fontes OFL da identidade: Cinzel Decorative (logo), Cinzel (títulos), Cormorant Garamond (subtítulos),
   Inter (interface) e JetBrains Mono (números e código). Origem: https://github.com/google/fonts (pasta ofl/), arquivos baixados à parte.
2) Aether Pixel: fonte pixel-display própria (bitmap 5x7), gerada aqui; uso restrito a badges, plaquinhas e rótulos curtos.

Uso: python scripts/build_brand_fonts.py <pasta_com_os_ttf_originais>
Saída: realm/fonts/*.woff + realm/fonts/OFL.txt"""
import sys
from pathlib import Path

from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

AETH = Path(__file__).resolve().parents[1]
OUT = AETH / "realm" / "fonts"
UNICODES = ("U+0020-007E,U+00A0-00FF,U+0131,U+0152-0153,U+02C6,U+02DC,U+0394,U+03B4,U+2013-2014,U+2018-201E,U+2022,U+2026,U+2032-2033,"
            "U+2039-203A,U+20AC,U+2190-2193,U+2212,U+2248,U+2264-2265,U+25B6,U+25C0,U+2713,U+2715")
SRC = {  # arquivo de origem -> nome de saída
    "CinzelDecorative-Bold.ttf": "CinzelDecorative-Bold.woff",
    "Cinzel.ttf": "Cinzel-Variable.woff",
    "Cormorant.ttf": "CormorantGaramond-Variable.woff",
    "Cormorant-Italic.ttf": "CormorantGaramond-Italic-Variable.woff",
    "Inter.ttf": "Inter-Variable.woff",
    "JetBrainsMono.ttf": "JetBrainsMono-Variable.woff",
}

# ---------- Aether Pixel: glifos 5x7 ('X' = pixel aceso) ----------
G = {
    "A": [".XXX.", "X...X", "X...X", "XXXXX", "X...X", "X...X", "X...X"], "B": ["XXXX.", "X...X", "X...X", "XXXX.", "X...X", "X...X", "XXXX."],
    "C": [".XXXX", "X....", "X....", "X....", "X....", "X....", ".XXXX"], "D": ["XXXX.", "X...X", "X...X", "X...X", "X...X", "X...X", "XXXX."],
    "E": ["XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "XXXXX"], "F": ["XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "X...."],
    "G": [".XXXX", "X....", "X....", "X..XX", "X...X", "X...X", ".XXXX"], "H": ["X...X", "X...X", "X...X", "XXXXX", "X...X", "X...X", "X...X"],
    "I": ["XXXXX", "..X..", "..X..", "..X..", "..X..", "..X..", "XXXXX"], "J": ["..XXX", "...X.", "...X.", "...X.", "...X.", "X..X.", ".XX.."],
    "K": ["X...X", "X..X.", "X.X..", "XX...", "X.X..", "X..X.", "X...X"], "L": ["X....", "X....", "X....", "X....", "X....", "X....", "XXXXX"],
    "M": ["X...X", "XX.XX", "X.X.X", "X...X", "X...X", "X...X", "X...X"], "N": ["X...X", "XX..X", "X.X.X", "X..XX", "X...X", "X...X", "X...X"],
    "O": [".XXX.", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."], "P": ["XXXX.", "X...X", "X...X", "XXXX.", "X....", "X....", "X...."],
    "Q": [".XXX.", "X...X", "X...X", "X...X", "X.X.X", "X..X.", ".XX.X"], "R": ["XXXX.", "X...X", "X...X", "XXXX.", "X.X..", "X..X.", "X...X"],
    "S": [".XXXX", "X....", "X....", ".XXX.", "....X", "....X", "XXXX."], "T": ["XXXXX", "..X..", "..X..", "..X..", "..X..", "..X..", "..X.."],
    "U": ["X...X", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."], "V": ["X...X", "X...X", "X...X", "X...X", "X...X", ".X.X.", "..X.."],
    "W": ["X...X", "X...X", "X...X", "X.X.X", "X.X.X", "XX.XX", "X...X"], "X": ["X...X", "X...X", ".X.X.", "..X..", ".X.X.", "X...X", "X...X"],
    "Y": ["X...X", "X...X", ".X.X.", "..X..", "..X..", "..X..", "..X.."], "Z": ["XXXXX", "....X", "...X.", "..X..", ".X...", "X....", "XXXXX"],
    "0": [".XXX.", "X...X", "X..XX", "X.X.X", "XX..X", "X...X", ".XXX."], "1": ["..X..", ".XX..", "..X..", "..X..", "..X..", "..X..", ".XXX."],
    "2": [".XXX.", "X...X", "....X", "...X.", "..X..", ".X...", "XXXXX"], "3": ["XXXX.", "....X", "....X", ".XXX.", "....X", "....X", "XXXX."],
    "4": ["...X.", "..XX.", ".X.X.", "X..X.", "XXXXX", "...X.", "...X."], "5": ["XXXXX", "X....", "XXXX.", "....X", "....X", "X...X", ".XXX."],
    "6": [".XXX.", "X....", "X....", "XXXX.", "X...X", "X...X", ".XXX."], "7": ["XXXXX", "....X", "...X.", "..X..", ".X...", ".X...", ".X..."],
    "8": [".XXX.", "X...X", "X...X", ".XXX.", "X...X", "X...X", ".XXX."], "9": [".XXX.", "X...X", "X...X", ".XXXX", "....X", "....X", ".XXX."],
    ".": [".....", ".....", ".....", ".....", ".....", ".....", "..X.."], ",": [".....", ".....", ".....", ".....", ".....", "..X..", ".X..."],
    ":": [".....", "..X..", ".....", ".....", ".....", "..X..", "....."], "-": [".....", ".....", ".....", "XXXXX", ".....", ".....", "....."],
    "+": [".....", "..X..", "..X..", "XXXXX", "..X..", "..X..", "....."], "%": ["XX...", "XX..X", "...X.", "..X..", ".X...", "X..XX", "...XX"],
    "/": ["....X", "....X", "...X.", "..X..", ".X...", "X....", "X...."], "!": ["..X..", "..X..", "..X..", "..X..", "..X..", ".....", "..X.."],
    "?": [".XXX.", "X...X", "....X", "...X.", "..X..", ".....", "..X.."], "'": ["..X..", "..X..", ".....", ".....", ".....", ".....", "....."],
    "(": ["...X.", "..X..", ".X...", ".X...", ".X...", "..X..", "...X."], ")": [".X...", "..X..", "...X.", "...X.", "...X.", "..X..", ".X..."],
    "#": [".X.X.", ".X.X.", "XXXXX", ".X.X.", "XXXXX", ".X.X.", ".X.X."], "*": [".....", "X.X.X", ".XXX.", "XXXXX", ".XXX.", "X.X.X", "....."],
    "<": ["...X.", "..X..", ".X...", "X....", ".X...", "..X..", "...X."], ">": [".X...", "..X..", "...X.", "....X", "...X.", "..X..", ".X..."],
    "=": [".....", ".....", "XXXXX", ".....", "XXXXX", ".....", "....."], "_": [".....", ".....", ".....", ".....", ".....", ".....", "XXXXX"],
    "·": [".....", ".....", ".....", "..X..", ".....", ".....", "....."], "✦": ["..X..", "..X..", ".XXX.", "XXXXX", ".XXX.", "..X..", "..X.."],
}
ACCENT = {"Á": "A", "À": "A", "Â": "A", "Ã": "A", "É": "E", "Ê": "E", "Í": "I", "Ó": "O", "Ô": "O", "Õ": "O", "Ú": "U", "Ç": "C"}
U, ASC = 100, 800  # 1 pixel = 100 unidades; 7 linhas + 1 de descendente


def pixel_font(path: Path) -> None:
    names = [".notdef", "space"] + [f"g{ord(c):04X}" for c in G]
    cmap = {32: "space", **{ord(c): f"g{ord(c):04X}" for c in G}}
    for acc, base in ACCENT.items():  # acentuadas maiúsculas usam a base (fonte de rótulos curtos)
        cmap[ord(acc)] = f"g{ord(base):04X}"
    for ch in "abcdefghijklmnopqrstuvwxyz":
        cmap[ord(ch)] = f"g{ord(ch.upper()):04X}"
    for acc, base in ACCENT.items():
        cmap[ord(acc.lower())] = f"g{ord(base):04X}"
    glyphs, metrics = {}, {}
    empty = TTGlyphPen(None).glyph()
    glyphs[".notdef"], glyphs["space"] = empty, empty
    metrics[".notdef"], metrics["space"] = (600, 0), (400, 0)
    for c, rows in G.items():
        pen = TTGlyphPen(None)
        for ry, row in enumerate(rows):
            for rx, v in enumerate(row):
                if v != "X":
                    continue
                x0, y1 = rx * U, ASC - ry * U
                pen.moveTo((x0, y1 - U)); pen.lineTo((x0, y1)); pen.lineTo((x0 + U, y1)); pen.lineTo((x0 + U, y1 - U)); pen.closePath()
        glyphs[f"g{ord(c):04X}"] = pen.glyph()
        metrics[f"g{ord(c):04X}"] = (600, 0)
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASC, descent=-200)
    fb.setupNameTable({"familyName": "Aether Pixel", "styleName": "Regular", "uniqueFontIdentifier": "AetherPixel-1.0", "fullName": "Aether Pixel",
                       "version": "Version 1.000", "psName": "AetherPixel-Regular", "copyright": "AETHERIA brand, original 5x7 bitmap design"})
    fb.setupOS2(sTypoAscender=ASC, sTypoDescender=-200, usWinAscent=ASC, usWinDescent=200, achVendID="AETH")
    fb.setupPost()
    fb.font.flavor = "woff"
    fb.save(str(path))


def main(src: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, out in SRC.items():
        opts = subset.Options()
        opts.flavor, opts.layout_features, opts.name_IDs, opts.notdef_outline = "woff", ["*"], ["*"], True
        f = TTFont(str(src / name))
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=subset.parse_unicodes(UNICODES))
        sub.subset(f)
        f.flavor = "woff"
        f.save(str(OUT / out))
        print(f"{out:44s} {(OUT / out).stat().st_size / 1024:7.1f} KiB")
    pixel_font(OUT / "AetherPixel.woff")
    print(f"{'AetherPixel.woff':44s} {(OUT / 'AetherPixel.woff').stat().st_size / 1024:7.1f} KiB")
    lic = ["Fontes sob a SIL Open Font License 1.1 (subconjuntos latinos, sem modificação de desenho).",
           "Cinzel, Cinzel Decorative (Natanael Gama) · Cormorant Garamond (Christian Thalmann) · Inter (The Inter Project Authors) · JetBrains Mono (JetBrains).",
           "Origem: https://github.com/google/fonts (ofl/). Aether Pixel: desenho original da marca AETHERIA.", "", "=" * 72, ""]
    texts = [(src / f"{k}-OFL.txt").read_text(encoding="utf-8") for k in ("Cinzel", "CinzelDecorative", "Cormorant", "Inter", "JetBrainsMono")]
    (OUT / "OFL.txt").write_text("\n".join(lic) + ("\n" + "=" * 72 + "\n").join(texts), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
