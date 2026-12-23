// Barra lateral dos guardiões: sprites 32×40 (4 quadros parados, 6 de ação) desenhados em canvas sem suavização.
;(function () {
  'use strict'
  const vscode = acquireVsCodeApi()
  const FW = 32, FH = 40, IDLE = 4, ACT = 6
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches
  const HEROES = [
    { id: 'merlyn', name: 'MERLYN', role: 'decide', color: '#a46be0' },
    { id: 'forge', name: 'FORGE', role: 'forja a economia', color: '#e86a22' },
    { id: 'aelyn', name: 'AELYN', role: 'vigia o consumo', color: '#3fbf86' },
  ]
  const K = n => (Math.abs(n) >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : Math.abs(n) >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : `${Math.round(n)}`).replace('.', ',')
  const PCT = p => (p === null || p === undefined ? '—' : `${p.toFixed(1).replace('.', ',')}%`)
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c])

  // ---------- palco ----------
  const stage = document.getElementById('stage')
  const state = {}
  for (const h of HEROES) {
    const card = document.createElement('button')
    card.className = 'hero'
    card.style.setProperty('--c', h.color)
    card.title = `${h.name} · ${h.role} (clique para a ação)`
    card.innerHTML = `<canvas width="${FW}" height="${FH}"></canvas><b>${h.name}</b><small id="cap-${h.id}">—</small>`
    stage.appendChild(card)
    const cv = card.querySelector('canvas')
    const ctx = cv.getContext('2d')
    ctx.imageSmoothingEnabled = false
    const idle = new Image(), act = new Image()
    idle.src = window.SPRITES[h.id].idle
    act.src = window.SPRITES[h.id].act
    state[h.id] = { ctx, idle, act, actUntil: 0, actStart: 0, card }
    card.addEventListener('mouseenter', () => play(h.id))
    card.addEventListener('click', () => play(h.id))
  }

  function play(id, delay = 0) {
    if (reduced) return
    setTimeout(() => {
      const s = state[id]
      const now = performance.now()
      if (s.actUntil > now) return
      s.actStart = now
      s.actUntil = now + ACT * 2 * 120 // a ação roda duas vezes
      s.card.classList.add('acting')
      setTimeout(() => s.card.classList.remove('acting'), ACT * 2 * 120)
    }, delay)
  }

  function draw() {
    const now = performance.now() // o mesmo relógio de play(): o carimbo do rAF pode vir antes de actStart
    for (const h of HEROES) {
      const s = state[h.id]
      s.ctx.clearRect(0, 0, FW, FH)
      if (now < s.actUntil && s.act.complete) {
        const f = Math.floor(Math.max(0, now - s.actStart) / 120) % ACT
        s.ctx.drawImage(s.act, f * FW, 0, FW, FH, 0, 0, FW, FH)
      } else if (s.idle.complete) {
        const f = reduced ? 0 : Math.floor(now / 260) % IDLE
        s.ctx.drawImage(s.idle, f * FW, 0, FW, FH, 0, 0, FW, FH)
      }
    }
    if (!reduced) requestAnimationFrame(draw)
  }
  requestAnimationFrame(draw)
  if (reduced) Object.values(state).forEach(s => (s.idle.onload = () => requestAnimationFrame(draw)))

  // De tempos em tempos um guardião age sozinho.
  let turn = 0
  setInterval(() => play(HEROES[turn++ % 3].id), 9000)

  // ---------- dados ----------
  let prev = null
  const news = document.getElementById('news')
  function say(text, color) {
    news.textContent = text
    news.style.color = color
    news.classList.remove('pop')
    void news.offsetWidth
    news.classList.add('pop')
  }

  function render(s) {
    const foot = document.getElementById('foot')
    if (!s.isOnline) {
      document.getElementById('saving').innerHTML = `<p class="warn">Painel do reino fora do ar.<br>Rode <code>aeth realm</code> (127.0.0.1:8520).</p>`
      document.getElementById('usage').innerHTML = ''
      foot.textContent = `sem conexão · ${new Date(s.at).toLocaleTimeString('pt-BR')}`
      return
    }
    const calls = s.agents.reduce((n, a) => n + a.calls, 0)
    document.getElementById('cap-merlyn').textContent = `${s.requests} decisões`
    document.getElementById('cap-forge').textContent = `-${K(s.saved)} tok`
    document.getElementById('cap-aelyn').textContent = `${calls} chamadas`

    document.getElementById('saving').innerHTML = `
      <h2>Economia hoje</h2>
      <div class="big">-${K(s.saved)} <span>tokens · ${PCT(s.pct)}</span></div>
      <div class="meter"><i style="width:${Math.min(100, s.pct || 0)}%"></i></div>
      <p class="muted">${s.requests} pedidos · contrafactual: contexto completo × enviado</p>
      ${s.savings.length ? `<table>${s.savings.map(v => `<tr><td>${esc(v.name)}</td><td>${v.requests} ped.</td><td>-${K(v.saved)}</td><td>${PCT(v.pct)}</td></tr>`).join('')}</table>` : ''}`

    document.getElementById('usage').innerHTML = `
      <h2>Consumo hoje</h2>
      <table><tr><th>agente</th><th>cham.</th><th>novos</th><th>saída</th><th>cache</th></tr>
      ${s.agents.map(a => `<tr class="${a.calls ? '' : 'muted'}"><td>${esc(a.label)}</td><td>${a.calls}</td><td>${K(a.fresh)}</td><td>${K(a.out)}</td><td>${a.cache === null ? '—' : Math.round(a.cache) + '%'}</td></tr>`).join('')}
      </table><p class="muted">tokens informados pelo provedor</p>`
    foot.innerHTML = `ao vivo · ${new Date(s.at).toLocaleTimeString('pt-BR')} · <a href="#" id="reino">abrir o reino</a>`
    document.getElementById('reino').onclick = e => { e.preventDefault(); vscode.postMessage({ type: 'abrirReino' }) }

    if (prev && prev.isOnline) {
      if (s.requests > prev.requests) {
        const gained = s.saved - prev.saved
        play('merlyn')
        play('forge', 700)
        say(gained > 0 ? `FORGE forjou -${K(gained)} tokens` : 'MERLYN decidiu enviar o contexto inteiro', gained > 0 ? '#e86a22' : '#a46be0')
      }
      const prevCalls = prev.agents.reduce((n, a) => n + a.calls, 0)
      if (calls > prevCalls) play('aelyn')
    }
    prev = s
  }

  window.addEventListener('message', e => e.data && e.data.type === 'snap' && render(e.data.snap))
})()
