// Isolated fixture server: no requests reach the user's media service.
import { createServer } from 'node:http'
import { readFile, mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve, extname } from 'node:path'
import { spawn, spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'

const imageOnly = process.argv.includes('--image-only')
const hdCaptureOnly = process.argv.includes('--hd-capture-only')
const before = false
const portraitOnly = false
const output = resolve('tmp/video-puzzle-qa')
await mkdir(output, { recursive: true })
const profile = await mkdtemp(resolve(output, 'edge-'))
const fixturePath = resolve(profile, 'fixture.mp4')
const generated = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', hdCaptureOnly ? 'testsrc2=s=1920x1080:r=24:d=4' : 'testsrc2=s=640x360:r=24:d=4', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4', '-c:a', 'aac', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', fixturePath], { windowsHide: true })
if (generated.status !== 0) throw new Error('Unable to generate video fixture: ' + generated.stderr)
const portraitFixturePath = resolve(profile, 'portrait.mp4')
const portrait = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=360x640:r=24:d=4', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4', '-c:a', 'aac', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', portraitFixturePath], { windowsHide: true })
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
  const url = `http://127.0.0.1:${server.address().port}/video-quiz/puzzle`
  const saved = () => evaluate('JSON.parse(localStorage.getItem("myhome:video-puzzle:v1"))')
  const reload = async () => { await cdp('Page.reload'); await until(() => evaluate('!!document.querySelector(".puzzle-page")'), 'page reload') }
  const viewport = async (width, height, mobile = false) => {
    await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile })
    await pause(150)
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'no horizontal overflow')
  }
  await viewport(1440, 1000)
  await cdp('Page.navigate', { url })
  await until(() => evaluate('document.querySelector(".preview-panel video")?.readyState >= 2'), 'video ready')
  if (imageOnly) {
    const selectSource = mode => evaluate(`document.querySelectorAll('.source-tabs button')[${mode}].click()`)
    const solveCurrent = async () => {
      const count = (await saved()).tiles.length
      for (let position = 0; position < count; position++) {
        const board = (await saved()).tiles
        if (board[position] === position) continue
        await evaluate(`document.querySelectorAll('.puzzle-tile')[${position}].click()`)
        await evaluate(`document.querySelectorAll('.puzzle-tile')[${board.indexOf(position)}].click()`)
      }
      await until(() => evaluate('!!document.querySelector(".complete-panel")'), 'picture solved')
    }
    await selectSource(1)
    await until(() => evaluate('document.querySelectorAll(".image-option").length === 24'), 'image library')
    await evaluate('window.puzzleOriginalRandom = Math.random; Math.random = () => 0.999')
    await click('.random-image')
    await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".random-image").disabled'), 'random entire-library image')
    assert.equal(await evaluate('document.querySelector(".chosen-image strong").textContent'), 'Portrait 29', 'random sample includes images beyond the loaded page')
    await evaluate('Math.random = window.puzzleOriginalRandom')
    await click('.load-images')
    await until(() => evaluate('document.querySelectorAll(".image-option").length === 30'), 'image pagination')
    await evaluate('const folder = document.querySelector(".image-filters select"); folder.value = "landscapes"; folder.dispatchEvent(new Event("change", { bubbles: true }))')
    await until(() => evaluate('document.querySelectorAll(".image-option").length === 15'), 'image folder filter')
    await evaluate('{ const search = document.querySelector(".image-filters input"); search.value = "not-a-match"; search.dispatchEvent(new Event("input", { bubbles: true })); }')
    await click('.random-image')
    await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".random-image").disabled'), 'random folder image')
    assert.ok(await evaluate('document.querySelector(".chosen-image strong").textContent.startsWith("Landscape")'), 'random image stays inside the selected folder and ignores search text')
    await evaluate('{ const search = document.querySelector(".image-filters input"); search.value = ""; search.dispatchEvent(new Event("input", { bubbles: true })); }')
    await click('.image-option')
    await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".start-button").disabled'), 'library image ready')
    await until(() => evaluate('document.querySelectorAll("#puzzle-audio option").length === 3'), 'audio library options')
    await evaluate('const audio = document.querySelector("#puzzle-audio"); audio.value = "sound-b.m4a"; audio.dispatchEvent(new Event("change", { bubbles: true }))')
    await screenshot('image-library-desktop')
    await viewport(390, 844, true)
    await screenshot('image-library-mobile')
    await viewport(1440, 1000)
    await click('.start-button')
    await until(() => evaluate('!!document.querySelector(".puzzle-board")'), 'library puzzle')
    const libraryRound = await saved()
    assert.equal(libraryRound.source.kind, 'library')
    assert.equal(libraryRound.interferenceAudio.fileName, 'sound-b.m4a')
    assert.ok(await evaluate('document.querySelector(".puzzle-interference-audio").src.includes("/api/audio/file/sound-b.m4a")'))

    assert.ok(libraryRound.aspect > 1)
    assert.ok(libraryRound.video.fileName)
    await reload()
    await until(() => evaluate('!!document.querySelector(".puzzle-board")'), 'image challenge restore')
    assert.equal((await saved()).image, libraryRound.image)
    assert.equal((await saved()).interferenceAudio.fileName, 'sound-b.m4a')

    await solveCurrent()
    await click('.complete-panel button')
    await until(() => evaluate('!!document.querySelector(".source-tabs")'), 'new image round')
    await selectSource(2)
    await cdp('DOM.enable')
    const doc = await cdp('DOM.getDocument')
    const input = await cdp('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '.puzzle-image-upload' })
    await cdp('DOM.setFileInputFiles', { nodeId: input.nodeId, files: [portraitImageFixturePath] })
    await until(() => evaluate('!!document.querySelector(".chosen-image img") && !document.querySelector(".start-button").disabled'), 'uploaded portrait ready')
    await screenshot('image-upload-desktop')
    await viewport(390, 844, true)
    await screenshot('image-upload-mobile')
    await viewport(1440, 1000)
    await click('input[value="normal"]')
    await click('.start-button')
    await until(() => evaluate('document.querySelectorAll(".puzzle-tile").length === 48'), 'uploaded portrait puzzle')
    const uploaded = await saved()
    assert.equal(uploaded.source.kind, 'upload')
    assert.ok(['sound-a.m4a', 'sound-b.m4a'].includes(uploaded.interferenceAudio.fileName))

    assert.equal(uploaded.columns, 6)
    assert.equal(uploaded.rows, 8)
    await click('.view-original')
    assert.equal((await saved()).deadline, uploaded.deadline - 10000)
    await click('.close-original')
    await until(() => evaluate('document.querySelector(".puzzle-interference-audio")?.currentTime > 0.1 || !!document.querySelector(".interference-status button")'), 'random video interference')
    const soundButton = await evaluate('!!document.querySelector(".interference-status button")')
    if (soundButton) await click('.interference-status button')
    await evaluate('window.puzzleOriginalNow = Date.now; Date.now = () => window.puzzleOriginalNow() + 1000000')
    await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'image timeout viewing obligation')
    await evaluate('Date.now = window.puzzleOriginalNow; document.querySelector(".required-player").pause()')
    assert.equal((await saved()).video.fileName, uploaded.video.fileName)
    assert.equal(await evaluate('!!document.querySelector(".global-watch-gate")'), true)
    await click('.exit-open')
    await click('.draw-penalty')
    await until(() => evaluate('!!document.querySelector(".accept-penalty")'), 'image penalty exit')
    await click('.accept-penalty')
    await until(() => evaluate('!document.querySelector(".global-watch-gate")'), 'image penalty unlock')
    assert.equal((await saved()).phase, 'exited')
    assert.deepEqual(errors, [])
    console.log(JSON.stringify({ ok: true, checks: ['library pagination and folders', 'random entire-library sampling', 'random selected-folder sampling', 'audio library selection and restore', 'library image solve', 'uploaded portrait puzzle', 'image persistence', 'reference time cost', 'random video binding', 'image timeout lock', 'penalty exit', 'desktop/mobile layouts'] }))
  } else if (hdCaptureOnly) {
    await click('.manual-capture')
    await until(() => evaluate('document.querySelector(".captured-frame img")?.naturalWidth > 0'), 'HD frame decoded')
    const dimensions = await evaluate('({ width: document.querySelector(".captured-frame img").naturalWidth, height: document.querySelector(".captured-frame img").naturalHeight })')
    assert.deepEqual(dimensions, { width: 1920, height: 1080 })
    await click('.random-frame')
    await until(() => evaluate('!document.querySelector(".random-frame").disabled && !!document.querySelector(".captured-frame img")'), 'random HD frame')
    assert.equal(await evaluate('document.querySelector(".captured-frame img").naturalWidth'), 1920)
    await click('.start-button')
    await until(() => evaluate('!!document.querySelector(".puzzle-board")'), 'HD puzzle created')
    const frame = await saved()
    assert.equal(frame.aspect, 16 / 9)
    assert.ok(frame.image.length > 0)
    await reload()
    await until(() => evaluate('!!document.querySelector(".puzzle-board")'), 'HD puzzle restored')
    assert.equal((await saved()).image, frame.image)
    console.log(JSON.stringify({ ok: true, checks: ['1920x1080 manual frame', '1920x1080 random frame', 'HD puzzle persistence'], dimensions }))
  } else {
  await click('.random-frame')
  try { await until(() => evaluate('!!document.querySelector(".captured-frame img") && !document.querySelector(".random-frame").disabled'), 'random current frame') }
  catch (error) { console.log(await evaluate('({time: document.querySelector("video")?.currentTime, seeking: document.querySelector("video")?.seeking, ready: document.querySelector("video")?.readyState, text: document.querySelector(".puzzle-page")?.innerText})')); throw error }
  assert.ok(await evaluate('document.querySelector(".preview-panel video").currentTime > 0.1'))
  await click('.random-video')
  await until(() => evaluate('document.querySelector(".preview-panel video")?.videoHeight === 640 && !!document.querySelector(".captured-frame img") && !document.querySelector(".random-video").disabled'), 'random portrait capture')
  assert.equal(await evaluate('document.querySelector("#puzzle-video").value'), 'sample-1.mp4')
  await evaluate('document.querySelector("#puzzle-video").value = "sample-0.mp4"; document.querySelector("#puzzle-video").dispatchEvent(new Event("change", { bubbles: true }))')
  await until(() => evaluate('document.querySelector(".preview-panel video")?.videoWidth === 640 && document.querySelector(".preview-panel video")?.readyState >= 2'), 'landscape preview')
  await screenshot('setup-desktop')
  await viewport(390, 844, true)
  await screenshot('setup-mobile')
  await viewport(1440, 1000)
  await click('input[value="hard"]')
  await click('.manual-capture')
  await until(() => evaluate('!!document.querySelector(".captured-frame img")'), 'captured frame')
  await click('.start-button')
  await until(() => evaluate('document.querySelectorAll(".puzzle-tile").length === 80'), 'hard board')
  await until(() => evaluate('document.querySelector(".puzzle-interference-audio")?.currentTime > 0.1'), 'puzzle interference audio playing')
  assert.equal(await evaluate('document.querySelector(".puzzle-interference-audio").loop'), true)
  assert.equal(await evaluate('document.querySelector(".puzzle-interference-audio").muted'), false)
  assert.equal(await evaluate('document.querySelector(".puzzle-interference-audio").volume'), 0.65)
  const initialReferenceDeadline = (await saved()).deadline
  const initialCorrect = (await saved()).tiles.filter((tile, index) => tile === index).length
  assert.equal(await evaluate('document.querySelector(".correct-count strong").textContent.trim()'), `${initialCorrect} / 80`)
  await click('.view-original')
  await until(() => evaluate('!!document.querySelector(".original-panel img")'), 'original reference opened')
  assert.equal((await saved()).deadline, initialReferenceDeadline - 10000)
  const initialTimer = await evaluate('document.querySelector(".countdown").textContent')
  await pause(1150)
  assert.notEqual(await evaluate('document.querySelector(".countdown").textContent'), initialTimer, 'countdown continues while viewing original')
  assert.equal(await evaluate('!document.querySelector(".puzzle-interference-audio").paused'), true, 'interference continues during original view')
  await click('.view-original')
  assert.equal((await saved()).deadline, initialReferenceDeadline - 10000, 'already-open reference does not charge twice')
  await screenshot('original-desktop')
  await viewport(390, 844, true)
  await screenshot('original-mobile')
  await viewport(1440, 1000)
  await click('.close-original')
  await click('.view-original')
  assert.equal((await saved()).deadline, initialReferenceDeadline - 20000, 'each reopening costs ten seconds')
  await click('.close-original')
  await screenshot('puzzle-desktop')
  await viewport(390, 844, true)
  await screenshot('puzzle-mobile')
  await viewport(1440, 1000)
  for (let position = 0; position < 80; position++) {
    const board = (await saved()).tiles
    if (board[position] === position) continue
    await evaluate(`document.querySelectorAll('.puzzle-tile')[${position}].click()`)
    await evaluate(`document.querySelectorAll('.puzzle-tile')[${board.indexOf(position)}].click()`)
  }
  await until(() => evaluate('document.querySelector(".complete-panel h2")?.textContent.includes("拼图完成")'), 'solved')
  assert.equal((await saved()).phase, 'solved')
  assert.equal(await evaluate('!!document.querySelector(".original-panel")'), false)
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false, 'interference stops after solving')
  await click('.complete-panel button')
  await until(() => evaluate('document.querySelector(".preview-panel video")?.readyState >= 2'), 'second preview')
  await evaluate('document.querySelector("#puzzle-video").value = "sample-1.mp4"; document.querySelector("#puzzle-video").dispatchEvent(new Event("change", { bubbles: true }))')
  await until(() => evaluate('document.querySelector(".preview-panel video")?.videoHeight === 640 && document.querySelector(".preview-panel video")?.readyState >= 2'), 'portrait preview')
  await click('input[value="normal"]')
  await click('.manual-capture')
  await click('.start-button')
  await until(() => evaluate('document.querySelectorAll(".puzzle-tile").length === 48'), 'normal board')
  await evaluate('document.querySelectorAll(".puzzle-tile")[0].click()')
  await evaluate('document.querySelectorAll(".puzzle-tile")[1].click()')
  const ongoing = await saved()
  assert.ok(ongoing.columns < ongoing.rows && ongoing.aspect < 1)
  assert.equal(ongoing.tiles.length, 48)
  await screenshot('portrait-desktop')
  await viewport(390, 844, true)
  await screenshot('portrait-mobile')
  await viewport(1440, 1000)

  await reload()
  await until(() => evaluate('document.querySelectorAll(".puzzle-tile").length === 48'), 'restored board')
  assert.deepEqual((await saved()).tiles, ongoing.tiles)
  assert.equal((await saved()).deadline, ongoing.deadline)
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/video-quiz")')
  await until(() => evaluate('!document.querySelector(".puzzle-page") && !!document.querySelector(".video-quiz-page")'), 'leave active puzzle before its deadline')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio") && !document.querySelector(".puzzle-interference-audio").paused'), true, 'interference continues across navigation')
  await evaluate('window.puzzleOriginalNow = Date.now; Date.now = () => window.puzzleOriginalNow() + 1000000')
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'required playback')
  await evaluate('Date.now = window.puzzleOriginalNow')
  assert.equal((await saved()).phase, 'watch')
  assert.equal(await evaluate('!!document.querySelector(".puzzle-interference-audio")'), false, 'interference stops before required video playback')
  assert.equal(await evaluate('!!document.querySelector(".global-watch-gate") && !document.querySelector(".shell-sidebar")'), true, 'global gate replaces the app shell')
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/choice-wheel")')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/puzzle', 'route navigation is locked')
  assert.equal(await evaluate('!!document.querySelector(".start-button")'), false)
  await evaluate('document.querySelector(".required-player").pause()')
  await evaluate('document.querySelector(".required-player").playbackRate = 2')
  await pause(100)
  assert.equal(await evaluate('document.querySelector(".required-player").playbackRate'), 1)
  await evaluate('document.querySelector(".required-player").currentTime = 3.9')
  await pause(200)
  assert.ok(await evaluate('document.querySelector(".required-player").currentTime < 2'), 'fast-forward blocked')
  await screenshot('watch-desktop')
  await viewport(390, 844, true)
  await screenshot('watch-mobile')
  await cdp('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/home` })
  await until(() => evaluate('!!document.querySelector(".required-player")'), 'watch obligation survived reload')
  assert.equal(await evaluate('location.pathname'), '/video-quiz/puzzle', 'direct loading another route is locked')
  await evaluate('document.querySelector(".required-player").play()')
  await until(() => evaluate('document.querySelector(".complete-panel h2")?.textContent.includes("完整观看已完成")'), 'full video unlock')
  assert.equal((await saved()).phase, 'watched')
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/choice-wheel")')
  await until(() => evaluate('!!document.querySelector(".choice-page")'), 'all features unlock after completion')
  assert.equal(await evaluate('!!document.querySelector(".global-watch-gate")'), false)
  await click('.penalty-settings summary')
  for (let count = 12; count > 2; count--) await evaluate('document.querySelectorAll(".penalty-edit-row button")[document.querySelectorAll(".penalty-edit-row button").length - 1].click()')
  await evaluate('const name = document.querySelector(".penalty-edit-row input"); name.value = "自定义穿搭任务"; name.dispatchEvent(new Event("input", { bubbles: true }))')
  await click('.save-penalties')
  assert.equal(await evaluate('JSON.parse(localStorage.getItem("myhome:exit-penalties:v1")).length'), 2)
  await evaluate('const next = JSON.parse(localStorage.getItem("myhome:video-puzzle:v1")); next.phase = "watch"; next.watched = 0; delete next.exitDraw; localStorage.setItem("myhome:video-puzzle:v1", JSON.stringify(next))')
  await cdp('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/home` })
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'second global viewing obligation')
  await click('.exit-open')
  await click('.draw-penalty')
  const draw = (await saved()).exitDraw
  assert.equal(draw.options.length, 2, 'draw uses the saved penalty list')
  assert.equal((await saved()).phase, 'watch', 'drawing alone does not unlock')
  await reload()
  await until(() => evaluate('document.querySelector(".required-player")?.readyState >= 2'), 'draw survived reload')
  await evaluate('document.querySelector(".required-player").pause()')
  assert.equal((await saved()).exitDraw.id, draw.id, 'refresh cannot reroll')
  await until(() => evaluate('!!document.querySelector(".accept-penalty")'), 'penalty result')
  await screenshot('exit-wheel-desktop')
  await viewport(390, 844, true)
  await screenshot('exit-wheel-mobile')
  await click('.accept-penalty')
  await until(() => evaluate('!document.querySelector(".global-watch-gate")'), 'accept penalty unlocks the app')
  assert.equal((await saved()).phase, 'exited')
  await evaluate('document.querySelector("#app").__vue_app__.config.globalProperties.$router.push("/choice-wheel")')
  await until(() => evaluate('document.querySelectorAll(".penalty-tasks li").length === 1'), 'accepted penalty task recorded')
  await click('.penalty-tasks input')
  assert.equal(await evaluate('JSON.parse(localStorage.getItem("myhome:penalty-tasks:v1"))[0].completed'), true)
  assert.deepEqual(errors, [])
  console.log(JSON.stringify({ ok: true, checks: ['capture', '80-piece solve', '48-piece portrait restore', 'random current frame', 'random video frame', 'timeout obligation', 'seek guard', 'rate guard', 'watch reload', 'full playback unlock', 'desktop/mobile layout'], screenshots: output }))
  }
} finally {
  socket?.close()
  browser.kill()
  server.closeAllConnections()
  server.close()
}
