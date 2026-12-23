/* AETHERIA — cena em PIXEL ART (canvas de baixa resolução escalado sem suavização), na paleta oficial da marca. Sem imagens externas.
   O título do herói é texto (Cinzel Decorative); a fonte pixel da marca (Aether Pixel) fica em realm/fonts. */
"use strict";
(function () {
  const cv = document.getElementById("scene"); if (!cv) return;
  const g = cv.getContext("2d"); let W = 0, H = 0, mx = 0, sy = 0, t = 0;
  const RN = s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296;
  const px = (x, y, c, w = 1, h = 1) => { g.fillStyle = c; g.fillRect(Math.round(x), Math.round(y), w, h); };
  let stars = [], clouds = [], flies = [], motes = [], ridges = [], trees = [], flowers = [];

  function build() {
    const r = RN(20281222), cssW = cv.clientWidth || innerWidth, cssH = cv.clientHeight || 700;
    W = 320; H = Math.max(160, Math.round(W * cssH / cssW)); cv.width = W; cv.height = H;
    stars = Array.from({ length: 90 }, () => ({ x: r() * W, y: r() * H * .55, p: r() * 6.28, c: r() < .2 ? "#F7C24D" : "#F9FBFF" }));
    clouds = Array.from({ length: 5 }, (_, i) => ({ x: r() * W, y: 14 + r() * H * .22, s: .04 + r() * .06, w: 22 + r() * 24 }));
    flies = Array.from({ length: 26 }, () => ({ x: r() * W, y: H * .6 + r() * H * .3, p: r() * 6.28, v: .15 + r() * .2 }));
    motes = Array.from({ length: 34 }, () => ({ x: r() * W, y: r() * H, v: .06 + r() * .12, c: r() < .5 ? "#9C7BFF" : r() < .5 ? "#35CFEA" : "#F7C24D" }));
    const rid = (base, amp, step, seed) => { const q = RN(seed), a = []; let y = base; for (let x = 0; x <= W + step; x += step) { y = Math.max(base - amp, Math.min(base + amp, y + (q() - .5) * amp * 1.6)); a.push([x, y]); } return a; };
    const gy = Math.round(H * .84);
    ridges = [{ pts: rid(gy - 62, 26, 12, 7), c1: "#3A1E70", c2: "#32175F", sp: .1 }, { pts: rid(gy - 38, 22, 10, 11), c1: "#1E2F78", c2: "#182664", sp: .2 }, { pts: rid(gy - 18, 12, 8, 19), c1: "#123F4C", c2: "#0E3140", sp: .38 }];
    trees = Array.from({ length: 22 }, () => ({ x: r() * W, h: 12 + r() * 16, s: r() < .5 ? 0 : 1 }));
    flowers = Array.from({ length: 40 }, () => ({ x: r() * W, y: gy + 4 + r() * (H - gy - 6), c: ["#9C7BFF", "#F7C24D", "#35CFEA", "#F9FBFF"][(r() * 4) | 0] }));
    cv._gy = gy;
  }
  function castle(cx, base, s) {
    const body = "#1B1650", edge = "#32175F", roof = "#6A3DF0", lit = "#F7C24D";
    const rect = (x, y, w, h, c) => px(cx + x, base + y, c, w, h);
    rect(-22, -26, 44, 26, body); rect(-22, -26, 44, 2, edge);
    [-26, 18].forEach(x => { rect(x, -44, 10, 44, body); rect(x, -44, 10, 2, edge); for (let i = 0; i < 5; i++) rect(x + i * 2, -48, 1, 4, edge); });
    rect(-6, -58, 12, 58, body); rect(-6, -58, 12, 2, edge);
    for (let i = 0; i < 6; i++) { rect(-8 + i, -62 - i * 2, 16 - i * 2, 2, roof); }
    rect(0, -80, 1, 10, "#F7C24D"); rect(1, -80, 6, 3, "#6A3DF0");
    const blink = (n) => (Math.sin(t / 700 + n * 2.1) > -.55) ? lit : "#7A5A1E";
    rect(-1, -50, 2, 5, blink(0)); rect(-23, -36, 2, 4, blink(1)); rect(21, -36, 2, 4, blink(2)); rect(-12, -18, 2, 5, blink(3)); rect(10, -18, 2, 5, blink(4));
    rect(-3, -9, 6, 9, "#0D1230"); rect(-2, -10, 4, 1, "#0D1230");
  }
  function pine(x, base, h, tone) {
    const c1 = tone ? "#0b2a3a" : "#08202e", c2 = "#061620";
    for (let i = 0; i < h; i += 2) { const w = Math.max(1, Math.round((i / h) * 9) + 1); px(x - w, base - h + i, i % 4 ? c1 : c2, w * 2 + 1, 2); }
    px(x, base, "#2a1a12", 1, 3);
  }
  function frame(ts) {
    t = ts; const gy = cv._gy;
    // céu em faixas
    const bands = ["#0D1230", "#10153A", "#151744", "#1C1950", "#251B5C", "#2E1C66", "#3A2178"], bh = Math.ceil(gy / bands.length);
    bands.forEach((c, i) => px(0, i * bh, c, W, bh + 1));
    for (let i = 0; i < bands.length - 1; i++) for (let x = 0; x < W; x += 2) if ((x / 2 + i) % 2 === 0) px(x, (i + 1) * bh, bands[i + 1], 1, 1);   // tramado entre faixas
    stars.forEach(s => { const a = Math.sin(s.p + t / 600); if (a > -.3) px(s.x + mx * 2, s.y, s.c, 1, 1); if (a > .85) { px(s.x - 1 + mx * 2, s.y, s.c); px(s.x + 1 + mx * 2, s.y, s.c); px(s.x + mx * 2, s.y - 1, s.c); px(s.x + mx * 2, s.y + 1, s.c); } });
    // lua
    const mxp = W * .78 + mx * 3, myp = H * .2;
    [[22, "#2E1C66"], [18, "#4A2D9A"], [15, "#F7C24D"]].forEach(([r, c], i) => { for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) if (x * x + y * y <= r * r) px(mxp + x, myp + y, i === 2 ? c : (((x + y) & 1) ? c : "transparent")); });
    [[-4, -3, 3], [4, 2, 4], [-2, 6, 2], [6, -5, 2]].forEach(([dx, dy, r]) => { for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) if (x * x + y * y <= r * r * .6) px(mxp + dx + x, myp + dy + y, "#D9A43A"); });
    // nuvens
    clouds.forEach(c => { c.x += c.s; if (c.x > W + 30) c.x = -40; const y = c.y, x = c.x + mx * 4; px(x, y + 3, "#3A2A8A", c.w, 3); px(x + 4, y, "#4B37A8", c.w - 10, 3); px(x + 8, y - 3, "#5C46C4", c.w - 20, 3); });
    // cordilheiras + castelo
    ridges.forEach((rg, li) => {
      const off = mx * rg.sp * 14 + sy * rg.sp * .02;
      for (let i = 0; i < rg.pts.length - 1; i++) { const [x0, y0] = rg.pts[i], [x1, y1] = rg.pts[i + 1]; for (let x = x0; x < x1; x++) { const y = y0 + (y1 - y0) * ((x - x0) / (x1 - x0)); px(x + off, y, rg.c1, 1, 2); px(x + off, y + 2, rg.c2, 1, gy - y); } }
      if (li === 1) castle(Math.round(W * .62 + off), Math.round(rg.pts[Math.round(W * .62 / 10)][1] + 6), 1);
    });
    trees.forEach(tr => pine(Math.round(tr.x + mx * 10), gy + 2, tr.h, tr.s));
    // chão
    px(0, gy, "#123F2A", W, H - gy); px(0, gy, "#1F7A4E", W, 2); px(0, gy + 2, "#185E3C", W, 2);
    for (let x = 0; x < W; x += 3) { px(x, gy - 1 - ((x * 7) % 3 === 0 ? 1 : 0), "#55C878", 1, 1); }
    flowers.forEach((f, i) => { px(f.x, f.y, f.c, 2, 2); px(f.x, f.y + 2, "#1F7A4E", 1, 1); });
    // vaga-lumes e motes de Aether
    flies.forEach(f => { f.x += Math.sin(t / 900 + f.p) * .15 + f.v * .2; f.y += Math.cos(t / 700 + f.p) * .12; if (f.x > W) f.x = 0; if (Math.sin(t / 300 + f.p) > -.2) { px(f.x, f.y, "#FFF1C2"); px(f.x - 1, f.y, "rgba(247,194,77,.55)"); px(f.x + 1, f.y, "rgba(247,194,77,.55)"); } });
    motes.forEach(m => { m.y -= m.v; if (m.y < -2) { m.y = H + 2; m.x = Math.random() * W; } px(m.x + Math.sin(t / 800 + m.y / 9) * 2, m.y, m.c, 1, 1); });
    requestAnimationFrame(frame);
  }
  addEventListener("mousemove", e => { mx = e.clientX / innerWidth - .5; }, { passive: true });
  addEventListener("scroll", () => { sy = scrollY; }, { passive: true });
  addEventListener("resize", build); build(); requestAnimationFrame(frame);
})();
