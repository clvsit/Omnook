// Isolated fixture server: no requests reach the user's media service.
import { createServer } from 'node:http'
import { readFile, mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve, extname } from 'node:path'
import { spawn, spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'

const imageOnly = true
const hdCaptureOnly = process.argv.includes('--hd-capture-only')
const before = false
const portraitOnly = false
const output = resolve('tmp/memory-match-qa')
await mkdir(output, { recursive: true })
const profile = await mkdtemp(resolve(output, 'edge-'))
const fixturePath = resolve(profile, 'fixture.mp4')
const generated = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', hdCaptureOnly ? 'testsrc2=s=1920x1080:r=24:d=12' : 'testsrc2=s=640x360:r=24:d=12', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=12', '-c:a', 'aac', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', fixturePath], { windowsHide: true })
if (generated.status !== 0) throw new Error('Unable to generate video fixture: ' + generated.stderr)
const portraitFixturePath = resolve(profile, 'portrait.mp4')
const portrait = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=360x640:r=24:d=12', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=12', '-c:a', 'aac', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', portraitFixturePath], { windowsHide: true })
if (portrait.status !== 0) throw new Error('Unable to generate portrait video')
const imageFixturePath = resolve(profile, 'landscape.png')
const portraitImageFixturePath = resolve(profile, 'portrait.png')
const audioFixturePath = resolve(profile, 'sound.m4a')
if (imageOnly) {
  const sound = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', fixturePath, '-vn', '-c:a', 'copy', audioFixturePath], { windowsHide: true })
  if (sound.status !== 0) throw new Error('Unable to generate audio fixture')
  for (const [videoFile, imageFile] of [[fixturePath, imageFixturePath], [portraitFixturePath, portraitImageFixturePath]]) {
    const image = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', videoFile, '-frames:v', '1', imageFile], { windowsHide: true })
    if (image.status !== 0) throw new Error('Unable to generate image fixture')
  }
}
const images = Array.from({ length: 30 }, (_, i) => ({ id: `image-${i}`, title: `${i % 2 ? 'Portrait' : 'Landscape'} ${i}`, originalName: `sample-${i}.png`, folderId: i % 2 ? 'portraits' : 'landscapes', imageVersion: '1' }))
const videos = Array.from({ length: 2 }, (_, i) => ({ fileName: `sample-${i}.mp4`, title: ['沿着海岸线，去看一次日落', '城市漫游 · 寻找日常里的光', '山野之间的慢时光', '一个人的周末记录'][i % 4] + (i > 3 ? ` ${i + 1}` : ''), author: ['日常放映室', '慢游笔记', '光影之间'][i % 3], ...(i === 0 ? { dance: '花吻', cast: 'single' } : {}), orientation: i % 4 === 2 ? 'portrait' : 'landscape', displayWidth: i % 4 === 2 ? 720 : 1280, displayHeight: i % 4 === 2 ? 1280 : 720, playCount: 12 + i * 3 }))
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' }
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost')
  if (imageOnly && (url.pathname === '/api/audio/info' || url.pathname === '/api/audio/scan')) { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ audios: [{ fileName: 'sound-a.m4a', title: 'Sound A' }, { fileName: 'sound-b.m4a', title: 'Sound B' }] })); return }
  if (imageOnly && url.pathname.startsWith('/api/audio/file/')) { res.setHeader('Content-Type', 'audio/mp4'); res.end(await readFile(audioFixturePath)); return }
  if (url.pathname === '/api/image/folders') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ folders: [{ id: 'portraits', name: '人像目录', imageCount: 15 }, { id: 'landscapes', name: '风景目录', imageCount: 15 }, { id: 'few', name: '图片不足目录', imageCount: 0 }] })); return }
  if (url.pathname === '/api/image') {
    const filtered = images.filter(image => (!url.searchParams.get('folderId') || image.folderId === url.searchParams.get('folderId')) && image.title.includes(url.searchParams.get('keyword') || ''))
    const offset = Number(url.searchParams.get('offset') || 0), limit = Number(url.searchParams.get('limit') || 24)
    res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ images: filtered.slice(offset, offset + limit), total: filtered.length, hasMore: offset + limit < filtered.length })); return
  }
  const picture = url.pathname.match(/^\/api\/image\/image-(\d+)\/(thumbnail|preview|file)$/)
  if (picture && imageOnly) { const n = Number(picture[1]); res.setHeader('Content-Type', 'image/svg+xml'); res.end(`<svg xmlns="http://www.w3.org/2000/svg" width="${n % 2 ? 300 : 480}" height="${n % 2 ? 480 : 300}"><rect width="100%" height="100%" fill="hsl(${n * 31} 55% 78%)"/><circle cx="130" cy="140" r="${30 + n}" fill="hsl(${n * 47} 65% 35%)"/><text x="40" y="230" font-size="60" fill="#223">${n + 1}</text></svg>`); return }
  if (url.pathname === '/api/video/info' || url.pathname === '/api/video/scan') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ success: true, videos })); return }
  if (url.pathname.startsWith('/api/video/file/')) {
    const data = await readFile(url.pathname.endsWith('sample-1.mp4') ? portraitFixturePath : fixturePath)
    res.setHeader('Content-Type', 'video/mp4')
    res.setHeader('Accept-Ranges', 'bytes')
    const range = req.headers.range?.match(/bytes=(\d+)-(\d*)/)
    if (range) {
      const start = Number(range[1]), end = range[2] ? Math.min(data.length - 1, Number(range[2])) : data.length - 1
      res.writeHead(206, { 'Content-Range': `bytes ${start}-${end}/${data.length}`, 'Content-Length': end - start + 1 })
      res.end(data.subarray(start, end + 1))
    } else { res.setHeader('Content-Length', data.length); res.end(data) }
    return
  }
  if (url.pathname.startsWith('/api/video/thumbnail/')) { res.writeHead(404); res.end(); return }
  if (url.pathname.startsWith('/api/')) { res.setHeader('Content-Type', 'application/json'); res.end('{}'); return }
  try {
    if (before) {
      const upstream = await fetch('http://127.0.0.1:5175' + url.pathname + url.search)
      res.setHeader('Content-Type', upstream.headers.get('content-type') || 'text/plain'); res.end(Buffer.from(await upstream.arrayBuffer())); return
    }
    const path = url.pathname.startsWith('/assets/') ? resolve('dist', '.' + url.pathname) : resolve('dist/index.html')
    res.setHeader('Content-Type', mime[extname(path)] || 'application/octet-stream'); res.end(await readFile(path))
  } catch { res.writeHead(404); res.end() }
})
await new Promise(r => server.listen(0, '127.0.0.1', r))
const browser = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { windowsHide: true, stdio: 'ignore' })
const pause = ms => new Promise(r => setTimeout(r, ms))
async function until(fn, label) { for (let i = 0; i < 100; i++) { try { const value = await fn(); if (value) return value } catch {} await pause(100) } throw new Error(`Timed out: ${label}`) }
let socket
try {
  const port = await until(async () => (await readFile(resolve(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0], 'browser startup')
  const target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' }).then(r => r.json())
  socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise(r => socket.addEventListener('open', r, { once: true }))
  let id = 0; const pending = new Map(), errors = []
  socket.addEventListener('message', event => { const msg = JSON.parse(event.data); if (msg.id) { const item = pending.get(msg.id); pending.delete(msg.id); msg.error ? item.reject(msg.error) : item.resolve(msg.result) } if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text) })
  function cdp(method, params = {}) { return new Promise((resolve, reject) => { const key = ++id; pending.set(key, { resolve, reject }); socket.send(JSON.stringify({ id: key, method, params })) }) }
  async function evaluate(expression) { const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true }); if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails)); return result.result.value }
  const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`)
  async function screenshot(name) { await evaluate('scrollTo(0,0)'); await pause(150); const metrics = await cdp('Page.getLayoutMetrics'); const { data } = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: metrics.cssContentSize.width, height: metrics.cssContentSize.height, scale: 1 } }); await writeFile(resolve(output, name + '.png'), Buffer.from(data, 'base64')) }
  await cdp('Runtime.enable'); await cdp('Page.enable')
  const url = `http://127.0.0.1:${server.address().port}/video-quiz/memory-match`
  const saved = () => evaluate('JSON.parse(localStorage.getItem("myhome:video-puzzle:v1"))')
  const viewport = async (width, height, mobile = false) => { await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile }); await pause(200); assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'no page overflow') }
  const flip = index => click(`.memory-card:nth-child(${index + 1})`)
  await viewport(1440, 1000)
  await cdp('Page.navigate', { url })
  await until(() => evaluate('!!document.querySelector(".start") && !document.querySelector(".start").disabled'), 'media and directory ready')
  await evaluate('{ const el = document.querySelector("#memory-folder"); el.value = "few"; el.dispatchEvent(new Event("change", { bubbles: true })); }')
  await until(() => evaluate('document.querySelector(".hint.error")?.textContent.includes("至少需要")'), 'insufficient directory blocked')
  assert.equal(await evaluate('document.querySelector(".start").disabled'), true)
  await evaluate('{ const el = document.querySelector("#memory-folder"); el.value = "landscapes"; el.dispatchEvent(new Event("change", { bubbles: true })); const audio = document.querySelector("#difference-audio"); audio.value = "sound-b.m4a"; audio.dispatchEvent(new Event("change", { bubbles: true })); }')
  await until(() => evaluate('!document.querySelector(".start").disabled'), 'selected directory ready')
  await screenshot('setup-desktop')
  await viewport(390, 844, true); await screenshot('setup-mobile'); await viewport(1440, 1000)
  await click('.start')
  await until(() => evaluate('document.querySelectorAll(".memory-card").length === 12'), 'cards generated')
  assert.equal(await evaluate('document.querySelector(".memory-progress").getBoundingClientRect().height >= 16'), true, 'progress text is fully visible')
  const initial = await saved()
  assert.equal(initial.game, 'memory'); assert.equal(initial.folder.id, 'landscapes'); assert.equal(initial.interferenceAudio.fileName, 'sound-b.m4a')
  assert.ok(initial.images.every(image => Number(image.id.split('-')[1]) % 2 === 0))
  assert.equal(new Set(initial.images.map(image => image.id)).size, 6)
  assert.equal(await evaluate('document.querySelectorAll(".memory-card.revealed").length'), 12)
  await cdp('Page.reload')
  await until(() => evaluate('document.querySelectorAll(".memory-card").length === 12'), 'preview restores')
  assert.equal((await saved()).previewUntil, initial.previewUntil); assert.equal((await saved()).deadline, initial.deadline)
  await until(() => evaluate('document.querySelectorAll(".memory-card.revealed").length === 0'), 'preview automatically ends')
  await cdp('Page.bringToFront'); await cdp('Emulation.setFocusEmulationEnabled', { enabled: true })
  await evaluate('document.querySelector(".memory-card").focus()')
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', text: '\r', unmodifiedText: '\r', windowsVirtualKeyCode: 13 })
  await cdp('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
  await until(async () => (await saved()).openCards.length === 1, 'keyboard flip')
  const mismatch = initial.deck.findIndex(face => face !== initial.deck[0])
  await flip(mismatch)
  assert.equal((await saved()).mistakes, 1)
  assert.equal(await evaluate('Array.from(document.querySelectorAll(".memory-card")).every(card => card.disabled)'), true)
  await until(async () => (await saved()).openCards.length === 0, 'mismatch covered')
  const mate = initial.deck.findIndex((face, i) => i !== 0 && face === initial.deck[0])
  await flip(0); await flip(mate)
  assert.equal((await saved()).matched.length, 2)
  assert.ok(await evaluate('document.querySelector(".memory-progress").textContent.includes("1 / 6")'), 'matched pair counter updates')
  const first = initial.deck.findIndex((_, i) => i !== 0 && i !== mate)
  await flip(first); await cdp('Page.reload')
  await until(() => evaluate('document.querySelectorAll(".memory-card").length === 12'), 'progress restores')
  assert.deepEqual((await saved()).openCards, [first]); assert.deepEqual((await saved()).deck, initial.deck); assert.deepEqual((await saved()).images, initial.images)
  assert.equal((await saved()).matched.length, 2)
  const second = initial.deck.findIndex((face, i) => i !== first && face === initial.deck[first])
  await flip(second)
  for (let face = 0; face < 6; face++) { const current = await saved(); const positions = current.deck.map((value, i) => value === face && !current.matched.includes(i) ? i : -1).filter(i => i >= 0); for (const index of positions) await flip(index) }
  await until(() => evaluate('document.querySelector(".complete h2")?.textContent.includes("全部配对成功")'), 'victory')
  assert.equal((await saved()).phase, 'solved')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false)
  await click('.complete button')
  await until(() => evaluate('!!document.querySelector(".start") && !document.querySelector(".start").disabled'), 'new setup')
  await click('input[value="hard"]'); await click('.start')
  await until(() => evaluate('document.querySelectorAll(".memory-card").length === 30'), 'hard round 15 pairs')
  await screenshot('preview-desktop')
  await until(() => evaluate('document.querySelectorAll(".memory-card.revealed").length === 0'), 'hard preview ends')
  await screenshot('round-desktop'); await viewport(390, 844, true); await screenshot('round-mobile')
  await flip(0); await screenshot('round-mobile-open')
  await evaluate('window.memoryOriginalNow = Date.now; Date.now = () => window.memoryOriginalNow() + 1000000')
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'global timeout enforcement')
  await evaluate('Date.now = window.memoryOriginalNow; document.querySelector(".required-player").pause()')
  assert.equal(await evaluate('!!document.querySelector(".global-watch-gate") && !document.querySelector(".shell-sidebar")'), true)
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/home")')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/memory-match')
  await click('.exit-open'); await click('.draw-penalty')
  await until(() => evaluate('!!document.querySelector(".accept-penalty")'), 'penalty result')
  await click('.accept-penalty')
  await until(() => evaluate('!!document.querySelector(".complete") && !document.querySelector(".global-watch-gate")'), 'penalty exit returns to memory')
  assert.equal((await saved()).phase, 'exited'); assert.deepEqual(errors, [])
  console.log(JSON.stringify({ ok: true, checks: ['specified-directory random sampling', 'insufficient images', 'preview restoration and automatic cover', 'keyboard flip', 'mismatch delay', 'matching progress', 'exact saved deck and images', 'victory', 'hard difficulty', 'responsive layout', 'global timeout and route guard', 'penalty exit'], screenshots: output }))
} finally {
  socket?.close(); browser.kill(); server.closeAllConnections(); server.close()
}
