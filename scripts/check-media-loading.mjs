// Offline browser smoke test. Run after pnpm build; uses a temporary Edge profile.
import { createServer } from 'node:http'
import { readFile, mkdtemp, rm } from 'node:fs/promises'
import { join, resolve, extname, dirname, basename } from 'node:path'
import { tmpdir } from 'node:os'
import { spawn } from 'node:child_process'
import assert from 'node:assert/strict'

const root = resolve('dist')
let items = Array.from({ length: 1000 }, (_, i) => ({ id: String(i), title: `Photo ${String(i).padStart(4, '0')}`, originalName: `${i}.png`, folderId: 'folder', fileSize: 100,
  createdAt: new Date(2026, 0, 1, 0, 0, 1000 - i).toISOString(), description: '', imageVersion: '1' }))
const pages = [], errors = []
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost')
  const json = data => { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify(data)) }
  if (url.pathname === '/api/image/folders') return json({ folders: [{ id: 'folder', name: 'Album', imageCount: items.length, totalImageCount: items.length, childCount: 0 }] })
  if (url.pathname === '/api/image') {
    const offset = Number(url.searchParams.get('offset') || 0), limit = Number(url.searchParams.get('limit') || 120)
    pages.push(offset)
    const keyword = url.searchParams.get('keyword') || ''
    const result = items.filter(item => item.title.includes(keyword))
    return json({ images: result.slice(offset, offset + limit), total: result.length, hasMore: offset + limit < result.length })
  }
  if (req.method === 'POST' && url.pathname === '/api/image/batch-delete') {
    let body = ''; for await (const chunk of req) body += chunk
    const ids = new Set(JSON.parse(body).ids)
    items = items.filter(item => !ids.has(item.id))
    return json({ success: true, count: ids.size })
  }
  if (req.method === 'PUT' && /^\/api\/image\/[^/]+$/.test(url.pathname)) {
    let body = ''; for await (const chunk of req) body += chunk
    const image = items.find(item => item.id === url.pathname.split('/').pop())
    Object.assign(image, JSON.parse(body))
    return json({ success: true, image })
  }
  if (/^\/api\/image\/[^/]+\/(thumbnail|preview|file)$/.test(url.pathname)) {
    res.setHeader('Content-Type', 'image/svg+xml')
    return res.end('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360"><rect width="480" height="360" fill="#b7dcd3"/></svg>')
  }
  if (url.pathname === '/api/search') {
    const q = url.searchParams.get('q') || ''
    setTimeout(() => json({ total: 1, groups: [{ type: 'image', label: 'Images', total: 1, items: [{ type: 'image', id: q, title: q, href: '/images' }] }] }), q === 'slow' ? 600 : 10)
    return
  }
  if (url.pathname.startsWith('/api/')) return json({})
  try {
    const path = url.pathname.startsWith('/assets/') ? join(root, url.pathname) : join(root, 'index.html')
    res.setHeader('Content-Type', ({ '.js': 'application/javascript', '.css': 'text/css', '.html': 'text/html' })[extname(path)] || 'application/octet-stream')
    res.end(await readFile(path))
  } catch { res.statusCode = 404; res.end() }
})
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
const base = `http://127.0.0.1:${server.address().port}`
const profile = await mkdtemp(join(tmpdir(), 'myhome-media-test-'))
const edge = spawn(process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--disable-background-networking', '--window-size=1440,1000', 'about:blank',
], { windowsHide: true, stdio: 'ignore' })
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
let socket, sequence = 0
const pending = new Map()
async function poll(fn, label) {
  for (let n = 0; n < 100; n++) { const result = await fn(); if (result) return result; await sleep(100) }
  throw new Error(`Timed out: ${label}`)
}
try {
  const port = await poll(async () => { try { return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0] } catch { return null } }, 'Edge startup')
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json()
  socket = new WebSocket(targets.find(target => target.type === 'page').webSocketDebuggerUrl)
  await new Promise(resolve => socket.addEventListener('open', resolve, { once: true }))
  socket.addEventListener('message', event => {
    const data = JSON.parse(event.data)
    if (data.id) { const request = pending.get(data.id); pending.delete(data.id); data.error ? request.reject(data.error) : request.resolve(data.result) }
    if (data.method === 'Runtime.exceptionThrown') errors.push(data.params.exceptionDetails.text)
  })
  const cdp = (method, params = {}) => new Promise((resolve, reject) => { const id = ++sequence; pending.set(id, { resolve, reject }); socket.send(JSON.stringify({ id, method, params })) })
  const evaluate = async expression => {
    const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails))
    return result.result.value
  }
  await cdp('Runtime.enable')
  await cdp('Page.navigate', { url: `${base}/images` })
  await poll(() => evaluate('document.querySelectorAll(".im-card").length > 0'), 'image cards')
  assert.deepEqual(pages, [0])
  const first = await evaluate('({ count: document.querySelectorAll(".im-card").length, src: document.querySelector(".im-card img").getAttribute("src"), title: document.querySelector(".im-card-title").textContent })')
  assert.ok(first.count < 80)
  assert.ok(first.src.includes('/thumbnail?'))
  await evaluate('(()=>{ const el = document.querySelector(".im-image-grid").parentElement; el.scrollTop=el.scrollHeight; el.dispatchEvent(new Event("scroll")); })()')
  await poll(async () => pages.some(offset => offset === 120), 'next server page')
  await sleep(300)
  assert.ok(pages.length <= 3, `Scroll must not eagerly load the entire library: ${pages}`)
  assert.ok(await evaluate('document.querySelectorAll(".im-card").length < 80'))
  await evaluate('document.querySelector(".im-card").dispatchEvent(new MouseEvent("dblclick", {bubbles:true}))')
  await poll(() => evaluate('Boolean(document.querySelector(".im-theater-image"))'), 'theater')
  assert.ok(await evaluate('document.querySelector(".im-theater-image").getAttribute("src").includes("/preview?")'))
  assert.ok(await evaluate('document.querySelectorAll(".im-filmstrip button").length <= 40'))
  // Edit and delete use mutation responses instead of fetching the whole index again.
  await evaluate('window.dispatchEvent(new KeyboardEvent("keydown", {key:"Escape",bubbles:true}))')
  await evaluate('document.dispatchEvent(new KeyboardEvent("keydown", {key:"Escape",bubbles:true}))')
  await evaluate('document.querySelector(".im-card").click()')
  await poll(() => evaluate('Boolean(document.querySelector(".im-details-drawer input.im-input"))'), 'image editor')
  const requestsBeforeEdit = pages.length
  await evaluate(`(()=>{const input=document.querySelector('.im-details-drawer input.im-input');input.value='Renamed locally';input.dispatchEvent(new Event('input',{bubbles:true}));})()`)
  await evaluate('document.querySelector(".im-save-btn").click()')
  await poll(() => items.some(item => item.title === 'Renamed locally'), 'save metadata')
  await sleep(100)
  assert.equal(pages.length, requestsBeforeEdit)
  await evaluate('document.querySelector(".im-select-mode-btn").click()')
  await evaluate('document.querySelectorAll(".im-check input")[0].click()')
  await evaluate('document.querySelectorAll(".im-check input")[1].click()')
  await poll(() => evaluate('document.querySelector(".im-selection-bar strong")?.textContent === "2"'), 'batch selection')
  await evaluate('document.querySelector(".im-selection-bar button.danger").click()')
  await poll(() => evaluate('Boolean(document.querySelector(".app-dialog-confirm"))'), 'delete confirm')
  await evaluate('document.querySelector(".app-dialog-confirm").click()')
  await poll(() => items.length === 998, 'batch deletion')
  await sleep(100)
  assert.equal(pages.length, requestsBeforeEdit)
  await cdp('Page.navigate', { url: `${base}/search` })
  await poll(() => evaluate('Boolean(document.querySelector(".search-box input"))'), 'search page')
  const type = text => evaluate(`(()=>{const input=document.querySelector('.search-box input');input.value=${JSON.stringify(text)};input.dispatchEvent(new Event('input',{bubbles:true}));})()`)
  await type('slow'); await sleep(250); await type('fast')
  await poll(() => evaluate('document.querySelector(".search-hit strong")?.textContent === "fast"'), 'latest search result')
  await sleep(650)
  assert.equal(await evaluate('document.querySelector(".search-hit strong").textContent'), 'fast')
  await type('')
  await sleep(100)
  assert.equal(await evaluate('document.querySelectorAll(".search-hit").length'), 0)
  assert.equal(errors.length, 0, JSON.stringify(errors))
  console.log(JSON.stringify({ passed: true, initialRenderedCards: first.count, serverPageOffsets: pages, checks: ['virtual grid', 'pagination', 'thumbnail and preview URLs', 'bounded filmstrip', 'local metadata update', 'batch deletion', 'stale search suppression', 'clear search', 'no runtime exceptions'] }))
} finally {
  socket?.close()
  edge.kill()
  server.closeAllConnections()
  await new Promise(resolve => server.close(resolve))
  await sleep(500)
  // The path is exclusively the directory returned by mkdtemp above.
  assert.equal(dirname(resolve(profile)), resolve(tmpdir()))
  assert.ok(basename(profile).startsWith('myhome-media-test-'))
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {})
}
