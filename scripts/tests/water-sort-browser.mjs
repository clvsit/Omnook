import { generateWaterBoard } from '../../src/utils/waterSort.js'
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
const output = resolve('tmp/water-sort-qa')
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
async function until(fn, label, attempts = 100) { for (let i = 0; i < attempts; i++) { try { const value = await fn(); if (value) return value } catch {} await pause(100) } throw new Error(`Timed out: ${label}`) }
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
  const url = `http://127.0.0.1:${server.address().port}/video-quiz/water-sort`
  const saved = () => evaluate('JSON.parse(localStorage.getItem("myhome:video-puzzle:v1"))')
  const viewport = async (width, height, mobile = false) => { await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile }); await pause(150); assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'no page overflow') }
  const pour = async (from, to) => {
    await until(() => evaluate('!!document.querySelector(".water-playfield .water-tube") && !document.querySelector(".water-playfield .water-tube").disabled'), 'pour animation settled')
    await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${from}].click()`)
    await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${to}].click()`)
  }
  await viewport(1440, 1000)
  await cdp('Page.navigate', { url })
  await until(() => evaluate('!!document.querySelector(".water-start") && !document.querySelector(".water-start").disabled'), 'water setup')
  await screenshot('setup-desktop')
  await viewport(390, 844, true)
  await screenshot('setup-mobile')
  await viewport(1440, 1000)
  await evaluate('Math.random = () => 0.42')
  const generated = generateWaterBoard(4, () => 0.42)
  await click('.water-start')
  await until(() => evaluate('document.querySelectorAll(".water-playfield .water-tube").length === 6'), 'four-color board')
  const initial = await saved()
  assert.deepEqual(initial.tubes, generated.tubes)
  assert.equal(initial.game, 'water')
  assert.equal(initial.extraTubeUnlocked, false)
  assert.equal(await evaluate('document.querySelectorAll(".water-playfield .water-tube.locked").length'), 1)
  await cdp('Page.bringToFront')
  await cdp('Emulation.setFocusEmulationEnabled', { enabled: true })
  await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${initial.lockedTube}].click()`)
  await until(() => evaluate('document.querySelector(".water-ad-video")?.readyState >= 2'), 'unlock video ready')
  await until(async () => (await saved()).adUnlock?.watched > 0.2, 'normal playback credited')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false, 'interference pauses while watching unlock video')
  const beforeSeek = (await saved()).adUnlock.watched
  await evaluate('document.querySelector(".water-ad-video").currentTime = document.querySelector(".water-ad-video").duration - 1')
  await pause(250)
  assert.ok((await saved()).adUnlock.watched - beforeSeek < 1, 'seeking does not add skipped seconds')
  await evaluate('document.querySelector(".water-ad-video").playbackRate = 2')
  await pause(100)
  assert.equal(await evaluate('document.querySelector(".water-ad-video").playbackRate'), 1)
  await evaluate('document.querySelector(".water-ad-video").pause()')
  const pausedProgress = (await saved()).adUnlock.watched
  await pause(500)
  assert.equal((await saved()).adUnlock.watched, pausedProgress)
  await screenshot('unlock-video-desktop')
  await viewport(390, 844, true)
  await screenshot('unlock-video-mobile')
  await click('.close-water-ad')
  assert.equal((await saved()).extraTubeUnlocked, false)
  const retainedAd = (await saved()).adUnlock
  await cdp('Page.reload')
  await until(() => evaluate('!!document.querySelector(".water-playfield")'), 'partial video watch restored')
  assert.equal((await saved()).adUnlock.video.fileName, retainedAd.video.fileName)
  assert.equal((await saved()).adUnlock.watched, retainedAd.watched)
  await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${initial.lockedTube}].click()`)
  await until(() => evaluate('document.querySelector(".water-ad-video")?.readyState >= 2'), 'resume unlock video')
  await until(async () => (await saved()).extraTubeUnlocked === true, '30 actual playback seconds unlock the extra tube', 450)
  await until(() => evaluate('!document.querySelector(".water-unlock-dialog")'), 'unlock dialog closes automatically')
  assert.equal((await saved()).adUnlock.watched, 30)
  assert.equal((await saved()).deadline, initial.deadline)
  assert.equal(await evaluate('document.querySelectorAll(".water-playfield .water-tube.locked").length'), 0)
  await viewport(1440, 1000)

  const emptyIndex = initial.tubes.findIndex(tube => !tube.length)
  await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${emptyIndex}].click()`)
  assert.equal((await saved()).moves, 0)
  const first = generated.solution[0]
  await pour(first.from, first.to)
  await until(async () => (await saved()).moves === 1, 'first pour saved')
  await until(() => evaluate('!document.querySelector(".water-undo").disabled'), 'undo ready')
  await click('.water-undo')
  await until(() => evaluate('document.querySelector(".water-ad-video")?.readyState >= 2'), 'undo reward video ready')
  assert.equal((await saved()).undoCredits, 0)
  assert.equal((await saved()).moves, 1, 'opening an ad does not undo a move')
  await until(async () => (await saved()).adUndo?.watched > 0.2, 'partial undo watch')
  await click('.close-water-ad')
  const partialUndo = (await saved()).adUndo
  assert.equal((await saved()).undoCredits, 0)
  await cdp('Page.reload')
  await until(() => evaluate('!!document.querySelector(".water-undo")'), 'undo ad reload')
  assert.equal((await saved()).adUndo.id, partialUndo.id)
  assert.equal((await saved()).adUndo.watched, partialUndo.watched)
  await click('.water-undo')
  await until(() => evaluate('document.querySelector(".water-ad-video")?.readyState >= 2'), 'undo video resumed')
  await until(async () => (await saved()).undoCredits === 1, '30 seconds awards exactly one undo', 450)
  await until(() => evaluate('!document.querySelector(".water-unlock-dialog")'), 'undo reward dialog closes')
  assert.equal((await saved()).adUndo.rewarded, true)
  assert.equal((await saved()).moves, 1, 'credit is not consumed until an undo is requested')
  const completedUndoId = (await saved()).adUndo.id
  await screenshot('undo-credit-desktop')
  await viewport(390, 844, true)
  await screenshot('undo-credit-mobile')
  await viewport(1440, 1000)
  await click('.water-undo')
  assert.equal((await saved()).undoCredits, 0)
  assert.deepEqual((await saved()).tubes, initial.tubes)
  assert.equal((await saved()).deadline, initial.deadline)
  await pour(first.from, first.to)
  await until(() => evaluate('!document.querySelector(".water-undo").disabled'), 'another undo requires a new video')
  await click('.water-undo')
  await until(() => evaluate('document.querySelector(".water-ad-video")?.readyState >= 2'), 'new undo ad')
  assert.notEqual((await saved()).adUndo.id, completedUndoId)
  assert.equal((await saved()).adUndo.rewarded, false)
  assert.equal((await saved()).undoCredits, 0)
  await click('.close-water-ad')
  await until(() => evaluate('!document.querySelector(".water-restart").disabled'), 'restart ready')
  await click('.water-restart')
  assert.deepEqual((await saved()).tubes, initial.tubes)
  assert.equal((await saved()).deadline, initial.deadline)
  assert.equal((await saved()).restarts, 1)
  await pour(first.from, first.to)
  const progress = await saved()
  await cdp('Page.reload')
  await until(() => evaluate('document.querySelectorAll(".water-playfield .water-tube").length === 6'), 'water progress restored')
  assert.deepEqual((await saved()).tubes, progress.tubes)
  assert.equal((await saved()).deadline, initial.deadline)
  assert.equal((await saved()).history.length, 1)
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/video-quiz/differences")')
  await until(() => evaluate('!!document.querySelector(".other-game a")'), 'unfinished water round protected')
  await click('.other-game a')
  await until(() => evaluate('!!document.querySelector(".water-playfield")'), 'return to water round')
  for (const move of generated.solution.slice(1)) await pour(move.from, move.to)
  await until(() => evaluate('document.querySelector(".water-complete h2")?.textContent.includes("所有颜色归位")'), 'water puzzle solved')
  assert.equal((await saved()).phase, 'solved')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false)
  await click('.water-complete > button')
  await until(() => evaluate('!!document.querySelector(".water-start") && !document.querySelector(".water-start").disabled'), 'next round setup')
  await click('input[value="hard"]')
  await click('.water-start')
  await until(() => evaluate('document.querySelectorAll(".water-playfield .water-tube").length === 10'), 'eight-color board')
  await screenshot('round-desktop')
  await viewport(390, 844, true)
  await screenshot('round-mobile')
  const fullIndex = (await saved()).tubes.findIndex(tube => tube.length)
  await cdp('Page.bringToFront')
  await cdp('Emulation.setFocusEmulationEnabled', { enabled: true })
  await evaluate(`document.querySelectorAll('.water-playfield .water-tube')[${fullIndex}].focus()`)
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', text: '\r', unmodifiedText: '\r', windowsVirtualKeyCode: 13 })
  await cdp('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
  assert.equal(await evaluate('!!document.querySelector(".water-playfield .water-tube.selected")'), true, 'keyboard can select a tube')
  await evaluate('window.waterOriginalNow = Date.now; Date.now = () => window.waterOriginalNow() + 1000000')
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'global water timeout')
  await evaluate('Date.now = window.waterOriginalNow; document.querySelector(".required-player").pause()')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/water-sort')
  assert.equal(await evaluate('!!document.querySelector(".global-watch-gate") && !document.querySelector(".shell-sidebar")'), true)
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/home")')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/water-sort')
  await click('.exit-open')
  await click('.draw-penalty')
  await until(() => evaluate('!!document.querySelector(".accept-penalty")'), 'penalty result')
  await click('.accept-penalty')
  await until(() => evaluate('!!document.querySelector(".water-complete") && !document.querySelector(".global-watch-gate")'), 'water penalty exit summary')
  assert.equal((await saved()).phase, 'exited')
  assert.deepEqual(errors, [])
  console.log(JSON.stringify({ ok: true, checks: ['solvable generated board', 'one free empty tube', '30-second normal video unlock', 'seek/rate/pause credit guards', 'partial ad progress restore', 'pouring', '30-second undo reward', 'single-use credit consumption', 'new ad for each undo', 'undo without time refund', 'restart without time reset', 'exact board restoration', 'active-game protection', 'full victory', 'eight-color mobile board', 'keyboard selection', 'global timeout', 'penalty exit'], screenshots: output }))
} finally {
  socket?.close()
  browser.kill()
  server.closeAllConnections()
  server.close()
}
