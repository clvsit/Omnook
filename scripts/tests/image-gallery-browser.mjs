// Browser smoke test with isolated fixture data; never connects to the media database.
import { createServer } from 'node:http'
import { readFile, mkdir, mkdtemp } from 'node:fs/promises'
import { resolve, extname } from 'node:path'
import { spawn } from 'node:child_process'
import assert from 'node:assert/strict'

const output = resolve('tmp/image-gallery-qa')
await mkdir(output, { recursive: true })
const profile = await mkdtemp(resolve(output, 'edge-'))
const folders = ['旅行', '建筑', '日常'].map((name, i) => ({ id: `f${i}`, name, imageCount: 10, totalImageCount: 10 }))
const photos = Array.from({ length: 30 }, (_, i) => ({ id: String(i), title: `${['山间清晨', '光与建筑', '日常片刻'][i % 3]} ${i + 1}`, originalName: `photo-${i}.jpg`, folderId: `f${i % 3}`, fileSize: 2048000, createdAt: '2026-11-20', imageVersion: '1' }))
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' }
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost')
  if (req.method !== 'GET') { res.writeHead(405); res.end(); return }
  if (url.pathname === '/api/image/folders') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ folders })); return }
  if (url.pathname === '/api/image') {
    const items = photos.filter(p => (!url.searchParams.get('folderId') || p.folderId === url.searchParams.get('folderId')) && p.title.includes(url.searchParams.get('keyword') || ''))
    res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ images: items, total: items.length, hasMore: false })); return
  }
  const photo = url.pathname.match(/^\/api\/image\/(\d+)\/(thumbnail|preview|file)$/)
  if (photo) {
    const i = Number(photo[1]), h = [480, 850, 600, 720][i % 4]
    const colors = [['#cbd9cf', '#8ca696', '#536d5b'], ['#e3d8bd', '#b5a385', '#7e805b'], ['#cbd8de', '#8eabb5', '#4d7280']][i % 3]
    res.setHeader('Content-Type', 'image/svg+xml')
    res.end(`<svg xmlns="http://www.w3.org/2000/svg" width="720" height="${h}" viewBox="0 0 720 ${h}"><rect width="720" height="${h}" fill="${colors[0]}"/><circle cx="520" cy="150" r="65" fill="#f7f2df"/><path d="M0 ${h}V${h * .7}L230 ${h * .25}L720 ${h}Z" fill="${colors[1]}"/><path d="M160 ${h}L560 ${h * .35}L720 ${h * .6}V${h}Z" fill="${colors[2]}"/></svg>`); return
  }
  if (url.pathname.startsWith('/api/')) { res.setHeader('Content-Type', 'application/json'); res.end('{}'); return }
  try {
    const path = url.pathname.startsWith('/assets/') ? resolve('dist', '.' + url.pathname) : resolve('dist/index.html')
    res.setHeader('Content-Type', mime[extname(path)] || 'application/octet-stream'); res.end(await readFile(path))
  } catch { res.writeHead(404); res.end() }
})
await new Promise(r => server.listen(0, '127.0.0.1', r))
const browser = spawn(process.env.EDGE_BINARY || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
], { windowsHide: true, stdio: 'ignore' })
const pause = ms => new Promise(r => setTimeout(r, ms))
async function until(fn, label) { for (let i = 0; i < 80; i++) { try { const value = await fn(); if (value) return value } catch {} await pause(100) } throw new Error(`Timed out: ${label}`) }
let socket
try {
  const port = await until(async () => (await readFile(resolve(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0], 'Edge startup')
  const target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' }).then(r => r.json())
  socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise(r => socket.addEventListener('open', r, { once: true }))
  let nextId = 0; const pending = new Map(), errors = []
  socket.addEventListener('message', event => { const msg = JSON.parse(event.data); if (msg.id) { const item = pending.get(msg.id); pending.delete(msg.id); msg.error ? item.reject(msg.error) : item.resolve(msg.result) } if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text) })
  function cdp(method, params = {}) { return new Promise((resolve, reject) => { const id = ++nextId; pending.set(id, { resolve, reject }); socket.send(JSON.stringify({ id, method, params })) }) }
  async function evaluate(expression) { const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (result.exceptionDetails) throw new Error(result.exceptionDetails.text); return result.result.value }
  const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`)
  async function screenshot(name) { const { data } = await cdp('Page.captureScreenshot', { format: 'png' }); const { writeFile } = await import('node:fs/promises'); await writeFile(resolve(output, name + '.png'), Buffer.from(data, 'base64')) }
  await cdp('Runtime.enable'); await cdp('Page.enable')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  await cdp('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/images` })
  await until(() => evaluate('document.querySelectorAll(".im-card").length > 5'), 'gallery')
  await pause(800)
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true)
  assert.equal(await evaluate('new Set([...document.querySelectorAll(".im-card-thumb")].map(e => Math.round(e.getBoundingClientRect().height))).size > 1'), true)
  await screenshot('desktop')
  await click('.im-check input')
  await until(() => evaluate('document.querySelector(".im-selection-bar strong")?.textContent === "1"'), 'quick select')
  await screenshot('selection')
  await click('.im-selection-bar button:nth-of-type(2)')
  await until(() => evaluate('!!document.querySelector(".im-details-drawer") && document.activeElement.matches(".im-details-drawer input")'), 'edit selected title')
  await click('.im-close-btn')
  await click('.im-theater-trigger')
  await until(() => evaluate('!!document.querySelector(".im-theater")'), 'theater')
  await click('.im-theater-head-actions button[title="关闭影院模式"]')
  await click('.im-close-btn')
  await evaluate('const search = document.querySelector(".im-search input"); search.value = "没有匹配的图片"; search.dispatchEvent(new Event("input", { bubbles: true }))')
  await until(() => evaluate('document.querySelector(".im-gallery-scroll")?.textContent.includes("无匹配结果")'), 'empty search')
  await evaluate('document.querySelector(".im-search input").value = ""; document.querySelector(".im-search input").dispatchEvent(new Event("input", { bubbles: true }))')
  await until(() => evaluate('document.querySelectorAll(".im-card").length > 5'), 'restore gallery')
  await click('.im-upload-btn')
  await until(() => evaluate('document.querySelector(".im-modal h3")?.textContent === "选择上传目录"'), 'upload destination')
  await click('.im-modal .im-btn-ghost')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true })
  await pause(600)
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true)
  assert.equal(await evaluate('document.querySelector(".im-gallery-scroll").clientHeight > 100'), true)
  assert.equal(await evaluate('getComputedStyle(document.querySelector(".shell-nav")).flexDirection'), 'row')
  await click('.im-mobile-folders')
  assert.equal(await evaluate('document.querySelector("#image-folders").classList.contains("is-open")'), true)
  await click('.im-mobile-folders')
  await screenshot('mobile')
  assert.deepEqual(errors, [])
  console.log('PASS: desktop/mobile layout, variable image ratios, quick selection, title editing, theater, search and upload destination. Screenshots: ' + output)
  await cdp('Browser.close')
} finally { socket?.close(); browser.kill(); server.close() }
