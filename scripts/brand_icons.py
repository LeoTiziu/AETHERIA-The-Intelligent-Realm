"""Sistema de ícones AETHERIA: cada ícone existe em line-art premium (grade 24, traço 1,5, currentColor) e em pixel-art 16-bit (grade 16x16).
Fonte única dos dois conjuntos; build_brand.py grava realm/icons.svg e o brand board lê de lá."""
import math

# ---------- paleta oficial ----------
C = {"arcane": "#6A3DF0", "arcana": "#32175F", "celestial": "#2E7BFF", "gold": "#F7C24D", "green": "#1F7A4E", "emerald": "#55C878",
     "bronze": "#B86832", "cyan": "#35CFEA", "white": "#F9FBFF", "night": "#0D1230"}
# tons derivados (só sombreado de pixel-art e prata da AELYN)
D = {"gold_d": "#C8922B", "silver": "#C9D3E6", "arcane_l": "#9C7BFF", "bronze_d": "#7E4420", "green_d": "#123F2A", "cyan_d": "#1B7F95"}


def gear(cx, cy, ro, ri, n, hole):
    """Engrenagem: contorno com n dentes + furo central (caminho SVG)."""
    pts = []
    for k in range(n):
        a0 = 2 * math.pi * k / n
        for da, r in ((-.20, ri), (-.12, ro), (.12, ro), (.20, ri)):
            a = a0 + da * 2 * math.pi / n * 2.2
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d = "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in pts) + "Z"
    return d + f"M{cx + hole} {cy}a{hole} {hole} 0 1 0 {-2 * hole} 0a{hole} {hole} 0 1 0 {2 * hole} 0Z"


STAR = "M12 2.5 13.9 10.1 21.5 12 13.9 13.9 12 21.5 10.1 13.9 2.5 12 10.1 10.1Z"
SHIELD = "M12 3 19 5.6v5.9c0 4.4-2.9 7.7-7 9.5-4.1-1.8-7-5.1-7-9.5V5.6Z"
LINE = {  # id: (rótulo, caminhos)
    "aetheria": ("AETHERIA", [STAR, "M18.5 3.5v3M17 5h3"]),
    "merlyn": ("MERLYN", ["M3 19.5h18", "M6 19.5 11.2 4.4a.9.9 0 0 1 1.7.1L18 19.5", "M7.6 15.5h8.8", "M12 9.6l.6 1.3 1.3.6-1.3.6-.6 1.3-.6-1.3-1.3-.6 1.3-.6Z"]),
    "forge": ("FORGE", [gear(12, 12, 9, 6.6, 8, 2.6)]),
    "aelyn": ("AELYN", [SHIELD, "M12 9v8M12 12.5 9.5 10M12 12.5l2.5-2.5"]),
    "tower": ("Arcane Tower", ["M5 21h14", "M7.5 21V9.5h9V21", "M6.5 9.5 12 3l5.5 6.5", "M12 3V1.5", "M11 13.5h2V16h-2z", "M10.5 21v-2.5a1.5 1.5 0 0 1 3 0V21"]),
    "the-forge": ("The Forge", ["M14 4.5l4.8 4.8-2 2L12 6.5z", "M13 9.5 4.5 18a1.4 1.4 0 0 0 2 2l8.5-8.5", gear(18, 18, 3.6, 2.5, 6, 1)]),
    "watch": ("Emerald Watch", [SHIELD, "M12 17c-2.8-1.7-3-5.7 0-8.6 3 2.9 2.8 6.9 0 8.6Zm0 0v-5.5"]),
    "observatory": ("Aether Observatory", ["M3.2 14.3 14.6 7.7l1.9 3.3-11.4 6.6z", "M15.4 6.4l3.5-2 2.6 4.5-3.5 2", "M10 15.5 7 21.5M11 15.5l3 6M10.5 15.5v6"]),
    "archives": ("The Archives", ["M12 6.5C10 5 7 4.5 3.5 5v13c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5V5C17 4.5 14 5 12 6.5Zm0 0v13", "M6 8.5c1.5-.1 2.8.1 3.8.6M6 11.5c1.5-.1 2.8.1 3.8.6M14.2 9.1c1-.5 2.3-.7 3.8-.6"]),
    "labs": ("MORSM Labs", ["M9.5 3h5", "M10.2 3v6.1L4.9 18.2A1.9 1.9 0 0 0 6.6 21h10.8a1.9 1.9 0 0 0 1.7-2.8L13.8 9.1V3", "M7.2 15h9.6", "M11 18h.01M14 17.5h.01"]),
    "adaptive": ("Adaptive", ["M12 7.8 14.8 12 12 16.2 9.2 12Z", "M19.5 12a7.5 7.5 0 0 1-12.6 5.5", "M4.5 12a7.5 7.5 0 0 1 12.6-5.5", "M17.4 3.4v3.3h-3.3", "M6.6 20.6v-3.3h3.3"]),
    "telemetry": ("Telemetria", ["M4 4v16h16", "M7.5 15.5l3.5-4.2 3 2.6 5-6.4", "M19 7.5h.01"]),
    "champion": ("Champion–Challenger", ["M7 4l.9 2.1L10 7l-2.1.9L7 10l-.9-2.1L4 7l2.1-.9Z", "M17 14l.9 2.1L20 17l-2.1.9L17 20l-.9-2.1L14 17l2.1-.9Z",
                                        "M11 5.2a8 8 0 0 1 7.6 6.3", "M13 18.8a8 8 0 0 1-7.6-6.3", "M20 9.8l-1.4 1.9-1.9-1.4", "M4 14.2l1.4-1.9 1.9 1.4"]),
    "safe": ("Safe", [SHIELD, "M8.7 12.2l2.3 2.3 4.4-4.6"]),
    "ood": ("OOD", ["M12 3.5 21 19.5H3Z", "M12 9.2v5", "M12 16.8l.7.7-.7.7-.7-.7Z", "M2.5 22h2M7 22h2M11.5 22h1M15 22h2M19.5 22h2"]),
    "tokens": ("Tokens", ["M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 1 0 0-17Z", "M12 7.8 15 12l-3 4.2L9 12Z"]),
    "context": ("Context", ["M12 3.5 21 8l-9 4.5L3 8Z", "M3 12l9 4.5 9-4.5", "M3 16l9 4.5 9-4.5"]),
    "recovery": ("Recovery", ["M5 4.5h11.5a1.5 1.5 0 0 1 1.5 1.5v14H6.5A1.5 1.5 0 0 1 5 18.5Z", "M5 18.5A1.5 1.5 0 0 1 6.5 17H18", "M14.5 8.5H10.5a2 2 0 0 0 0 4H13", "M11.8 6.8 10 8.5l1.8 1.7"]),
}
TINT = {"aetheria": C["gold"], "merlyn": C["arcane"], "forge": C["bronze"], "aelyn": C["emerald"], "tower": C["arcane"], "the-forge": C["bronze"], "watch": C["emerald"],
        "observatory": C["celestial"], "archives": C["gold"], "labs": C["cyan"], "adaptive": C["arcane"], "telemetry": C["cyan"], "champion": C["gold"],
        "safe": C["emerald"], "ood": C["gold"], "tokens": C["gold"], "context": C["celestial"], "recovery": C["celestial"]}


def _star_px():
    hw = [7, 4, 3, 2, 2, 1, 1, 0]  # meia-largura por distância ao centro (linhas 7/8 = 0)
    rows = []
    for y in range(16):
        d = int(abs(y - 7.5))
        r = ""
        for x in range(16):
            sx, sy = x - 7.5, y - 7.5
            if abs(sx) > hw[d]:
                r += "."
            elif abs(sx) < 1 and abs(sy) < 1:
                r += "*"
            else:  # oito facetas em cata-vento, claras e escuras alternadas
                light = (sx < 0) if (abs(sy) >= abs(sx) and sy < 0) else (sx > 0) if abs(sy) >= abs(sx) else (sy < 0) if sx > 0 else (sy > 0)
                r += "+" if light else "#"
        rows.append(r)
    return rows


def _gear_px(hammer=False):
    cx, cy, s = (10.5, 10.5, .62) if hammer else (7.5, 7.5, 1.0)
    rows = []
    for y in range(16):
        r = ""
        for x in range(16):
            dx, dy = (x - cx) / s, (y - cy) / s
            rr, a = math.hypot(dx, dy), math.atan2(dy, dx)
            tooth = math.cos(8 * a) > .35
            if rr < 2.3:
                r += "."
            elif rr < 3.4:
                r += "+"
            elif rr < 5.6 or (tooth and rr < 7.6):
                r += "#"
            else:
                r += "."
        rows.append(list(r))
    if hammer:  # martelo: cabeça prateada no alto à esquerda, cabo de bronze em diagonal
        for y in range(1, 5):
            for x in range(1, 9):
                rows[y][x] = "o" if y == 4 else "*"
        for i in range(5):
            rows[5 + i][3 + i] = rows[5 + i][4 + i] = "h"
    return ["".join(r) for r in rows]


SH = ["................", "..############..", "..#oooooooooo#.."]
SH_END = ["...#oooooooo#...", "....#oooooo#....", ".....#oooo#.....", "......#oo#......", ".......##.......", "................"]
PIXEL = {  # id: (linhas 16x16, {símbolo: cor})
    "aetheria": (_star_px(), {"+": C["gold"], "#": D["gold_d"], "*": C["white"]}),
    "merlyn": (["................", "................", ".......##.......", ".......##.......", "......####......", "......#*##......", ".....##*###.....",
                ".....######.....", "....########....", "....###++###....", "...####++####...", "...++++++++++...", "..############..", ".##############.",
                "................", "................"], {"#": C["arcane"], "+": C["gold"], "*": D["arcane_l"]}),
    "forge": (_gear_px(), {"#": C["bronze"], "+": C["gold"]}),
    "aelyn": (SH + ["..#o*oo**oo*o#..", "..#oo*o**o*oo#..", "..#ooo****ooo#..", "..#oooo**oooo#..", "..#oooo**oooo#..", "..#oooo**oooo#..",
                    "...#ooo**ooo#..."] + SH_END, {"#": D["silver"], "o": C["green"], "*": C["emerald"]}),
    "tower": (["........++......", ".......#++......", ".......#........", "......###.......", ".....#####......", "....#######.....", ".....ooooo......",
               ".....oo*oo......", ".....oo*oo......", ".....ooooo......", "....ooooooo.....", "....oo*o*oo.....", "....ooooooo.....", "....ooo#ooo.....",
               "...oooo#oooo....", "................"], {"#": C["arcane"], "o": D["arcane_l"], "*": C["gold"], "+": C["gold"]}),
    "the-forge": (_gear_px(hammer=True), {"#": C["bronze"], "+": C["gold"], "*": D["silver"], "o": "#8C97AE", "h": D["bronze_d"]}),
    "watch": (SH + ["..#oooo**oooo#..", "..#ooo****ooo#..", "..#oo******oo#..", "..#oo**++**oo#..", "..#oo**++**oo#..", "..#ooo*++*ooo#..",
                    "...#ooo++ooo#..."] + SH_END, {"#": D["silver"], "o": C["green"], "*": C["emerald"], "+": D["green_d"]}),
    "observatory": (["................", "............**..", "..........#***..", "........####*#..", "......#######...", "....#######.....", "..######+#......",
                     ".####...+.......", ".##.....+.......", "........+.......", ".......o+o......", "......o.+.o.....", ".....o..+..o....", "....o...+...o...",
                     "...o....+....o..", "................"], {"#": C["celestial"], "*": C["cyan"], "+": C["gold"], "o": D["silver"]}),
    "archives": (["................", "................", "................", "..####....####..", ".#****#..#****#.", ".#*oo**##**oo*#.", ".#*ooo*##*ooo*#.",
                  ".#*****##*****#.", ".#*ooo*##*ooo*#.", ".#*****##*****#.", ".#*oo**##**oo*#.", ".#*****##*****#.", ".##****##****##.", "..############..",
                  "................", "................"], {"#": C["gold"], "*": C["white"], "o": D["silver"]}),
    "labs": (["................", ".....######.....", "......#**#......", "......#**#......", "......#**#......", ".....#****#.....", "....#******#....",
              "...#***+****#...", "..#**********#..", "..#oooooooooo#..", ".#oo+ooooo+ooo#.", ".#oooooooooooo#.", ".#oooooo+ooooo#.", "..############..",
              "................", "................"], {"#": D["silver"], "*": "#2A3566", "o": C["cyan"], "+": C["white"]}),
    "adaptive": (["................", ".....#####......", "...##.....##....", "..#.........#.#.", ".#.....+.....##.", ".#....+*+...###.", "#....+***+.....#",
                  "#...+*****+....#", "#....+***+.....#", ".###..+*+.....#.", ".##....+.....#..", ".#.#.........#..", "....##.....##...", "......#####.....",
                  "................", "................"], {"#": C["arcane"], "+": C["cyan"], "*": C["white"]}),
    "telemetry": (["................", "#...............", "#...........***.", "#...........***.", "#..........*....", "#.........*.....", "#....*...*......",
                   "#...*.*.*.......", "#..*...*........", "#.*.............", "#*..............", "#...............", "#..++..++..++...", "#..++..++..++...",
                   "################", "................"], {"#": D["silver"], "*": C["cyan"], "+": C["celestial"]}),
    "champion": (["................", "....+...........", "....+...###.....", "..+++++....#....", "....+.......#...", "....+........#..", ".............#..",
                  "............###.", ".###............", "..#.............", "..#.........*...", "...#........*...", "....#.....*****.", ".....###....*...",
                  "............*...", "................"], {"+": C["gold"], "*": D["silver"], "#": C["arcane"]}),
    "safe": (SH + ["..#oooooooooo#..", "..#oooooooo*o#..", "..#ooooooo*oo#..", "..#oooooo*ooo#..", "..#o*ooo*oooo#..", "..#oo*o*ooooo#..",
                   "...#oo*ooooo#..."] + SH_END, {"#": D["silver"], "o": C["green"], "*": C["emerald"]}),
    "ood": (["................", ".......##.......", "......#..#......", "......#++#......", ".....#.++.#.....", ".....#.++.#.....", "....#..++..#....",
             "....#..++..#....", "...#...++...#...", "...#........#...", "..#....++....#..", "..#....++....#..", ".#............#.", ".##############.",
             "................", "+.+.+.+.+.+.+.+."], {"#": C["gold"], "+": C["white"]}),
    "tokens": ([".....######.....", "...##++++++##...", "..#++++++++++#..", ".#+++++**+++++#.", ".#++++*oo*++++#.", "#++++*oooo*++++#", "#+++*oooooo*+++#",
                "#+++*oooooo*+++#", "#++++*oooo*++++#", ".#++++*oo*++++#.", ".#+++++**+++++#.", "..#++++++++++#..", "...##++++++##...", ".....######.....",
                "................", "................"], {"#": D["gold_d"], "+": C["gold"], "*": D["cyan_d"], "o": C["cyan"]}),
    "context": (["................", "................", "...##########...", "..#**********#..", "...##########...", "................", "...##########...",
                 "..#oooooooooo#..", "...##########...", "................", "...##########...", "..#++++++++++#..", "...##########...", "................",
                 "................", "................"], {"#": D["silver"], "*": C["gold"], "o": C["cyan"], "+": C["celestial"]}),
    "recovery": (["................", "..###########...", "..#*********#...", "..#*********#...", "..#**+******#...", "..#*++++++**#...", "..#**+****+*#...",
                  "..#*******+*#...", "..#**+++++**#...", "..#*********#...", "..#*********#...", "..#*********#...", "..###########...", "..#ooooooooo#...",
                  "...##########...", "................"], {"#": C["celestial"], "*": C["white"], "+": C["gold"], "o": D["silver"]}),
}


def check() -> None:
    assert set(LINE) == set(PIXEL) == set(TINT), "conjuntos line-art, pixel-art e cores devem ser idênticos"
    for k, (rows, pal) in PIXEL.items():
        assert len(rows) == 16 and all(len(r) == 16 for r in rows), f"{k}: grade 16x16"
        assert set("".join(rows)) - {"."} <= set(pal), f"{k}: símbolo sem cor"


def line_symbol(k: str) -> str:
    return f'<symbol id="i-{k}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">' + \
        "".join(f'<path d="{d}"/>' for d in LINE[k][1]) + "</symbol>"


def pixel_rects(k: str) -> str:
    rows, pal = PIXEL[k]
    out = []
    for y, row in enumerate(rows):
        x = 0
        while x < 16:
            ch = row[x]
            if ch == ".":
                x += 1
                continue
            x1 = x
            while x1 < 16 and row[x1] == ch:
                x1 += 1
            out.append(f'<rect x="{x}" y="{y}" width="{x1 - x}" height="1" fill="{pal[ch]}"/>')
            x = x1
    return "".join(out)


def pixel_symbol(k: str) -> str:
    return f'<symbol id="p-{k}" viewBox="0 0 16 16" shape-rendering="crispEdges">{pixel_rects(k)}</symbol>'


def sprite() -> str:
    check()
    body = "".join(line_symbol(k) + pixel_symbol(k) for k in LINE)
    return f'<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><!-- AETHERIA · ícones line-art (i-*) e pixel-art 16-bit (p-*) -->{body}</svg>\n'
