"""Gera a identidade visual AETHERIA a partir de uma fonte única (paleta, geometria do cristal e ícones de brand_icons.py).
Saídas:
  realm/icons.svg            sprite de ícones (line-art i-* e pixel-art p-*)
  realm/favicon.svg          favicon vetorial do painel
  realm/brand/*.svg|*.png    símbolo, emblema, wordmark, lockups horizontal e vertical (dark, light, mono), favicons, app icon, avatar e banner
O texto dos logos vira contorno (fontTools), para renderizar igual no GitHub, sem depender de fonte instalada.
Uso: python scripts/build_brand.py   (requer realm/fonts/*.woff de build_brand_fonts.py; PNG de banner e avatar via Edge/Chrome sem cabeça)"""
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_icons as BI  # noqa: E402

AETH = Path(__file__).resolve().parents[1]
REALM, FONTS = AETH / "realm", AETH / "realm" / "fonts"
OUT = REALM / "brand"
C, D = BI.C, BI.D
GOLD_GRAD = '<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF1C2"/><stop offset=".5" stop-color="#F7C24D"/><stop offset="1" stop-color="#C8922B"/></linearGradient>'


# ---------- texto em contorno ----------
@lru_cache(None)
def _font(name: str, wght: int | None):
    f = TTFont(str(FONTS / name))
    if wght and "fvar" in f:
        f = instantiateVariableFont(f, {"wght": wght})
    return f


def text_path(text: str, font: str, size: float, x: float, y: float, track: float = 0, anchor: str = "middle", wght: int | None = None) -> tuple[str, float]:
    f = _font(font, wght)
    gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm
    s = size / upm
    names = [cmap.get(ord(ch)) for ch in text]
    adv = [gs[n].width if n else 0 for n in names]
    total = sum(adv) * s + track * (len(text) - 1)
    cur = x - total / 2 if anchor == "middle" else x
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n, a in zip(names, adv):
        if n:
            gs[n].draw(TransformPen(pen, (s, 0, 0, -s, cur, y)))
        cur += a * s + track
    return pen.getCommands(), total


# ---------- cristal arcano (estrela de quatro pontas facetada) ----------
def star_facets(cx: float, cy: float, r: float, inner: float = .17) -> list[tuple[list[tuple[float, float]], bool]]:
    k = r * inner
    T, R, B, L = (cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)
    tl, tr, br, bl = (cx - k, cy - k), (cx + k, cy - k), (cx + k, cy + k), (cx - k, cy + k)
    c = (cx, cy)
    return [([c, T, tl], True), ([c, T, tr], False), ([c, R, tr], True), ([c, R, br], False),
            ([c, B, br], True), ([c, B, bl], False), ([c, L, bl], True), ([c, L, tl], False)]


def star_svg(cx, cy, r, light="#FFE9A8", dark="#C8922B", mono=None) -> str:
    out = []
    for pts, lit in star_facets(cx, cy, r):
        fill = mono or (light if lit else dark)
        out.append(f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in pts)}" fill="{fill}"/>')
    return "".join(out)


def emblem_svg(cx, cy, r, ring=C["arcane"], mono=None) -> str:
    """Emblema: cristal + órbita arcana com quatro marcas (versão de 64 px para cima)."""
    rr = r * .86
    marks = "".join(f'<circle cx="{cx + dx * rr:.2f}" cy="{cy + dy * rr:.2f}" r="{r * .045:.2f}" fill="{mono or C["gold"]}"/>' for dx, dy in ((.707, -.707), (.707, .707), (-.707, .707), (-.707, -.707)))
    return (f'<circle cx="{cx}" cy="{cy}" r="{rr:.2f}" fill="none" stroke="{mono or ring}" stroke-width="{r * .035:.2f}" opacity="{1 if mono else .9}"/>{marks}'
            + star_svg(cx, cy, r * .78, mono=mono))


def svg(w, h, body, defs="", bg=None) -> str:
    rect = f'<rect width="{w}" height="{h}" fill="{bg}"/>' if bg else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><defs>{GOLD_GRAD}{defs}</defs>{rect}{body}</svg>\n'


def wordmark(cx, y, size, fill, sub_fill, sub=True, tag=None, tag_fill=None) -> tuple[str, float]:
    d, wd = text_path("AETHERIA", "CinzelDecorative-Bold.woff", size, cx, y, track=size * .06)
    body = f'<path d="{d}" fill="{fill}"/>'
    if sub:
        ds, _ = text_path("THE INTELLIGENT REALM", "Cinzel-Variable.woff", size * .24, cx, y + size * .5, track=size * .055, wght=600)
        body += f'<path d="{ds}" fill="{sub_fill}"/>'
    if tag:
        dt, _ = text_path(tag, "CormorantGaramond-Italic-Variable.woff", size * .3, cx, y + size * .92, track=size * .004, wght=500)
        body += f'<path d="{dt}" fill="{tag_fill or sub_fill}"/>'
    return body, wd


TAG = "Where every token has a purpose."
THEMES = {  # nome: (preenchimento do wordmark, subtítulo, tagline, anel, cristal monocromático)
    "dark": ("url(#gold)", C["white"], "#C9C2F0", C["arcane"], None),
    "light": (C["arcana"], C["arcane"], C["arcana"], C["arcane"], None),
    "mono-white": (C["white"], C["white"], C["white"], C["white"], C["white"]),
    "mono-dark": (C["night"], C["night"], C["night"], C["night"], C["night"]),
}


def build_svgs() -> list[str]:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {}
    files["aetheria-symbol.svg"] = svg(64, 64, star_svg(32, 32, 30))
    files["aetheria-emblem.svg"] = svg(128, 128, emblem_svg(64, 64, 60))
    for t, (wf, sf, tf, ring, mono) in THEMES.items():
        body, wd = wordmark(400, 118, 120, wf, sf)
        files[f"aetheria-wordmark-{t}.svg"] = svg(800, 196, body)
        # horizontal: emblema à esquerda, wordmark e subtítulo à direita
        d, wd = text_path("AETHERIA", "CinzelDecorative-Bold.woff", 96, 0, 0, track=96 * .06)
        x0 = 196
        hb, _ = wordmark(x0 + wd / 2, 112, 96, wf, sf)
        files[f"aetheria-horizontal-{t}.svg"] = svg(int(x0 + wd + 24), 180, emblem_svg(88, 88, 76, ring=ring, mono=mono) + hb)
        # vertical: emblema, wordmark, subtítulo e tagline centrados
        vb, _ = wordmark(360, 322, 92, wf, sf, tag=TAG, tag_fill=tf)
        files[f"aetheria-vertical-{t}.svg"] = svg(720, 440, emblem_svg(360, 130, 110, ring=ring, mono=mono) + vb)
    fav = f'<rect x="1" y="1" width="62" height="62" rx="14" fill="{C["night"]}"/><rect x="1" y="1" width="62" height="62" rx="14" fill="none" stroke="{C["arcana"]}" stroke-width="2"/>' + star_svg(32, 32, 25)
    files["favicon.svg"] = svg(64, 64, fav)
    glow = '<radialGradient id="glow"><stop offset="0" stop-color="#6A3DF0" stop-opacity=".85"/><stop offset="1" stop-color="#6A3DF0" stop-opacity="0"/></radialGradient>' \
           '<linearGradient id="realm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#32175F"/><stop offset="1" stop-color="#0D1230"/></linearGradient>'
    files["app-icon.svg"] = svg(512, 512, '<rect width="512" height="512" rx="112" fill="url(#realm)"/><circle cx="256" cy="256" r="210" fill="url(#glow)"/>'
                                + emblem_svg(256, 256, 200), defs=glow)
    files["social-avatar.svg"] = svg(400, 400, '<rect width="400" height="400" fill="url(#realm)"/><circle cx="200" cy="200" r="170" fill="url(#glow)"/>' + emblem_svg(200, 200, 150), defs=glow)
    # banner 1280x640 (prévia social do GitHub): céu do reino, emblema, wordmark, tagline e os três pilares
    stars = "".join(f'<circle cx="{(i * 397) % 1280}" cy="{(i * 211) % 420}" r="{.8 + (i % 3) * .5}" fill="#F9FBFF" opacity="{.25 + (i % 5) * .12:.2f}"/>' for i in range(90))
    bb, _ = wordmark(640, 360, 132, "url(#gold)", C["white"], tag=TAG, tag_fill="#E2DCFF")
    pills = ""
    for i, (name, word, col) in enumerate((("MERLYN", "INTELLIGENCE", C["arcane"]), ("FORGE", "EFFICIENCY", C["bronze"]), ("AELYN", "TRUST", C["emerald"]))):
        x = 640 + (i - 1) * 340
        dn, tw = text_path(f"{name} · {word}", "Cinzel-Variable.woff", 16, x, 553, track=1.6, wght=700)
        pills += (f'<rect x="{x - tw / 2 - 24:.1f}" y="526" width="{tw + 48:.1f}" height="40" rx="20" fill="#0D1230" fill-opacity=".75" stroke="{col}" stroke-width="2"/>'
                  f'<path d="{dn}" fill="{C["white"]}"/>')
    sky = '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0D1230"/><stop offset=".55" stop-color="#32175F"/><stop offset="1" stop-color="#0D1230"/></linearGradient>' + glow
    files["banner.svg"] = svg(1280, 640, f'<rect width="1280" height="640" fill="url(#sky)"/>{stars}<ellipse cx="640" cy="150" rx="260" ry="130" fill="url(#glow)"/>'
                              + emblem_svg(640, 150, 104) + bb + pills, defs=sky)
    for n, s in files.items():
        (OUT / n).write_text(s, encoding="utf-8")
    (REALM / "favicon.svg").write_text(files["favicon.svg"], encoding="utf-8")
    (REALM / "icons.svg").write_text(BI.sprite(), encoding="utf-8")
    return list(files)


# ---------- rasterização ----------
def _poly_png(size: int, path: Path, bg=True, ss=8) -> None:
    S = size * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(im)
    if bg:
        g.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * .22), fill=C["night"], outline=C["arcana"], width=max(1, S // 32))
    r = S * (25 / 64 if bg else .47)
    for pts, lit in star_facets(S / 2, S / 2, r):
        g.polygon(pts, fill="#FFE9A8" if lit else "#C8922B")
    im.resize((size, size), Image.LANCZOS).save(path)


def _pixel_png(path: Path, scale: int = 1) -> None:
    rows, pal = BI.PIXEL["aetheria"]
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), Image.new("RGB", (1, 1), pal[ch]).getpixel((0, 0)) + (255,))
    im.resize((16 * scale, 16 * scale), Image.NEAREST).save(path)


def _app_icon_png(size: int, path: Path) -> None:
    S = size * 4
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    a, b = Image.new("RGB", (1, 1), C["arcana"]).getpixel((0, 0)), Image.new("RGB", (1, 1), C["night"]).getpixel((0, 0))
    gp = grad.load()
    for y in range(S):
        for x in range(0, S, 4):
            t = (x + y) / (2 * S)
            col = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
            for k in range(4):
                gp[x + k, y] = col
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * .22), fill=255)
    base.paste(grad, (0, 0), mask)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((S * .14, S * .14, S * .86, S * .86), fill=(106, 61, 240, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(S * .08))
    base = Image.alpha_composite(base, Image.composite(glow, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask))
    g = ImageDraw.Draw(base)
    rr = S * .5 * .78 * .86
    g.ellipse((S / 2 - rr, S / 2 - rr, S / 2 + rr, S / 2 + rr), outline=C["arcane"], width=max(2, int(S * .012)))
    for pts, lit in star_facets(S / 2, S / 2, S * .5 * .78 * .78):
        g.polygon(pts, fill="#FFE9A8" if lit else "#C8922B")
    base.resize((size, size), Image.LANCZOS).save(path)


def _browser() -> Path | None:
    pf, pf86 = os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")
    for p in (Path(pf86) / "Microsoft/Edge/Application/msedge.exe", Path(pf) / "Microsoft/Edge/Application/msedge.exe", Path(pf) / "Google/Chrome/Application/chrome.exe"):
        if p.exists():
            return p
    return None


def shot(url: str, w: int, h: int, out: Path, budget: int = 3000) -> bool:
    exe = _browser()
    if not exe:
        print(f"sem navegador Chromium: {out.name} não gerado")
        return False
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([str(exe), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={prof}", f"--window-size={w},{h}",
                        f"--virtual-time-budget={budget}", f"--screenshot={out}", url], capture_output=True, timeout=180)
    return out.exists()


def build_pngs() -> None:
    _pixel_png(OUT / "favicon-16.png")
    _pixel_png(OUT / "aetheria-pixel-x8.png", 8)
    _poly_png(32, OUT / "favicon-32.png")
    _poly_png(64, OUT / "favicon-64.png")
    _app_icon_png(512, OUT / "app-icon-512.png")
    _app_icon_png(180, OUT / "app-icon-180.png")
    for name, w, h in (("banner", 1280, 640), ("social-avatar", 400, 400)):
        shot((OUT / f"{name}.svg").as_uri(), w, h, OUT / f"{name}.png")


if __name__ == "__main__":
    for n in build_svgs():
        print("svg", n)
    build_pngs()
    print(*sorted(p.name for p in OUT.glob("*.png")), sep="\n")
