// AETHERIA · guardiões — extensão para VS Code e Antigravity IDE.
// Lê só a API local do painel do reino (aeth realm, 127.0.0.1) e não grava nada.
'use strict'
const vscode = require('vscode')
const crypto = require('crypto')

const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]', '::1'])

function apiBase() {
  const raw = vscode.workspace.getConfiguration('aetheria').get('apiUrl') || 'http://127.0.0.1:8520'
  try {
    const u = new URL(raw)
    if (u.protocol === 'http:' && LOOPBACK.has(u.hostname)) return u.origin
  } catch { /* cai no padrão */ }
  return 'http://127.0.0.1:8520' // nunca consulta outra máquina
}

async function getJson(name) {
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), 4000)
  try {
    const r = await fetch(`${apiBase()}/api/${name}`, { signal: ctl.signal })
    return r.ok ? await r.json() : null
  } catch {
    return null
  } finally {
    clearTimeout(t)
  }
}

function toSnapshot(live, usage) {
  if (!live && !usage) return { isOnline: false, at: Date.now() }
  const total = (live && live.today && live.today.total) || {}
  const savings = Object.entries((live && live.today && live.today.by_agent) || {})
    .map(([name, v]) => ({ name, requests: v.requests || 0, saved: v.tokens_saved_cf || 0, pct: v.saving_pct_cf ?? null }))
    .sort((a, b) => b.saved - a.saved)
  const agents = ((usage && usage.by_agent) || []).map(a => ({
    name: a.agent,
    label: a.label || a.agent,
    calls: (a.today && a.today.calls) || 0,
    fresh: (a.today && a.today.fresh_input_tokens) || 0,
    out: (a.today && a.today.output_tokens) || 0,
    cache: a.today ? a.today.cache_hit_pct ?? null : null,
  }))
  return { isOnline: true, at: Date.now(), requests: total.requests || 0, saved: total.tokens_saved_cf || 0, pct: total.saving_pct_cf ?? null, savings, agents }
}

const K = n => (Math.abs(n) >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : Math.abs(n) >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : `${Math.round(n)}`).replace('.', ',')
const PCT = p => (p === null || p === undefined ? '—' : `${p.toFixed(1).replace('.', ',')}%`)

class GuardiansView {
  constructor(ctx) {
    this.ctx = ctx
    this.view = undefined
    this.last = undefined
  }

  resolveWebviewView(view) {
    this.view = view
    const media = vscode.Uri.joinPath(this.ctx.extensionUri, 'media')
    view.webview.options = { enableScripts: true, localResourceRoots: [media] }
    const nonce = crypto.randomBytes(16).toString('base64')
    const src = f => view.webview.asWebviewUri(vscode.Uri.joinPath(media, f)).toString()
    const sprites = {}
    for (const who of ['merlyn', 'forge', 'aelyn']) {
      sprites[who] = { idle: src(`sprites/${who}_idle.png`), act: src(`sprites/${who}_act.png`) }
    }
    const csp = `default-src 'none'; img-src ${view.webview.cspSource}; style-src ${view.webview.cspSource}; script-src 'nonce-${nonce}';`
    view.webview.html = `<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${csp}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="${src('view.css')}">
<title>Guardiões</title></head>
<body>
<div class="stage" id="stage"></div>
<div id="news" class="news" aria-live="polite"></div>
<section id="saving"></section>
<section id="usage"></section>
<footer id="foot">consultando o painel do reino…</footer>
<script nonce="${nonce}">window.SPRITES=${JSON.stringify(sprites)};</script>
<script nonce="${nonce}" src="${src('view.js')}"></script>
</body></html>`
    view.webview.onDidReceiveMessage(m => {
      if (m && m.type === 'abrirReino') vscode.commands.executeCommand('aetheria.abrirReino')
    })
    view.onDidChangeVisibility(() => view.visible && this.last && this.post(this.last))
    if (this.last) this.post(this.last)
  }

  post(snap) {
    this.last = snap
    if (this.view) this.view.webview.postMessage({ type: 'snap', snap })
  }
}

function activate(ctx) {
  const view = new GuardiansView(ctx)
  ctx.subscriptions.push(vscode.window.registerWebviewViewProvider('aetheria.guardioes', view, { webviewOptions: { retainContextWhenHidden: true } }))

  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100)
  status.command = 'workbench.view.extension.aetheria'
  status.text = '$(sparkle) AETHERIA'
  status.tooltip = 'AETHERIA · guardiões'
  status.show()
  ctx.subscriptions.push(status)

  const tick = async () => {
    const [live, usage] = await Promise.all([getJson('live'), getJson('usage')])
    const s = toSnapshot(live, usage)
    view.post(s)
    if (!s.isOnline) {
      status.text = '$(sparkle) AETHERIA fora do ar'
      status.tooltip = 'Painel do reino fora do ar. Rode: aeth realm'
      return
    }
    status.text = `$(sparkle) AETHERIA -${K(s.saved)} (${PCT(s.pct)})`
    status.tooltip = `Economia hoje (contrafactual): -${K(s.saved)} tokens em ${s.requests} pedidos\n` +
      s.agents.filter(a => a.calls).map(a => `${a.label}: ${a.calls} chamadas, novos ${K(a.fresh)}, saída ${K(a.out)}`).join('\n')
  }

  let timer
  const schedule = () => {
    clearInterval(timer)
    const sec = Math.max(2, vscode.workspace.getConfiguration('aetheria').get('intervaloSegundos') || 5)
    timer = setInterval(tick, sec * 1000)
  }
  schedule()
  tick()
  ctx.subscriptions.push({ dispose: () => clearInterval(timer) })
  ctx.subscriptions.push(vscode.workspace.onDidChangeConfiguration(e => e.affectsConfiguration('aetheria') && (schedule(), tick())))
  ctx.subscriptions.push(vscode.commands.registerCommand('aetheria.atualizar', tick))
  ctx.subscriptions.push(vscode.commands.registerCommand('aetheria.abrirReino', () => vscode.env.openExternal(vscode.Uri.parse(apiBase() + '/'))))
}

function deactivate() {}

module.exports = { activate, deactivate, toSnapshot, K, PCT }
