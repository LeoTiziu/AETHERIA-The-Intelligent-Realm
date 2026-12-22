"""Gera os sprites em pixel art dos guardiões de Aetheria (desenhados pixel a pixel em código, 1x), em folhas horizontais de quadros.

Saídas em realm/img/sprites/: <heroi>_idle.png (4 quadros: respiração e piscada) e <heroi>_act.png (6 quadros: ação própria),
mais preview_x6.png para conferência. Tamanho do quadro: 32×40 px (escalado no navegador com image-rendering: pixelated).
MERLYN conjura com o cajado; FORGE martela faíscas; AELYN dispara uma flecha.
"""
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 32, 40
OUT = Path(__file__).resolve().parents[1] / "realm" / "img" / "sprites"
OUT.mkdir(parents=True, exist_ok=True)
T = (0, 0, 0, 0)


def hx(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


class P:
    def __init__(self):
        self.im = Image.new("RGBA", (W, H), T)
        self.d = ImageDraw.Draw(self.im)

    def r(self, x, y, w, h, c):
        if w > 0 and h > 0:
            self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=hx(c) if isinstance(c, str) else c)

    def p(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.im.putpixel((x, y), hx(c) if isinstance(c, str) else c)

    def row(self, y, x0, x1, c):
        self.r(x0, y, x1 - x0 + 1, 1, c)

    def outline(self, c="#120d24"):
        src = self.im.copy()
        px = src.load()
        for y in range(H):
            for x in range(W):
                if px[x, y][3] == 0 and any(0 <= x + dx < W and 0 <= y + dy < H and px[x + dx, y + dy][3] > 0 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    self.im.putpixel((x, y), hx(c))
        return self


# ------------------------------------------------------------------ MERLYN
def merlyn(bob=0, blink=False, gem="#ff7ad9", raise_=0, sparks=()):
    s = P()
    y = bob
    purple, purple_d, gold, skin, skin_d, beard, beard_d, robe, robe_d = "#6b35a0", "#43206b", "#e0b53a", "#f1c27d", "#d79c62", "#f4f1ea", "#c8c3b8", "#5b2c83", "#3c1b5a"
    # cajado (atrás da mão)
    sx = 25
    s.r(sx, 7 - raise_ + y, 2, 31 - (7 - raise_), "#7a4a21")
    s.r(sx - 1, 6 - raise_ + y, 4, 2, "#a8742f")
    s.r(sx, 3 - raise_ + y, 2, 3, gem)
    s.p(sx - 1, 4 - raise_ + y, gem)
    s.p(sx + 2, 4 - raise_ + y, gem)
    s.p(sx, 2 - raise_ + y, "#ffffff")
    # chapéu
    for i, (a, b) in enumerate([(14, 15), (14, 16), (13, 16), (13, 17), (12, 17), (12, 18), (11, 18), (11, 19), (10, 19), (10, 20)]):
        s.row(1 + i + y, a, b, purple if i % 4 else purple_d)
    s.p(15, 0 + y, purple_d)
    s.p(16, 0 + y, purple_d)
    s.row(8 + y, 11, 19, gold)
    s.p(14, 5 + y, gold)
    s.p(15, 4 + y, gold)
    s.p(16, 5 + y, gold)
    s.row(11 + y, 6, 24, purple_d)
    s.row(12 + y, 7, 23, purple)
    # rosto
    s.r(11, 13 + y, 10, 4, skin)
    s.r(10, 13 + y, 1, 2, beard)
    s.r(21, 13 + y, 1, 2, beard)
    s.row(13 + y, 11, 20, beard_d)
    if blink:
        s.row(14 + y, 13, 14, skin_d)
        s.row(14 + y, 17, 18, skin_d)
    else:
        s.p(13, 14 + y, "#1b1b2f"), s.p(14, 14 + y, "#6ea2ff"), s.p(17, 14 + y, "#6ea2ff"), s.p(18, 14 + y, "#1b1b2f")
    s.r(15, 15 + y, 2, 1, skin_d)
    # barba
    for i, (a, b) in enumerate([(10, 21), (10, 21), (11, 20), (11, 20), (12, 19), (13, 18), (14, 17)]):
        s.row(17 + i + y, a, b, beard if i % 3 else beard_d)
    s.row(17 + y, 14, 17, "#e9e3d6")
    # manto
    for i in range(13):
        a, b = 8 - i // 4, 23 + i // 4
        s.row(24 + i + y if 24 + i + y < 38 else 37, a, b, robe if (i % 5) else robe_d)
    s.r(15, 24 + y, 2, 13, gold)
    s.row(30 + y, 9, 22, "#2a1a12")
    s.p(15, 30 + y, gold), s.p(16, 30 + y, gold)
    # braço e mão no cajado
    s.r(21, 21 + y - raise_ // 2, 4, 3, robe_d)
    s.r(24, 20 + y - raise_ // 2, 3, 3, skin)
    s.r(6, 23 + y, 3, 6, robe_d)
    s.r(6, 29 + y, 3, 2, skin)
    # pés
    s.r(10, 38, 4, 2, "#2a1a12")
    s.r(18, 38, 4, 2, "#2a1a12")
    for (px, py, c) in sparks:
        s.p(px, py, c)
    return s.outline().im


# ------------------------------------------------------------------ FORGE
def forge(bob=0, blink=False, hammer=0, sparks=()):
    s = P()
    y = bob + 4
    hair, hair_d, skin, skin_d, tunic, tunic_d, leather, metal, metal_d = "#d0602a", "#8a3412", "#f0b98a", "#c98a5c", "#7b4a26", "#5a3418", "#4a2a14", "#c9d1dc", "#7f8a99"
    # martelo (posição por quadro)
    hx_, hy = [(26, 8), (27, 5), (26, 10), (22, 18), (24, 16), (26, 12)][hammer]
    s.r(hx_, hy + y, 2, 11, "#8a5a2b")
    s.r(hx_ - 2, hy - 2 + y, 6, 4, metal)
    s.row(hy - 2 + y, hx_ - 2, hx_ + 3, "#e7edf5")
    s.r(hx_ - 2, hy + 1 + y, 6, 1, metal_d)
    # cabeça e óculos
    s.r(9, 6 + y, 14, 3, hair_d)
    s.r(8, 9 + y, 16, 7, skin)
    s.row(10 + y, 8, 23, leather)
    s.r(10, 9 + y, 4, 3, "#9ad7ff"), s.r(18, 9 + y, 4, 3, "#9ad7ff")
    s.r(11, 10 + y, 2, 1, "#ffffff"), s.r(19, 10 + y, 2, 1, "#ffffff")
    if blink:
        s.row(13 + y, 11, 12, skin_d), s.row(13 + y, 19, 20, skin_d)
    else:
        s.p(12, 13 + y, "#1b1b2f"), s.p(19, 13 + y, "#1b1b2f")
    s.row(12 + y, 10, 13, hair_d), s.row(12 + y, 18, 21, hair_d)
    s.r(15, 13 + y, 2, 2, skin_d)
    # barba enorme
    for i, (a, b) in enumerate([(7, 24), (6, 25), (6, 25), (7, 24), (8, 23), (9, 22), (10, 21), (12, 19)]):
        s.row(15 + i + y, a, b, hair if i % 3 else hair_d)
    s.row(16 + y, 13, 18, "#a94416")
    # corpo
    s.r(5, 22 + y, 22, 8, tunic)
    s.r(5, 22 + y, 3, 8, tunic_d), s.r(24, 22 + y, 3, 8, tunic_d)
    s.r(4, 24 + y, 4, 6, skin), s.r(24, 24 + y, 4, 5, skin)
    s.r(4, 26 + y, 4, 2, leather), s.r(24, 26 + y, 4, 2, leather)
    s.row(29 + y, 6, 25, leather)
    s.r(14, 29 + y, 4, 2, "#e0b53a")
    s.r(7, 31 + y, 7, 4, tunic_d), s.r(18, 31 + y, 7, 4, tunic_d)
    s.r(6, 35, 8, 3, "#2a1a12"), s.r(18, 35, 8, 3, "#2a1a12")
    for (px, py, c) in sparks:
        s.p(px, py, c)
    return s.outline().im


# ------------------------------------------------------------------ AELYN
def aelyn(bob=0, blink=False, draw=0, arrow_x=None, leaves=()):
    s = P()
    y = bob
    hair, hair_d, skin, skin_d, cloak, cloak_d, tunic, gold, bow = "#efe6c8", "#b9ae8a", "#f1c9a0", "#cf9e73", "#1f6b4a", "#134631", "#26392c", "#e0b53a", "#9a6a35"
    # capa atrás
    for i in range(22):
        a, b = 8 - i // 6, 23 + i // 6
        s.row(14 + i + y, a, b, cloak_d if i % 4 else cloak)
    # cabeça e cabelo
    s.r(11, 3 + y, 10, 3, hair)
    s.r(10, 5 + y, 12, 8, hair)
    s.r(12, 6 + y, 8, 7, skin)
    s.p(9, 8 + y, skin), s.p(8, 7 + y, skin), s.p(22, 8 + y, skin), s.p(23, 7 + y, skin)
    s.row(6 + y, 12, 19, hair_d)
    if blink:
        s.row(9 + y, 13, 14, skin_d), s.row(9 + y, 17, 18, skin_d)
    else:
        s.p(14, 9 + y, "#2a6b4a"), s.p(17, 9 + y, "#2a6b4a"), s.p(13, 9 + y, "#1b1b2f"), s.p(18, 9 + y, "#1b1b2f")
    s.r(15, 11 + y, 2, 1, skin_d)
    s.r(10, 12 + y, 2, 12, hair_d)
    for k in range(4):
        s.p(10 + (k % 2), 13 + k * 3 + y, hair)
    s.r(12, 13 + y, 8, 2, skin)
    # corpo e capa frontal
    s.r(11, 15 + y, 10, 12, tunic)
    s.r(9, 15 + y, 3, 18, cloak), s.r(20, 15 + y, 3, 18, cloak)
    s.r(15, 16 + y, 2, 2, gold)
    s.row(25 + y, 11, 20, "#5a3418")
    s.p(15, 25 + y, gold), s.p(16, 25 + y, gold)
    s.r(12, 27 + y, 3, 9, "#2b2a3d"), s.r(17, 27 + y, 3, 9, "#2b2a3d")
    s.r(11, 36, 4, 3, "#4a2a14"), s.r(17, 36, 4, 3, "#4a2a14")
    # arco
    if draw == 0:
        for k in range(14):
            s.p(24 + (1 if 3 < k < 10 else 0), 10 + k + y, bow)
        s.r(21, 18 + y, 3, 2, skin)
    else:
        pull = [0, 1, 3, 5, 5, 1][draw]
        for k in range(16):
            s.p(26 + (1 if 4 < k < 11 else 0), 9 + k + y, bow)
        for k in range(16):
            yy = 9 + k + y
            xx = 26 - (pull if 4 < k < 11 else max(0, pull - abs(k - 7) // 2))
            s.p(xx, yy, "#e9e2c8")
        s.r(25, 16 + y, 3, 2, skin)
        if draw in (2, 3, 4):
            s.row(16 + y, 26 - pull - 6, 27, "#d8c08a")
            s.p(28, 16 + y, "#c9d1dc")
    if arrow_x is not None:
        s.row(16 + y, arrow_x, min(W - 1, arrow_x + 5), "#d8c08a")
        s.p(min(W - 1, arrow_x + 6), 16 + y, "#c9d1dc")
    for (px, py, c) in leaves:
        s.p(px, py, c)
    return s.outline().im


def sheet(frames):
    sh = Image.new("RGBA", (W * len(frames), H), T)
    for i, f in enumerate(frames):
        sh.paste(f, (i * W, 0))
    return sh


def main():
    gems = ["#ff7ad9", "#ff9ae6", "#ffd1f3", "#ff9ae6"]
    sp = lambda n: [(24 + dx, 2 + dy, c) for dx, dy, c in n]  # noqa: E731
    out = {
        "merlyn_idle": [merlyn(0, False, gems[0]), merlyn(0, False, gems[1]), merlyn(1, False, gems[2]), merlyn(1, True, gems[3])],
        "merlyn_act": [merlyn(0, False, "#ffd1f3", 1), merlyn(0, False, "#ffffff", 3, sp([(-2, 0, "#f0d27a"), (4, 1, "#ff7ad9")])),
                       merlyn(0, False, "#ffffff", 4, sp([(-3, -1, "#f0d27a"), (5, 0, "#ff7ad9"), (0, -2, "#ffffff"), (-4, 3, "#a46be0")])),
                       merlyn(0, False, "#ffd1f3", 4, sp([(-5, -2, "#f0d27a"), (6, -1, "#ff7ad9"), (1, -3, "#ffffff"), (-5, 4, "#a46be0"), (6, 4, "#6ea2ff")])),
                       merlyn(0, False, "#ff9ae6", 2, sp([(-6, 2, "#f0d27a"), (6, 5, "#a46be0")])), merlyn(0, False, "#ff7ad9", 0)],
        "forge_idle": [forge(0, False, 0), forge(0, False, 0), forge(1, False, 0), forge(1, True, 0)],
        "forge_act": [forge(0, False, 1), forge(0, False, 2), forge(0, False, 3, [(20, 36, "#ffd36b"), (23, 35, "#ff8a3d"), (25, 37, "#ffd36b")]),
                      forge(0, False, 4, [(18, 33, "#ff8a3d"), (21, 31, "#ffd36b"), (27, 32, "#ffffff"), (29, 35, "#ff8a3d")]),
                      forge(0, False, 5, [(17, 30, "#ffd36b"), (29, 29, "#ff8a3d")]), forge(0, False, 0)],
        "aelyn_idle": [aelyn(0), aelyn(0), aelyn(1), aelyn(1, True)],
        "aelyn_act": [aelyn(0, False, 1), aelyn(0, False, 2), aelyn(0, False, 3), aelyn(0, False, 4, None, [(4, 10, "#3fbf86"), (6, 20, "#9ff0c8")]),
                      aelyn(0, False, 5, 26, [(3, 14, "#3fbf86"), (5, 26, "#9ff0c8")]), aelyn(0, False, 0, None, [(2, 18, "#3fbf86")])],
    }
    prev = Image.new("RGBA", (W * 6 * 6, H * 6 * 6), (24, 18, 48, 255))
    for row, (name, frames) in enumerate(out.items()):
        sh = sheet(frames)
        sh.save(OUT / f"{name}.png")
        big = sh.resize((sh.width * 6, sh.height * 6), Image.NEAREST)
        prev.paste(big, (0, row * H * 6), big)
    prev.save(OUT / "preview_x6.png")
    print("ok", list(out))


if __name__ == "__main__":
    main()
