/* AETHERIA — The Intelligent Realm · lógica do painel (vanilla JS, sem bibliotecas externas). Todos os números vêm de /api/*. */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NF = (v, d = 0) => (v == null || isNaN(v)) ? "—" : Number(v).toLocaleString("pt-BR", { maximumFractionDigits: d, minimumFractionDigits: d });
const PCT = (v, d = 1) => v == null ? "—" : NF(v, d) + " %";
const K = v => v == null ? "—" : Math.abs(v) >= 1e6 ? NF(v / 1e6, 1) + " M" : Math.abs(v) >= 1e3 ? NF(v / 1e3, 1) + " k" : NF(v);
const api = async (n, q = "") => { try { const r = await fetch(`/api/${n}${q}`); return r.ok ? r.json() : null; } catch { return null; } };
/* paleta oficial (docs/BRAND.md): MERLYN = Arcane Purple, FORGE = Forge Bronze, AELYN = Emerald Light; dados = Crystal Cyan / Celestial Blue */
const BRAND = { arcane: "#6A3DF0", gold: "#F7C24D", celestial: "#2E7BFF", cyan: "#35CFEA", emerald: "#55C878", green: "#1F7A4E", bronze: "#B86832", silver: "#8F98B8" };
const COLORS = { "merlyn-1": BRAND.arcane, "aelyn-1": BRAND.emerald, "forge-1": BRAND.bronze, "passthrough": BRAND.silver };
const ICON = (k, cls = "ico") => `<svg class="${cls}" aria-hidden="true"><use href="icons.svg#i-${k}"/></svg>`;
const AGENT_ICON = { "claude-code": "✴️", codex: "⌘", antigravity: "🪐", cli: "⌨️", api: "🔌", outro: "✨", replay: "📚", benchmark: "🧪" };
const S = {};

/* ---------------- céu: estrelas e partículas de Aether ---------------- */
(function sky() { if (document.getElementById("scene")) { document.getElementById("sky").style.display = "none"; return; }
  const c = $("#sky"), x = c.getContext("2d"); let W, H, stars = [], motes = [], mx = 0, my = 0;
  const size = () => { W = c.width = innerWidth * devicePixelRatio; H = c.height = innerHeight * devicePixelRatio; c.style.width = innerWidth + "px"; c.style.height = innerHeight + "px";
    stars = Array.from({ length: 220 }, () => ({ x: Math.random() * W, y: Math.random() * H, r: Math.random() * 1.4 + .2, p: Math.random() * 6.28 }));
    motes = Array.from({ length: 46 }, () => ({ x: Math.random() * W, y: Math.random() * H, r: Math.random() * 2.2 + .6, v: Math.random() * .35 + .1, h: Math.random() < .5 ? "247,194,77" : "106,61,240" })); };
  addEventListener("resize", size); addEventListener("mousemove", e => { mx = (e.clientX / innerWidth - .5); my = (e.clientY / innerHeight - .5); }); size();
  (function frame(t) {
    x.clearRect(0, 0, W, H);
    for (const s of stars) { const a = .35 + .65 * Math.abs(Math.sin(s.p + t / 1400)); x.fillStyle = `rgba(255,248,230,${a})`; x.beginPath(); x.arc(s.x + mx * 14, s.y + my * 10, s.r * devicePixelRatio, 0, 6.28); x.fill(); }
    for (const m of motes) { m.y -= m.v * devicePixelRatio; m.x += Math.sin((t / 1000) + m.y / 90) * .3; if (m.y < -10) { m.y = H + 10; m.x = Math.random() * W; }
      const g = x.createRadialGradient(m.x, m.y, 0, m.x, m.y, m.r * 6 * devicePixelRatio); g.addColorStop(0, `rgba(${m.h},.9)`); g.addColorStop(1, `rgba(${m.h},0)`);
      x.fillStyle = g; x.beginPath(); x.arc(m.x, m.y, m.r * 6 * devicePixelRatio, 0, 6.28); x.fill(); }
    requestAnimationFrame(frame);
  })(0);
})();

/* ---------------- herói ---------------- */
function hero() { stage(); }
const SP = (k, cls = "", extra = "") => `<div class="sprite ${k} ${cls}" ${extra} role="img" aria-label="${HEROES[k].name}"></div>`;
function stage() {
  const keys = Object.keys(HEROES), vars = { merlyn: BRAND.arcane, forge: BRAND.bronze, aelyn: BRAND.emerald };
  $("#stage").innerHTML = keys.map((k, i) => `<div class="actor" data-open="${k}" tabindex="0" style="--c:${vars[k]}" data-k="${k}">${SP(k, "s5", `style="animation-delay:${i * .2}s"`)}<div class="shadow"></div><div class="plate">${HEROES[k].name}</div></div>`).join("");
  $$(".actor").forEach(a => {
    const sp = $(".sprite", a), on = () => sp.classList.add("act"), off = () => sp.classList.remove("act");
    a.addEventListener("mouseenter", on); a.addEventListener("mouseleave", off); a.addEventListener("focus", on); a.addEventListener("blur", off);
    a.addEventListener("keydown", e => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), openWin(a.dataset.k)));
  });
  // vida própria: um guardião faz sua ação de tempos em tempos
  let n = 0; setInterval(() => { const sp = $$(".actor .sprite")[n++ % 3]; if (sp && !sp.matches(":hover")) { sp.classList.add("act"); setTimeout(() => sp.classList.remove("act"), 1700); } }, 3200);
}function countUp(el, to, fmt, ms = 1600) {
  const t0 = performance.now(), from = 0;
  (function f(t) { const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3); el.textContent = fmt(from + (to - from) * e); if (k < 1) requestAnimationFrame(f); })(t0);
}
function counters() {
  const tel = S.overview?.telemetry || [], saved = tel.reduce((a, r) => a + ((r.t0 || 0) - (r.t1 || 0)), 0), req = tel.reduce((a, r) => a + r.n, 0);
  const conf = (S.results || []).find(r => r.study_id === "14CONF" && r.model_id === "merlyn-1");
  const items = [[conf ? conf.economy * 100 : null, v => PCT(v, 1), "economia confirmada · merlyn-1 (14-CONF)"], [saved, K, "tokens poupados no reino (contrafactual)"],
    [req, v => NF(v), "requisições observadas"], [S.live?.today?.total?.requests ?? 0, v => NF(v), "usos reais hoje"]];
  $("#counters").innerHTML = items.map((it, i) => `<div class="counter" style="--i:${i}"><b data-c="${i}">0</b><small>${it[2]}</small></div>`).join("");
  items.forEach((it, i) => it[0] != null ? countUp($(`[data-c="${i}"]`), it[0], it[1]) : ($(`[data-c="${i}"]`).textContent = "—"));
}

/* ---------------- guardiões ---------------- */
const HEROES = {
  merlyn: { name: "MERLYN", role: "The Intelligence", icon: "merlyn", img: "img/merlyn.png", color: BRAND.arcane, quote: "A cada pedido, eu escolho quanto do Aether enviar — e só comprimo quando é seguro.",
    say: "Sou MERLYN. Leio o contexto, prevejo a chance de acerto de cada uma das 11 ações e escolho a mais barata que mantém a qualidade. Quando algo é desconhecido, entrego a AELYN.",
    tabs: ["Decisões", "Qualidade × economia", "Adaptive"] },
  forge: { name: "FORGE", role: "The Engineer", icon: "forge", img: "img/forge.png", color: BRAND.bronze, quote: "Na minha forja nenhum token é desperdiçado. Conto cada um, exatamente.",
    say: "Sou FORGE. Conto os tokens com o tokenizador exato, comprimo a estrutura e recupero os trechos que a pergunta precisa. O que sai daqui é o mesmo Aether, mais leve.",
    tabs: ["Economia", "Por agente (ao vivo)", "A forja"] },
  aelyn: { name: "AELYN", role: "The Guardian", icon: "aelyn", img: "img/aelyn.png", color: BRAND.emerald, quote: "Nada atravessa as fronteiras de Aetheria sem ser compreendido.",
    say: "Sou AELYN. Vigio as fronteiras: o que é fora do domínio vai para a compressão sem perdas, diffs e contextos mistos recebem o texto completo, e nenhum segredo sai do reino.",
    tabs: ["Fronteiras (OOD)", "Arquétipos", "Gates", "Segurança"] },
};
function guardians() {
  const tel = S.overview?.telemetry || [], bench = tel.filter(r => r.origin === "benchmark");
  const m14 = id => (S.results || []).find(r => r.study_id === "14CONF" && r.model_id === id);
  const saved = tel.reduce((a, r) => a + ((r.t0 || 0) - (r.t1 || 0)), 0);
  const ood = bench.length ? bench.reduce((a, r) => a + (r.ood || 0) * r.n, 0) / bench.reduce((a, r) => a + r.n, 0) : null;
  const pills = {
    merlyn: [`<span class="pill gold">merlyn-1 · champion</span>`, `<span class="pill">economia ${PCT((m14("merlyn-1")?.economy ?? 0) * 100)}</span>`, `<span class="pill green">mantém ${NF(Math.min(100, 100 * (m14("merlyn-1")?.quality ?? 0) / (m14("passthrough")?.quality || 1)), 0)} % da qualidade</span>`],
    forge: [`<span class="pill gold">${K(saved)} tokens poupados</span>`, `<span class="pill">forge-1 · sem perdas</span>`],
    aelyn: [`<span class="pill green">aelyn-1 · guardiã</span>`, `<span class="pill">OOD ${PCT(ood != null ? ood * 100 : null)}</span>`, `<span class="pill ${S.security?.PASS ? "green" : ""}">segurança ${S.security?.PASS ? "PASS" : "—"}</span>`],
  };
  $("#guardians").innerHTML = Object.entries(HEROES).map(([k, h], i) => `
    <div class="hero-card reveal" data-hero="${k}" tabindex="0" style="--d:${i * .12}s">
      <div class="bubble">${h.quote}</div>
      <div class="photo card-photo" style="--c:${h.color}"><img src="${h.img}" alt="${h.name}" loading="lazy"><i class="glint"></i></div>
      <h3>${h.name}</h3><div class="role">${ICON(h.icon)}${h.role}</div>
      <p>${h.quote}</p><div class="stat-row">${pills[k].join("")}</div><div class="hint">clique para abrir o grimório →</div>
    </div>`).join("");
  $$(".hero-card").forEach(card => {
    card.addEventListener("mousemove", e => { const r = card.getBoundingClientRect(), px = (e.clientX - r.left) / r.width - .5, py = (e.clientY - r.top) / r.height - .5;
      card.style.transform = `perspective(900px) rotateY(${px * 10}deg) rotateX(${-py * 8}deg) translateY(-4px)`; });
    card.addEventListener("mouseleave", () => card.style.transform = "");
    card.addEventListener("click", () => openWin(card.dataset.hero));
    card.addEventListener("keydown", e => (e.key === "Enter" || e.key === " ") && openWin(card.dataset.hero));
  });
}

/* ---------------- janela (grimório) ---------------- */
function typewriter(el, text, ms = 16) { el.classList.add("caret"); el.textContent = ""; let i = 0; clearInterval(el._t);
  el._t = setInterval(() => { el.textContent = text.slice(0, ++i); if (i >= text.length) { clearInterval(el._t); el.classList.remove("caret"); } }, ms); }
const ORDER = ["merlyn", "forge", "aelyn"];
function openWin(k, tab = 0) {
  const h = HEROES[k], w = $("#win"), wasOpen = w.classList.contains("open");
  w.innerHTML = `<div class="win-bar"><span class="runes"><i></i><i></i><i></i></span><b>${h.name} · ${h.role}</b>
      <span class="switch" role="tablist" aria-label="Trocar de guardião">${ORDER.map(o => `<button data-sw="${o}" class="${o === k ? "on" : ""}" role="tab" aria-selected="${o === k}" title="${HEROES[o].name}"><img class="thumb" src="${HEROES[o].img}" alt="${HEROES[o].name}"></button>`).join("")}</span>
      <button class="nav-arrow" data-nav="-1" aria-label="Guardião anterior">◀</button><button class="nav-arrow" data-nav="1" aria-label="Próximo guardião">▶</button>
      <button data-close aria-label="Fechar">fechar ✕</button></div>
    <div class="win-body"><div class="win-side"><div class="photo" style="--c:${HEROES[k].color}"><img src="${h.img}" alt="${h.name}"><i class="glint"></i></div><div class="say" id="say"></div></div>
    <div class="win-main"><div class="tabs">${h.tabs.map((x, i) => `<button class="tab ${i === tab ? "on" : ""}" data-i="${i}">${x}</button>`).join("")}</div><div id="pane"></div></div></div>`;
  S.cur = { k, i: tab }; $("#veil").classList.add("open"); w.classList.add("open");
  typewriter($("#say"), h.say);
  const show = i => { $$(".tab", w).forEach(b => b.classList.toggle("on", +b.dataset.i === i)); const p = $("#pane"); p.className = "pane"; void p.offsetWidth; p.innerHTML = ""; PANES[k][i](p); S.cur = { k, i }; };
  $$(".tab", w).forEach(b => b.onclick = () => show(+b.dataset.i));
  $$("[data-sw]", w).forEach(b => b.onclick = () => openWin(b.dataset.sw));
  $$("[data-nav]", w).forEach(b => b.onclick = () => openWin(ORDER[(ORDER.indexOf(k) + +b.dataset.nav + 3) % 3]));
  $("[data-close]", w).onclick = closeWin; show(tab);
  $(".switch .on", w)?.focus({ preventScroll: true });
}function closeWin() { $("#veil").classList.remove("open"); $("#win").classList.remove("open"); S.cur = null; }
async function refreshAll(force = false) {   // repõe o que falhou e mantém tudo vivo
  const want = ["overview", "actions", "security", "adaptive", "results", "models"].filter(n => force || !S[n]);
  const got = await Promise.all(want.map(n => api(n))); want.forEach((n, i) => { if (got[i]) S[n] = got[i]; });
  if (S.cur && $("#win").classList.contains("open") && !["Arquétipos"].includes(HEROES[S.cur.k].tabs[S.cur.i])) { const p = $("#pane"); p.innerHTML = ""; PANES[S.cur.k][S.cur.i](p); }
}
$("#veil").onclick = closeWin; addEventListener("keydown", e => { const w = $("#win"); if (!w.classList.contains("open")) return; if (e.key === "Escape") closeWin();
  if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && S.cur && !(e.target.closest && e.target.closest(".tabs"))) openWin(ORDER[(ORDER.indexOf(S.cur.k) + (e.key === "ArrowRight" ? 1 : 2)) % 3]); });
document.addEventListener("click", e => { const b = e.target.closest("[data-open]"); if (b) openWin(b.dataset.open); });

/* ---------------- gráficos svg ---------------- */
const tip = $("#tip");
function bindTip(el, html) { el.addEventListener("mousemove", e => { tip.innerHTML = html; tip.style.left = e.clientX + 14 + "px"; tip.style.top = e.clientY + 14 + "px"; tip.style.opacity = 1; });
  el.addEventListener("mouseleave", () => tip.style.opacity = 0); }
function hbars(rows, { w = 640, label = r => r.label, value = r => r.value, fmt = v => NF(v), color = () => BRAND.gold, max } = {}) {
  const h = rows.length * 34 + 10, mx = max ?? Math.max(1e-9, ...rows.map(value)), L = 170, W = w - L - 70;
  const s = rows.map((r, i) => { const v = value(r), bw = Math.max(2, W * v / mx), y = 8 + i * 34;
    return `<g data-i="${i}"><text x="${L - 10}" y="${y + 17}" text-anchor="end">${label(r)}</text>
      <rect class="bar-anim" style="--d:${i * .06}s" x="${L}" y="${y + 4}" rx="6" width="${bw}" height="20" fill="${color(r)}"></rect>
      <text x="${L + bw + 8}" y="${y + 18}">${fmt(v)}</text></g>`; }).join("");
  return `<svg viewBox="0 0 ${w} ${h}" width="100%">${s}</svg>`;
}
function scatter(rows) {
  const w = 640, h = 330, P = 48, xs = rows.map(r => r.economy), ys = rows.map(r => r.quality);
  const x0 = 0, x1 = Math.max(.6, ...xs) * 1.05, y0 = Math.min(...ys) - .03, y1 = Math.max(...ys) + .03;
  const X = v => P + (v - x0) / (x1 - x0) * (w - P - 16), Y = v => h - P + -(v - y0) / (y1 - y0) * (h - P - 18);
  let g = ""; for (let t = 0; t <= 5; t++) { const v = x0 + (x1 - x0) * t / 5; g += `<line x1="${X(v)}" x2="${X(v)}" y1="18" y2="${h - P}" stroke="rgba(255,255,255,.07)"/><text x="${X(v)}" y="${h - P + 18}" text-anchor="middle">${NF(v * 100)} %</text>`; }
  for (let t = 0; t <= 4; t++) { const v = y0 + (y1 - y0) * t / 4; g += `<line x1="${P}" x2="${w - 16}" y1="${Y(v)}" y2="${Y(v)}" stroke="rgba(255,255,255,.07)"/><text x="${P - 8}" y="${Y(v) + 4}" text-anchor="end">${NF(v, 2)}</text>`; }
  const dots = rows.map((r, i) => `<circle class="dot" data-i="${i}" cx="${X(r.economy)}" cy="${Y(r.quality)}" r="8" fill="${COLORS[r.model_id] || "#ccc"}" stroke="#fff" stroke-width="1.5" style="opacity:0;animation:fade .5s ${i * .05}s forwards"></circle>`).join("");
  return `<svg viewBox="0 0 ${w} ${h}" width="100%">${g}${dots}<text x="${w / 2}" y="${h - 6}" text-anchor="middle">economia de tokens →</text><text x="12" y="14">qualidade ↑</text></svg>`;
}
function heat(rows) {
  const models = [...new Set(rows.map(r => r.model_id))].filter(m => COLORS[m] && m !== "passthrough"), arch = [...new Set(rows.map(r => r.archetype))];
  const cw = 64, chh = 38, L = 110, w = L + arch.length * cw + 10, h = 40 + models.length * chh;
  const col = d => { const t = Math.max(-1, Math.min(1, d / .15)); return t < 0 ? `rgba(184,104,50,${.15 + .85 * -t})` : `rgba(85,200,120,${.12 + .8 * t})`; };
  let s = arch.map((a, j) => `<text x="${L + j * cw + cw / 2}" y="18" text-anchor="middle" style="font-size:10px">${a}</text>`).join("");
  models.forEach((m, i) => { s += `<text x="${L - 8}" y="${36 + i * chh + 20}" text-anchor="end">${m}</text>`;
    arch.forEach((a, j) => { const r = rows.find(x => x.model_id === m && x.archetype === a); if (!r) return;
      s += `<g class="hc" data-m="${m}" data-a="${a}"><rect x="${L + j * cw + 2}" y="${30 + i * chh}" width="${cw - 4}" height="${chh - 4}" rx="7" fill="${col(r.delta)}" style="opacity:0;animation:pop .45s var(--ease-spring) ${(i * arch.length + j) * .025}s forwards"></rect>
      <text x="${L + j * cw + cw / 2}" y="${30 + i * chh + 21}" text-anchor="middle" style="fill:#fff;font-weight:600">${r.delta >= 0 ? "+" : ""}${NF(r.delta, 2)}</text></g>`; }); });
  return `<svg viewBox="0 0 ${w} ${h}" width="100%">${s}</svg>`;
}

/* ---------------- painéis de cada guardião ---------------- */
const PANES = {
  merlyn: [
    p => { const A = (S.actions || []).filter(r => r.origin === "benchmark" && r.policy === "P11"), tot = A.reduce((a, r) => a + r.n, 0);
      const rows = A.sort((a, b) => b.n - a.n).map(r => ({ label: r.action, value: 100 * r.n / tot }));
      p.innerHTML = `<div class="card"><h4>Como MERLYN decide (14-CONF, ${NF(tot)} decisões)</h4>${hbars(rows, { fmt: v => PCT(v), color: r => r.label === "M0" ? BRAND.silver : r.label === "M1" ? BRAND.emerald : BRAND.arcane })}
        <div class="muted">P01–P09 = compressão estrutural com recuperação (retenção × orçamento); M1 = sem perdas (OOD); M0 = contexto completo (inviável). Só comprime quando p ≥ 0,65 e Δ ≥ −0,05.</div></div>`; },
    p => { const R = (S.results || []).filter(r => r.llm === "qwen2.5-coder:7b" && COLORS[r.model_id] && ["08B2", "10ROB", "14CONF"].includes(r.study_id));
      p.innerHTML = `<div class="card"><h4>Qualidade × economia por estudo</h4>${scatter(R)}<div class="stat-row">${Object.entries(COLORS).map(([m, c]) => `<span class="pill"><i style="width:10px;height:10px;border-radius:50%;background:${c};display:inline-block"></i>${m}</span>`).join("")}</div></div>`;
      $$(".dot", p).forEach(d => { const r = R[+d.dataset.i]; bindTip(d, `<b>${r.model_id}</b> · ${r.study_id}<br>qualidade ${NF(r.quality, 3)} · Δ ${NF(r.delta, 3)}<br>economia ${PCT(r.economy * 100)}`); }); },
    p => { const A = S.adaptive || { cycles: [], state: {} };
      p.innerHTML = `<div class="grid2"><div class="card"><h4>Estado</h4><div class="big">${A.state.mode || "SHADOW"}</div><div class="muted">champion ${A.state.champion || "champion_v1"} · auto-promoção desligada</div></div>
        <div class="card"><h4>Ciclos</h4>${A.cycles.map(c => `<div style="margin:6px 0"><b>${c.version_id}</b> <span class="pill ${c.state === "REJECTED" || c.state === "REJECT" ? "red" : "green"}">${c.state}</span> <span class="muted">calibração ${NF(c.calibration_error, 3)} (limite 0,05)</span></div>`).join("")}</div></div>
        <div class="card" style="margin-top:14px"><h4>Gates do último challenger</h4>${gates(A.cycles.at(-1)?.gates)}</div>`; },
  ],
  forge: [
    p => { const T = (S.overview?.telemetry || []).filter(r => r.t0);
      p.innerHTML = `<div class="card"><h4>Tokens: contexto completo × enviados</h4>${hbars(T.map(r => ({ label: `${r.origin} · ${r.model}`, value: r.saving_pct || 0, r })), { fmt: v => PCT(v), color: x => COLORS[x.r.model] || BRAND.gold, max: 100 })}
        <table class="t"><tr><th>origem</th><th>modelo</th><th>req</th><th>completo (cf)</th><th>enviado</th><th>poupado</th></tr>${T.map(r => `<tr><td>${r.origin}</td><td>${r.model}</td><td>${NF(r.n)}</td><td>${K(r.t0)}</td><td>${K(r.t1)}</td><td>${K(r.t0 - r.t1)}</td></tr>`).join("")}</table>
        <div class="muted">cf = contrafactual: o contexto completo é renderizado e contado, sem segunda chamada ao LLM.</div></div>`; },
    p => { const L = S.live?.all_time?.by_agent || {}, rows = Object.entries(L).map(([a, v]) => ({ label: `${AGENT_ICON[a] || "✨"} ${a}`, value: v.tokens_saved_cf, v }));
      p.innerHTML = `<div class="card"><h4>Tokens poupados por agente (uso real)</h4>${rows.length ? hbars(rows, { fmt: K, color: () => BRAND.bronze }) : `<div class="muted">Ainda sem uso real. Use aetheria_optimize no Claude Code, Codex ou Antigravity.</div>`}</div>`; },
    p => { const tel = S.overview?.telemetry || [], ms = tel.length ? tel.reduce((a, r) => a + (r.ms || 0) * r.n, 0) / tel.reduce((a, r) => a + r.n, 0) : null;
      p.innerHTML = `<div class="grid2">${[["Contagem exata", "tokenizador Qwen2.5-Coder (template de chat), igual ao prompt_eval_count do runtime"], ["Compressão estrutural", "L0 sem perdas e L1 por estrutura, nove níveis de retenção × orçamento"],
        ["Recuperação", "BM25 + bônus de identificador: devolve as linhas que a pergunta precisa"], ["Velocidade", `decisão média de ${NF(ms)} ms, sem chamar o LLM`]].map((c, i) => `<div class="card" style="animation:pop .5s var(--ease-spring) ${i * .08}s both"><h4>${c[0]}</h4><div>${c[1]}</div></div>`).join("")}</div>`; },
  ],
  aelyn: [
    p => { const T = (S.overview?.telemetry || []).filter(r => r.ood != null);
      p.innerHTML = `<div class="grid2"><div class="card"><h4>Taxa fora do domínio</h4>${hbars(T.map(r => ({ label: `${r.origin} · ${r.model}`, value: 100 * r.ood })), { fmt: v => PCT(v), color: () => BRAND.emerald })}</div>
        <div class="card"><h4>Fallbacks acionados</h4>${hbars(T.map(r => ({ label: `${r.origin} · ${r.model}`, value: 100 * (r.fb || 0) })), { fmt: v => PCT(v), color: () => BRAND.celestial })}
        <div class="muted">Limiar de Mahalanobis (Ledoit–Wolf): 4,6715. Acima dele, só compressão sem perdas.</div></div></div>`; },
    p => { const draw = st => api("archetypes", `?study=${st}`).then(R => { $("#hm").innerHTML = heat((R || []).filter(r => r.llm === "qwen2.5-coder:7b" || st === "11CROSS")); });
      p.innerHTML = `<div class="card"><h4>Δ de qualidade por arquétipo (vs contexto completo)</h4><div class="toggle" id="hmT"><button class="on" data-s="14CONF">14-CONF</button><button data-s="08B2">08B.2</button><button data-s="10ROB">10-ROBUST</button></div><div id="hm"></div>
        <div class="muted">Verde = melhor que o contexto completo; bronze = pior. Limite de dano: −0,10. A AELYN usa o texto completo em git_diff e mixed.</div></div>`;
      $$("#hmT button").forEach(b => b.onclick = () => { $$("#hmT button").forEach(x => x.classList.toggle("on", x === b)); draw(b.dataset.s); }); draw("14CONF"); },
    p => { p.innerHTML = `<div class="card"><h4>Gates G1–G12 (Adaptive)</h4>${gates(S.adaptive?.cycles?.at(-1)?.gates)}<div class="muted">Nenhum challenger é promovido sem passar em todos e sem decisão humana.</div></div>`; },
    p => { const sec = S.security || {}, ch = sec.checks || {};
      p.innerHTML = `<div class="grid2"><div class="card"><h4>Auditoria</h4><div class="big">${sec.PASS ? "PASS" : sec.PASS === false ? "FALHA" : "—"}</div>${Object.entries(ch).map(([k, v]) => `<div><span class="pill ${v === true || v === 0 ? "green" : "red"}">${v === true ? "✓" : v === 0 ? "0" : v}</span> ${k.replaceAll("_", " ")}</div>`).join("")}</div>
        <div class="card"><h4>Garantias</h4>${(sec.guarantees || []).map((g, i) => `<div style="animation:lineIn .4s ${i * .07}s both">${ICON("safe")} ${g}</div>`).join("")}</div></div>`; },
  ],
};
function gates(g) { if (!g) return `<div class="muted">sem ciclos</div>`;
  return `<div class="stat-row">${Object.entries(g).map(([k, v], i) => `<span class="pill ${v === "PASS" ? "green" : "red"}" style="animation:pop .4s var(--ease-spring) ${i * .04}s both">${k.replace(/_gate$/, "")} · ${v}</span>`).join("")}</div>`; }

/* ---------------- mapa do reino ---------------- */
const REGIONS = [
  { k: "tower", n: "Arcane Tower", x: 160, y: 120, c: BRAND.arcane, hero: "merlyn", t: "Onde MERLYN decide e aprende: o preditor de qualidade, a política P11 e o Adaptive em SHADOW." },
  { k: "forge", icon: "the-forge", n: "The Forge", x: 330, y: 250, c: BRAND.bronze, hero: "forge", t: "Onde FORGE conta e comprime: tokenização exata, compressão estrutural, recuperação e misturas." },
  { k: "watch", n: "Emerald Watch", x: 500, y: 120, c: BRAND.emerald, hero: "aelyn", t: "Onde AELYN vigia: detecção fora do domínio, fallbacks, gates e segurança." },
  { k: "obs", icon: "observatory", n: "Aether Observatory", x: 520, y: 330, c: BRAND.celestial, t: "Telemetria local e este painel: o que acontece no reino, ao vivo." },
  { k: "arch", icon: "archives", n: "The Archives", x: 130, y: 320, c: BRAND.gold, t: "Registros imutáveis: trilha JSONL, histórico de resultados e versões do Static." },
  { k: "labs", n: "MORSM Labs", x: 330, y: 70, c: BRAND.cyan, t: "Onde a evidência nasce: DOE, RSM, misturas, robustez e as duas confirmações independentes." },
];
function regionMetric(k) {
  const tel = S.overview?.telemetry || [], req = tel.reduce((a, r) => a + r.n, 0), sv = tel.reduce((a, r) => a + ((r.t0 || 0) - (r.t1 || 0)), 0);
  return { tower: `champion merlyn-1 · modo ${S.adaptive?.state?.mode || "SHADOW"}`, forge: `${K(sv)} tokens poupados no total`, watch: `segurança ${S.security?.PASS ? "PASS" : "—"} · 12 gates`,
    obs: `${NF(req)} requisições observadas`, arch: `${NF(S.overview?.n_studies)} estudos registrados`, labs: `${NF(S.overview?.n_confirmatory)} confirmações · ${K(S.overview?.calls)} chamadas` }[k];
}
function map() {
  const svg = $("#map"), links = [["labs", "tower"], ["tower", "forge"], ["forge", "watch"], ["watch", "labs"], ["forge", "obs"], ["forge", "arch"], ["arch", "tower"], ["obs", "watch"]];
  const R = Object.fromEntries(REGIONS.map(r => [r.k, r]));
  svg.innerHTML = `<defs><radialGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>` +
    links.map(([a, b]) => `<path class="flow" d="M${R[a].x},${R[a].y} Q${(R[a].x + R[b].x) / 2},${(R[a].y + R[b].y) / 2 - 40} ${R[b].x},${R[b].y}" stroke="rgba(53,207,234,.5)" stroke-width="2" fill="none"/>`).join("") +
    REGIONS.map((r, i) => `<g class="region" data-k="${r.k}" style="opacity:0;animation:pop .6s var(--ease-spring) ${.2 + i * .1}s forwards;transform-origin:${r.x}px ${r.y}px">
      <circle class="halo" cx="${r.x}" cy="${r.y}" r="30" fill="${r.c}"/><circle cx="${r.x}" cy="${r.y}" r="19" fill="#0D1230" stroke="${r.c}" stroke-width="2.5"/>
      <use href="icons.svg#p-${r.icon || r.k}" x="${r.x - 12}" y="${r.y - 12}" width="24" height="24"/><text x="${r.x}" y="${r.y + 40}" text-anchor="middle">${r.n}</text></g>`).join("");
  const pick = k => { const r = R[k]; $$(".region", svg).forEach(g => g.classList.toggle("on", g.dataset.k === k));
    $("#regionInfo").innerHTML = `<div class="eyebrow" style="color:color-mix(in srgb,${r.c} 60%,#fff)">região</div><h3>${r.n}</h3><p class="lead">${r.t}</p><div class="pill gold" style="margin:6px 0 14px">${regionMetric(k) || ""}</div>
      ${r.hero ? `<div><button class="btn" data-open="${r.hero}">Abrir o grimório de ${HEROES[r.hero].name}</button></div>` : ""}`; };
  $$(".region", svg).forEach(g => g.onclick = () => pick(g.dataset.k)); pick("tower");
}

/* ---------------- ao vivo ---------------- */
const seen = new Set();
function feedLine(r) {
  const ts = r.ts_utc ? new Date(r.ts_utc).toLocaleTimeString("pt-BR") : "", sv = r.saving_pct == null ? "—" : r.saving_pct < 0.05 ? "enviado sem perda" : `−${NF(r.saving_pct, 1)}%`;
  return `<div class="term-line"><span class="x">${ts}</span> › <span class="a">${AGENT_ICON[r.agent] || "✨"} ${r.agent}</span> · <span class="m">${r.model}</span> · ${r.selected_action || "?"} · ${K(r.t0)} → ${K(r.t1)} tokens <span class="s">${sv}</span>${r.quality_value != null ? ` · ${r.quality_value >= 1 ? "✓ certo" : "✗ errado"}` : ""}</div>`;
}
async function liveTick(first = false) {
  const [L, F0] = await Promise.all([api("live"), api("feed", "?n=40&origin=real_world")]);
  S.live = L || S.live; let F = F0 || [], src = "real_world";
  if (!F.length) { F = (await api("feed", "?n=40&origin=benchmark")) || []; src = "benchmark (sem uso real ainda)"; }
  $("#feedSrc").textContent = src; receipts(F);
  const term = $("#term"), fresh = F.filter(r => !seen.has(r.ts_utc + r.agent + r.t1)).reverse();
  fresh.forEach((r, i) => { seen.add(r.ts_utc + r.agent + r.t1); const d = document.createElement("div"); d.innerHTML = feedLine(r); const el = d.firstElementChild; el.style.animationDelay = (first ? i * .05 : i * .12) + "s"; term.prepend(el); });
  while (term.children.length > 80) term.lastChild.remove();
  const A = S.live?.all_time?.by_agent || {}, T = S.live?.today?.by_agent || {};
  $("#agents").innerHTML = (Object.keys(A).length ? Object.entries(A) : [["aguardando", { requests: 0, tokens_saved_cf: 0, saving_pct_cf: null }]]).map(([a, v], i) => `
    <div class="agent" style="--d:${i * .08}s"><div class="ico">${AGENT_ICON[a] || "✨"}</div><div><b>${a}</b> <span class="muted">· hoje ${NF(T[a]?.requests || 0)} · total ${NF(v.requests)} req</span>
      <div class="meter"><i style="width:${Math.min(100, v.saving_pct_cf || 0)}%"></i></div></div><div style="text-align:right"><b>${PCT(v.saving_pct_cf)}</b><div class="muted">${K(v.tokens_saved_cf)} poupados</div></div></div>`).join("");
  if (S.live && !S.live.today?.total?.requests) $("#agents").insertAdjacentHTML("afterbegin", `<div class="agent"><div class="ico">💤</div><div><b>Nenhum pedido direto hoje</b>
    <div class="muted">Esta lista é só do que passa pela compressão da MERLYN (“use o aetheria”). A otimização automática e os seus pedidos estão nas tabelas acima.</div></div></div>`);
  $("#foot").textContent = `atualizado ${new Date().toLocaleTimeString("pt-BR")} · versão ${S.overview?.version || ""}`;
}

/* ---------------- recibo por mensagem ---------------- */
const MODEL_OF = { P11: "merlyn-1", P11G: "aelyn-1", M1: "forge-1", M0: "passthrough" };
function receiptQuality(r) {
  if (r.quality_value != null) return { cls: "good", txt: r.quality_value >= 1 ? "✓ resposta correta (medida)" : "qualidade medida", big: r.quality_value >= 1 ? "100 %" : PCT(100 * r.quality_value, 0) };
  if (r.selected_action === "M1") return { cls: "shield", txt: `${ICON("safe")} sem perda de informação`, big: "100 %" };
  if (r.selected_action === "M0") return { cls: "shield", txt: `${ICON("safe")} contexto completo preservado`, big: "100 %" };
  if (r.p_selected != null) return { cls: "good", txt: "chance prevista de resposta correta (garantia mínima 65 %)", big: PCT(100 * r.p_selected, 0) };
  return { cls: "good", txt: "dentro da margem garantida", big: "✓" };
}
function receipts(F) {
  const rows = (F || []).filter(r => r.t0 != null);
  const net = rows.reduce((a, r) => a + (r.saved || 0), 0), base = rows.reduce((a, r) => a + (r.t0 || 0), 0);
  const won = rows.filter(r => (r.saved || 0) > 0), prot = rows.filter(r => r.ood_flag || r.fallback_used || ["M0", "M1"].includes(r.selected_action));
  const inG = r => (r.quality_value != null ? r.quality_value >= 0.65 : ["M0", "M1"].includes(r.selected_action) || (r.p_selected != null && r.p_selected >= 0.65));
  const W = [[K(net), "tokens economizados"], [base ? PCT(100 * net / base, 0) : "—", "menos contexto enviado"], [NF(won.length), won.length === 1 ? "mensagem otimizada" : "mensagens otimizadas"], [NF(prot.length), prot.length === 1 ? "mensagem protegida pela AELYN" : "mensagens protegidas pela AELYN"],
             [rows.length ? PCT(100 * rows.filter(inG).length / rows.length, 0) : "—", "das mensagens dentro da garantia de qualidade"]];
  $("#wins").innerHTML = W.map((w, i) => `<div class="win-chip" style="--i:${i}"><b>${w[0]}</b><small>${w[1]}</small></div>`).join("");
  const show = rows.filter(r => (r.saved || 0) > 0 || prot.includes(r)).slice(0, 12);
  $("#receipts").innerHTML = show.length ? show.map((r, i) => { const q = receiptQuality(r), m = MODEL_OF[r.policy] || r.model, won = (r.saved || 0) > 0;
    return `<div class="receipt ${won ? "won" : "safe"}" style="--d:${i * .05}s;--c:${COLORS[m] || BRAND.arcane}">
      <div class="rc-top"><span>${AGENT_ICON[r.agent] || "✨"} ${AGENT_NAME[r.agent] || r.agent}</span><span class="rc-model">${m}</span><span class="muted">${r.ts_utc ? new Date(r.ts_utc).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : ""}</span></div>
      <div class="rc-save">${won ? `−${K(r.saved)} <small>tokens</small>` : `${ICON("safe")} <small>protegida</small>`}</div>
      <div class="rc-pct">${won ? `${NF(r.saving_pct, 0)} % menos contexto` : "nenhuma informação perdida"}</div>
      <div class="rc-q ${q.cls}"><b>${q.big}</b> ${q.txt}</div>
      <div class="muted rc-foot">${K(r.t0)} → ${K(r.t1)} tokens${r.llm ? ` · ${r.llm}` : ""}${r.decision_time_ms != null ? ` · decidido em ${NF(r.decision_time_ms, 0)} ms` : ""}</div></div>`; }).join("")
    : `<div class="muted">Assim que uma mensagem passar pelo AETHERIA (MCP, CLI ou API), o recibo aparece aqui.</div>`;
}

/* ---------------- cada pedido, cada conversa ---------------- */
const ZONE = { FULL: "🟢 pequeno", PREPARE: "🟡 crescendo", SELECTIVE: "🟠 grande", PRESSURE: "🔴 muito grande" };
const ESC = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const REWORK = { reread: "releitura", rerun: "comando repetido", retry_failed: "falha repetida" };
const put = (sel, html) => { const e = $(sel); if (e && e._html !== html) { e._html = html; e.innerHTML = html; } };   // só redesenha o que mudou
async function contextTick() {
  const r = await api("context"); if (!r) return; S.ctx = r;
  const T = r.auto.today, A = r.auto.all_time, H = r.activity, day = new Date().toDateString(), hm = u => new Date(u).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const mine = r.prompts.filter(p => new Date(p.ts_utc).toDateString() === day), rw = mine.reduce((a, p) => a + p.rework_events, 0);
  const items = [[NF(mine.length), "pedidos seus hoje"], [NF(mine.reduce((a, p) => a + p.calls, 0)), "chamadas ao modelo nesses pedidos"], [NF(T.checked), "saídas verificadas hoje (automático)"],
    [K(T.tokens_saved), `tokens poupados hoje sem perda (estimado)`], [NF(rw), "retrabalhos hoje"]];
  put("#auto-counters", items.map((it, i) => `<div class="counter" style="--i:${i}"><b>${it[0]}</b><small>${it[1]}</small></div>`).join(""));
  put("#prompts", r.prompts.length ? `<table class="t"><tr><th>quando</th><th>pedido</th><th>chamadas</th><th>novos</th><th>relidos</th><th>saída</th><th>contexto</th><th>retrabalho</th><th>poupado</th></tr>${r.prompts.map(p =>
    `<tr><td>${hm(p.ts_utc)}</td><td title="sessão ${p.session} · ${ESC(p.model)}">${ESC(p.text)}</td><td>${NF(p.calls)}</td><td>${K(p.fresh)}</td><td>${K(p.cache_read)}</td><td>${K(p.output)}</td><td>${K(p.context)}</td>
     <td title="${Object.entries(p.rework).filter(x => x[1]).map(x => `${x[1]} ${REWORK[x[0]]}`).join(", ")}">${p.rework_events ? `${NF(p.rework_events)} · ${K(p.rework_tokens)}` : "0"}</td><td>${p.auto.checked ? K(p.auto.tokens_saved) : "—"}</td></tr>`).join("")}</table>` : `<div class="muted">Nenhum pedido nas últimas 48 h.</div>`);
  put("#context", (r.sessions.length ? `<table class="t"><tr><th>agente</th><th>conversa</th><th>modelo</th><th>pedidos</th><th>chamadas</th><th>contexto</th><th>tamanho</th><th>retrabalho</th><th>última vez</th></tr>${r.sessions.map(s =>
    `<tr><td>${AGENT_ICON[s.agent] || "✨"} ${AGENT_NAME[s.agent] || s.agent}</td><td title="${s.session}">${ESC((s.title || s.session).slice(0, 40))}</td><td>${ESC(s.model)}</td><td>${NF(s.requests)}</td><td>${NF(s.calls)}</td><td>${K(s.context)}</td><td>${ZONE[s.zone] || "—"}</td><td>${s.rework_events == null ? "—" : !s.rework_events ? "0" : `${NF(s.rework_events)} · ${K(s.rework_tokens)}`}</td><td>${hm(s.last_utc)}</td></tr>`).join("")}</table>` : `<div class="muted">Nenhuma conversa nas últimas 48 h.</div>`)
    + `<p class="muted" style="margin-top:12px">Automático desde a ativação: ${NF(A.checked)} saídas verificadas, ${NF(A.optimized)} otimizadas, ${K(A.tokens_saved)} tokens poupados sem perda (estimado). Handoffs gerados: ${NF(H.all_time.handoffs)}.${H.all_time.session_asks ? ` Memória de sessão (LLM local): ${NF(H.all_time.session_asks)} perguntas, ${K(H.all_time.tokens_saved_cf)} tokens poupados.` : ""}</p>`);
}

/* ---------------- consumo dos agentes e modelos ---------------- */
const AGENT_NAME = { "claude-code": "Claude Code", codex: "Codex", ollama: "Ollama", antigravity: "Antigravity" };
async function claudeUsage() {
  const r = await api("usage"); if (!r) return; S.claude = r;
  const T = r.today, A = r.all_time, ctxM = v => K(v), tok = t => t.calls_with_tokens ? K(t.fresh_input_tokens + t.output_tokens) : "—";
  const items = [[T.calls, v => NF(v), "chamadas hoje (todos os agentes)"], [T.fresh_input_tokens, ctxM, "tokens de entrada novos hoje"], [T.output_tokens, ctxM, "tokens de saída hoje"], [T.cloud_calls, v => NF(v), "chamadas a modelos cloud hoje"]];
  $("#cc-counters").innerHTML = items.map((it, i) => `<div class="counter" style="--i:${i}"><b>${it[1](it[0])}</b><small>${it[2]}</small></div>`).join("");
  const ag = r.by_agent || [];
  $("#cc-agents").innerHTML = ag.length ? `<table class="t"><tr><th>agente</th><th>hoje</th><th>total</th><th>tokens (novos + saída)</th><th>cache</th></tr>${ag.map(a => `<tr><td>${AGENT_ICON[a.agent] || "✨"} ${a.label}</td><td>${NF(a.today.calls)}</td><td>${NF(a.all_time.calls)}</td><td>${tok(a.all_time)}</td><td>${a.all_time.cache_hit_pct == null ? "—" : PCT(a.all_time.cache_hit_pct, 0)}</td></tr>`).join("")}</table>` : `<div class="muted">Sem dados ainda.</div>`;
  const ms = (r.by_model || []).slice(0, 10);
  $("#cc-models").innerHTML = ms.length ? `<table class="t"><tr><th>modelo</th><th>agente</th><th>chamadas</th><th>entrada</th><th>saída</th></tr>${ms.map(m => `<tr><td>${m.model}${m.cloud ? ' <span class="pill gold">cloud</span>' : ""}</td><td>${AGENT_NAME[m.agent] || m.agent}</td><td>${NF(m.calls)}</td><td>${m.calls_with_tokens ? K(m.context_tokens_total) : "—"}</td><td>${m.calls_with_tokens ? K(m.output_tokens) : "—"}</td></tr>`).join("")}</table>` : "";
  const rows = (r.by_day || []).slice(-14).map(d => ({ label: d.day.slice(5), value: d.fresh_input_tokens + d.output_tokens, d }));
  $("#cc-days").innerHTML = rows.length ? hbars(rows, { fmt: K, color: () => BRAND.cyan }) : `<div class="muted">Sem dados ainda. Claude Code: hook Stop · Codex: coletor automático · Ollama: <code>aeth proxy ollama</code>.</div>`;
  const tops = (r.top_prompts || []).slice(0, 6);
  $("#cc-top").innerHTML = tops.length ? `<table class="t"><tr><th>#</th><th>chamadas</th><th>ferramentas</th><th>contexto</th><th>saída</th></tr>${tops.map((p, i) => `<tr><td>${i + 1}</td><td>${NF(p.calls)}</td><td>${NF(p.tool_calls)}</td><td>${K(p.context_tokens_total)}</td><td>${K(p.output_tokens)}</td></tr>`).join("")}</table>` : "";
  $("#cc-note").textContent = A.calls ? `Total: ${NF(A.calls)} chamadas · ${K(A.context_tokens_total)} tokens de contexto, ${K(A.fresh_input_tokens)} novos · ${K(A.output_tokens)} de saída. Antigravity: só atividade (os contadores de token não são decodificáveis com segurança). Modelos cloud: tokens contados, custo em dinheiro não informado. O AETHERIA mede a economia só do que passa por ele.` : "";
}

/* ---------------- modelos e labs ---------------- */
function models(study = S.study || "14CONF") {
  S.study = study;
  const cat = S.models || [], all = S.results || [], full = $("#fullNums")?.checked;
  const pick = (id, st) => all.find(x => x.study_id === st && x.model_id === id && (st !== "11CROSS" || x.llm === "llama3.1:8b"));
  $("#models").innerHTML = cat.map((m, i) => {
    let st = study, r = pick(m.id, st);
    if (!r && m.id !== "passthrough") for (const s2 of ["14CONF", "11CROSS", "10ROB", "08B2", "16CRH", "15LH"]) if ((r = pick(m.id, s2))) { st = s2; break; }
    const ref = r && pick("passthrough", st), kept = r && ref && ref.quality ? 100 * r.quality / ref.quality : null;
    const other = st !== study ? `<div class="muted" style="font-size:11px">evidência do estudo ${st}</div>` : "";
    let body;
    if (m.id === "passthrough") body = `<div class="big">100 %</div><div class="muted">do contexto: a base de comparação</div>`;
    else if (!r) body = `<div class="muted">sem evidência registrada</div>`;
    else body = `<div class="big" style="color:#A8E6BD">${PCT(r.economy * 100, 0)}</div><div class="muted">menos tokens</div>
      <div class="stat-row" style="margin-top:10px">${m.kind === "session" ? `<span class="pill gold">sessões longas · exploratório: menos tokens; custo e qualidade sem diferença demonstrada</span>` : ""}${kept != null ? `<span class="pill green">mantém ${NF(Math.min(kept, 100), 0)} % da qualidade</span>` : ""}${r.passes === 1 ? `<span class="pill green">✓ aprovado no teste de qualidade</span>` : m.id === "forge-1" ? `<span class="pill green">✓ sem perda de informação</span>` : ""}</div>
      ${full ? `<div class="stat-row" style="margin-top:8px"><span class="pill">qualidade ${NF(r.quality, 3)}</span><span class="pill">Δ ${NF(r.delta, 3)}</span>${r.delta_lcb != null ? `<span class="pill">LCB Δ ${NF(r.delta_lcb, 3)}</span>` : ""}${r.passes === 1 ? `<span class="pill green">passa</span>` : r.passes === 0 ? `<span class="pill red">não passa</span>` : ""}</div>` : ""}`;
    return `<div class="model" style="animation:pop .5s var(--ease-spring) ${i * .08}s both;border-top:3px solid ${COLORS[m.id]}"><div class="id">${m.id}</div><div class="realm">${m.realm || ""}</div>${other}${body}<p class="muted" style="margin-top:10px">${m.summary}</p></div>`; }).join("");
}
function timeline() {
  const order = ["08B1S", "08B2", "09MIX", "10ROB", "11CROSS", "12STATIC", "13ADAPT", "14CONF"], st = (S.overview?.studies || []).filter(s => order.includes(s.study_id)).sort((a, b) => order.indexOf(a.study_id) - order.indexOf(b.study_id));
  $("#timeline").innerHTML = st.map((s, i) => `<div class="step reveal ${s.type === "confirmatory" ? "conf" : ""}" style="--d:${i * .06}s"><b>${s.name}</b> <span class="pill ${s.type === "confirmatory" ? "green" : ""}">${s.type}</span>
    <div class="muted">${s.state || ""}${s.calls ? ` · ${NF(s.calls)} chamadas` : ""}${s.review ? ` · revisão ${s.review}` : ""}</div></div>`).join("");
}
function reveal() { const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && (e.target.classList.add("in"), io.unobserve(e.target))), { threshold: .12 }); $$(".reveal").forEach(el => io.observe(el)); }

/* ---------------- início ---------------- */
(async function init() {
  hero();
  const [overview, models_, results, adaptive, actions, security, live] = await Promise.all(["overview", "models", "results", "adaptive", "actions", "security", "live"].map(n => api(n)));
  Object.assign(S, { overview, models: models_, results, adaptive, actions, security, live });
  counters(); guardians(); map(); models(); timeline(); await liveTick(true); await claudeUsage(); await contextTick(); reveal();
  $$("#studyToggle button").forEach(b => b.onclick = () => { $$("#studyToggle button").forEach(x => x.classList.toggle("on", x === b)); models(b.dataset.s); });
  $("#fullNums")?.addEventListener("change", () => models());
  let tick = 0; setInterval(async () => { await liveTick(); await claudeUsage(); await contextTick(); await refreshAll(++tick % 6 === 0); }, 5000);
  const deep = () => { const m = location.hash.match(/^#grimorio-(merlyn|forge|aelyn)(?:-(\d))?$/); if (m) openWin(m[1], +(m[2] || 0)); };
  addEventListener("hashchange", deep); deep();
})();

/* ---------- autoteste: clica em cada guardião e confere a troca (usado pelos testes automáticos) ---------- */
(async function selftest() {
  if (location.hash !== "#selftest") return;
  const wait = ms => new Promise(r => setTimeout(r, ms)), out = [], ok = (n, v) => out.push(`${v ? "OK" : "FALHA"} ${n}`);
  await wait(1500);
  const title = () => ($("#win .win-bar b")?.textContent || "").split(" ·")[0];
  for (const k of ["merlyn", "forge", "aelyn"]) {
    $(`.actor[data-k=${k}]`).click(); await wait(250); ok(`palco abre ${k}`, title() === HEROES[k].name);
    closeWin(); await wait(150);
    $(`.hero-card[data-hero=${k}]`).click(); await wait(250); ok(`cartão abre ${k}`, title() === HEROES[k].name);
    ok(`abas de ${k}`, $$("#win .tab").length === HEROES[k].tabs.length && $("#pane").textContent.length > 20);
  }
  openWin("merlyn"); await wait(150);
  $('#win [data-sw=forge]').click(); await wait(250); ok("troca MERLYN→FORGE sem fechar", title() === "FORGE" && $("#win").classList.contains("open"));
  $('#win [data-sw=aelyn]').click(); await wait(250); ok("troca FORGE→AELYN sem fechar", title() === "AELYN");
  $('#win [data-nav="1"]').click(); await wait(250); ok("seta ▶ volta a MERLYN", title() === "MERLYN");
  $('#win [data-nav="-1"]').click(); await wait(250); ok("seta ◀ vai a AELYN", title() === "AELYN");
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true })); window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight" })); await wait(250); ok("tecla → muda de guardião", title() !== "AELYN");
  const tabs = $$("#win .tab"); tabs.at(-1).click(); await wait(150); ok("aba selecionável", tabs.at(-1).classList.contains("on"));
  closeWin(); await wait(100); ok("fecha", !$("#win").classList.contains("open"));
  const d = document.createElement("pre"); d.id = "selftest"; d.textContent = out.join("\n") + `\nRESUMO ${out.filter(x => x.startsWith("OK")).length}/${out.length}`; document.body.append(d);
})();