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
const output = resolve('tmp/spot-differences-qa')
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
  if (url.pathname === '/api/image/folders') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ folders: [{ id: 'portraits', name: 'Portraits' }, { id: 'landscapes', name: 'Landscapes' }] })); return }
  if (url.pathname === '/api/image') {
    const filtered = images.filter(image => (!url.searchParams.get('folderId') || image.folderId === url.searchParams.get('folderId')) && image.title.includes(url.searchParams.get('keyword') || ''))
    const offset = Number(url.searchParams.get('offset') || 0), limit = Number(url.searchParams.get('limit') || 24)
    res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ images: filtered.slice(offset, offset + limit), total: filtered.length, hasMore: offset + limit < filtered.length })); return
  }
  const picture = url.pathname.match(/^\/api\/image\/image-(\d+)\/(thumbnail|file)$/)
  if (picture && imageOnly) { res.setHeader('Content-Type', 'image/png'); res.end(await readFile(Number(picture[1]) % 2 ? portraitImageFixturePath : imageFixturePath)); return }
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
  const url = `http://127.0.0.1:${server.address().port}/video-quiz/differences`
  const saved = () => evaluate('JSON.parse(localStorage.getItem("myhome:video-puzzle:v1"))')
  const viewport = async (width, height, mobile = false) => { await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile }); await pause(150); assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'no page overflow') }
  const choosePoint = (x, y, side = 0) => evaluate(`{ const element = document.querySelectorAll('.difference-image')[${side}]; const box = element.getBoundingClientRect(); element.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1, clientX: box.left + box.width * ${x}, clientY: box.top + box.height * ${y} })); }`)
  await viewport(1440, 1000)
  await cdp('Page.navigate', { url })
  await until(() => evaluate('document.querySelectorAll(".image-option").length === 24 && document.querySelectorAll("#difference-audio option").length === 3'), 'difference setup')
  await click('.random-image')
  await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".difference-start").disabled'), 'random picture ready')
  await evaluate('{ const audio = document.querySelector("#difference-audio"); audio.value = "sound-b.m4a"; audio.dispatchEvent(new Event("change", { bubbles: true })); }')
  await click('input[value="hard"]')
  await screenshot('setup-desktop')
  await viewport(390, 844, true)
  await screenshot('setup-mobile')
  await viewport(1440, 1000)
  await click('.difference-start')
  await until(() => evaluate('document.querySelectorAll(".difference-image").length === 2'), 'generated image pair')
  const initial = await saved()
  assert.equal(initial.game, 'differences')
  assert.equal(initial.differences.length, 12)
  assert.equal(initial.interferenceAudio.fileName, 'sound-b.m4a')
  const changedImage = await evaluate('document.querySelectorAll(".difference-image img")[1].src')
  assert.notEqual(changedImage, initial.image)
  await screenshot('round-desktop')
  await viewport(390, 844, true)
  await screenshot('round-mobile')
  await evaluate('{ const mode = document.querySelector(".difference-tools select"); mode.value = "flip"; mode.dispatchEvent(new Event("change", { bubbles: true })); }')
  await until(() => evaluate('document.querySelectorAll(".difference-image").length === 1'), 'flip comparison')
  await screenshot('round-mobile-flip')
  await viewport(1440, 1000)
  await evaluate('{ const mode = document.querySelector(".difference-tools select"); mode.value = "split"; mode.dispatchEvent(new Event("change", { bubbles: true })); }')
  for (let i = 0; i < 3; i++) await choosePoint(initial.differences[i].x, initial.differences[i].y, i % 2)
  assert.equal((await saved()).found.length, 3)
  assert.equal(await evaluate('document.querySelectorAll(".difference-mark").length'), 6)
  const beforeRepeat = await saved()
  await choosePoint(initial.differences[0].x, initial.differences[0].y)
  assert.equal((await saved()).deadline, beforeRepeat.deadline)
  await choosePoint(0.001, 0.001)
  assert.equal((await saved()).deadline, beforeRepeat.deadline - 3000)
  assert.equal((await saved()).mistakes, 1)
  await cdp('Page.reload')
  await until(() => evaluate('document.querySelectorAll(".difference-image").length === 2'), 'same round restored')
  assert.deepEqual((await saved()).differences, initial.differences)
  assert.equal((await saved()).found.length, 3)
  assert.equal(await evaluate('document.querySelectorAll(".difference-image img")[1].src'), changedImage, 'modified image restores exactly')
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/video-quiz/puzzle")')
  await until(() => evaluate('!!document.querySelector(".empty-state a")'), 'unfinished game protected')
  await click('.empty-state a')
  await until(() => evaluate('document.querySelectorAll(".difference-image").length === 2'), 'return to differences')
  for (const region of initial.differences.slice(3)) await choosePoint(region.x, region.y)
  await until(() => evaluate('document.querySelector(".difference-complete h2")?.textContent.includes("全部找到了")'), 'all differences found')
  assert.equal((await saved()).phase, 'solved')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false)
  await click('.difference-complete button')
  await until(() => evaluate('!!document.querySelector(".difference-source-tabs")'), 'next round')
  await evaluate('document.querySelectorAll(".difference-source-tabs button")[1].click()')
  await cdp('DOM.enable')
  const doc = await cdp('DOM.getDocument')
  const input = await cdp('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '.puzzle-image-upload' })
  await cdp('DOM.setFileInputFiles', { nodeId: input.nodeId, files: [portraitImageFixturePath] })
  await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".difference-start").disabled'), 'uploaded portrait ready')
  await click('.difference-start')
  await until(() => evaluate('document.querySelectorAll(".difference-image").length === 2'), 'portrait difference round')
  assert.ok((await saved()).aspect < 1)
  await viewport(390, 844, true)
  await screenshot('portrait-mobile')
  await evaluate('window.differenceOriginalNow = Date.now; Date.now = () => window.differenceOriginalNow() + 1000000')
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'global timeout enforcement')
  await evaluate('Date.now = window.differenceOriginalNow; document.querySelector(".required-player").pause()')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/differences')
  assert.equal(await evaluate('!!document.querySelector(".global-watch-gate") && !document.querySelector(".shell-sidebar")'), true)
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/home")')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/differences')
  await click('.exit-open')
  await click('.draw-penalty')
  await until(() => evaluate('!!document.querySelector(".accept-penalty")'), 'penalty result')
  await click('.accept-penalty')
  await until(() => evaluate('!!document.querySelector(".difference-complete") && !document.querySelector(".global-watch-gate")'), 'penalty exit returns to game summary')
  assert.equal((await saved()).phase, 'exited')
  assert.deepEqual(errors, [])
  console.log(JSON.stringify({ ok: true, checks: ['library and upload', 'real modified image', 'both-side hit testing', 'duplicate protection', 'miss time cost', 'exact image and progress restoration', 'active-game protection', 'all-differences victory', 'portrait layout', 'global timeout enforcement', 'penalty exit'], screenshots: output }))
} finally {
  socket?.close()
  browser.kill()
  server.closeAllConnections()
  server.close()
}
