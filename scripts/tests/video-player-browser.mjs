// Isolated fixture server: no requests reach the user's media service.
import { createServer } from 'node:http'
import { readFile, mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve, extname } from 'node:path'
import { spawn, spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'

const before = process.argv.includes('--before')
const portraitOnly = process.argv.includes('--portrait-only')
const output = resolve('.impeccable/review')
await mkdir(output, { recursive: true })
const profile = await mkdtemp(resolve('tmp', 'video-browser-'))
const fixturePath = resolve(profile, 'playback-fixture.mp4')
const generated = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=0x242535:s=640x360:r=24:d=8', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', fixturePath], { windowsHide: true })
if (generated.status !== 0) throw new Error('ffmpeg could not generate the isolated playback fixture: ' + generated.stderr)
const portraitFixturePath = resolve(profile, 'portrait-fixture.mp4')
if (portraitOnly) {
  const portrait = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=0x242535:s=360x640:r=24:d=8', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', portraitFixturePath], { windowsHide: true })
  if (portrait.status !== 0) throw new Error('Could not generate portrait playback fixture: ' + portrait.stderr)
}
const videos = Array.from({ length: 18 }, (_, i) => ({ fileName: `sample-${i}.mp4`, title: ['沿着海岸线，去看一次日落', '城市漫游 · 寻找日常里的光', '山野之间的慢时光', '一个人的周末记录'][i % 4] + (i > 3 ? ` ${i + 1}` : ''), author: ['日常放映室', '慢游笔记', '光影之间'][i % 3], ...(i === 0 ? { dance: '花吻', cast: 'single' } : {}), orientation: i % 4 === 2 ? 'portrait' : 'landscape', displayWidth: i % 4 === 2 ? 720 : 1280, displayHeight: i % 4 === 2 ? 1280 : 720, playCount: 12 + i * 3 }))
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' }
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost')
  if (url.pathname === '/api/video/info' || url.pathname === '/api/video/scan') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({ success: true, videos })); return }
  if (url.pathname.startsWith('/api/video/file/')) { res.setHeader('Content-Type', 'video/mp4'); res.end(await readFile(portraitOnly && url.pathname.endsWith('sample-2.mp4') ? portraitFixturePath : fixturePath)); return }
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
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  await cdp('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/video` })
  await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length > 4'), 'library render')
  await pause(700)
  if (portraitOnly) {
    await evaluate('document.querySelectorAll(".library-video-select")[2].click()')
    await until(() => evaluate('document.querySelector("video")?.videoHeight === 640'), 'portrait decoded metadata')
    await evaluate('document.querySelector("video").play()')
    await until(() => evaluate('document.querySelector("video").currentTime > 0.2'), 'portrait playback')
    await evaluate('document.querySelector("video").pause()')
    for (const [width, height] of [[1440, 1000], [1280, 720], [1920, 1080]]) {
      await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false })
      await pause(350)
      assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'portrait horizontal overflow')
      assert.equal(await evaluate('document.querySelector(".watch-layout--portrait") !== null'), true, 'portrait layout enabled')
      assert.equal(await evaluate('(() => { const r = document.querySelector(".video-viewport").getBoundingClientRect(); return Math.abs(r.width / r.height - 9 / 16) < 0.01 })()'), true, 'uncropped 9:16 viewport')
      assert.equal(await evaluate('document.querySelector(".player-toolbar").getBoundingClientRect().bottom <= innerHeight'), true, 'portrait toolbar visible')
      await screenshot(`portrait-${width}`)
      let previousHeight = 0
      for (const selector of ['first-child', 'nth-child(2)', 'nth-child(3)', 'last-child']) {
        await click(`.player-sizes button:${selector}`)
        await pause(350)
        const sizeHeight = await evaluate('document.querySelector(".video-viewport").clientHeight')
        assert.equal(sizeHeight > previousHeight, true, 'portrait size increments')
        previousHeight = sizeHeight
        assert.equal(await evaluate('document.querySelector(".player-toolbar").getBoundingClientRect().bottom <= innerHeight'), true, `size mode toolbar visible at ${width}x${height}`)
      }
      await screenshot(`portrait-theater-${width}`)
      await click('.player-sizes button:nth-child(2)')
      await pause(350)
    }
    assert.deepEqual(errors, [])
    console.log('PASS: decoded portrait video, 9:16 geometry, visible controls at 1440x1000/1280x720/1920x1080, compact/standard/large/theater sizing. Synthetic video; no private media used.')
  }
  else if (before) { await screenshot('before-desktop'); console.log('Captured incumbent video page'); }
  else {
    assert.equal(await evaluate('document.body.innerText.includes("花吻") && document.body.innerText.includes("单人")'), true, 'dance and cast are visible')
    await click('[aria-label="上传视频"]')
    await until(() => evaluate('document.querySelector("#video-upload-dialog")?.open === true'), 'upload dialog')
    assert.equal(await evaluate('!!document.querySelector("[aria-label=\\"视频标题\\"]") && !!document.querySelector("[aria-label=\\"视频作者\\"]") && !!document.querySelector("[aria-label=\\"舞蹈\\"]") && document.querySelector("[aria-label=\\"单人或多人\\"]")?.value === ""'), true, 'upload fields start blank')
    await evaluate('(() => { const input = document.querySelector("#video-upload-file"); const data = new DataTransfer(); data.items.add(new File(["x"], "【作者】海边.mp4", { type: "video/mp4" })); data.items.add(new File(["y"], "城市.mp4", { type: "video/mp4" })); input.files = data.files; input.dispatchEvent(new Event("change", { bubbles: true })); return true })()')
    await until(() => evaluate('document.querySelector("#video-upload-dialog [aria-label=\\"视频标题\\"]").value === "海边"'), 'title prefilled from file name')
    assert.equal(await evaluate('document.querySelector("#video-upload-dialog").textContent.includes("第 1 部，共 2 部")'), true, 'upload queue counts files')
    assert.equal(await evaluate('document.querySelector("#video-upload-dialog [aria-label=\\"视频作者\\"]").value'), '', 'author stays empty until filled')
    await evaluate('(() => { const root = document.querySelector("#video-upload-dialog"); const author = root.querySelector("[aria-label=\\"视频作者\\"]"); author.value = "手填"; author.dispatchEvent(new Event("input", { bubbles: true })); const dance = root.querySelector("[aria-label=\\"舞蹈\\"]"); dance.value = "花吻"; dance.dispatchEvent(new Event("input", { bubbles: true })); const cast = root.querySelector("[aria-label=\\"单人或多人\\"]"); cast.value = "single"; cast.dispatchEvent(new Event("change", { bubbles: true })); return true })()')
    await click('#video-upload-dialog [aria-label="下一部"]')
    await until(() => evaluate('document.querySelector("#video-upload-dialog [aria-label=\\"视频标题\\"]").value === "城市"'), 'second file has its own title')
    assert.equal(await evaluate('document.querySelector("#video-upload-dialog [aria-label=\\"视频作者\\"]").value === "手填" && document.querySelector("#video-upload-dialog [aria-label=\\"舞蹈\\"]").value === "花吻" && document.querySelector("#video-upload-dialog [aria-label=\\"单人或多人\\"]").value === "single"'), true, 'author dance and cast carry forward')
    await click('#video-upload-dialog [aria-label="上一部"]')
    await until(() => evaluate('document.querySelector("#video-upload-dialog [aria-label=\\"视频标题\\"]").value === "海边"'), 'first file title is kept')
    await screenshot('upload-dialog')
    await click('[aria-label="取消上传"]')
    await until(() => evaluate('document.querySelector("#video-upload-dialog")?.open !== true'), 'upload dialog closed')
    await click('.row-edit')
    await until(() => evaluate('document.querySelector("#video-detail-dialog")?.open === true'), 'detail dialog')
    assert.equal(await evaluate('document.querySelector("#video-detail-dialog [aria-label=\\"视频标题\\"]").value'), '沿着海岸线，去看一次日落', 'detail title is the stored title')
    assert.equal(await evaluate('document.querySelector("#video-detail-dialog [aria-label=\\"舞蹈\\"]").value'), '花吻', 'detail dance is editable')
    assert.equal(await evaluate('document.querySelector("#video-detail-dialog [aria-label=\\"单人或多人\\"]").value'), 'single', 'detail cast is editable')
    await evaluate('document.querySelector("#video-detail-dialog [aria-label=\\"视频标题\\"]").value = "改过的日落"; document.querySelector("#video-detail-dialog [aria-label=\\"视频标题\\"]").dispatchEvent(new Event("input", { bubbles: true }))')
    assert.equal(await evaluate('document.querySelector("#video-detail-dialog [aria-label=\\"视频标题\\"]").value'), '改过的日落', 'detail title can be changed')
    await screenshot('detail-dialog')
    await click('[aria-label="取消编辑"]')
    await until(() => evaluate('document.querySelector("#video-detail-dialog")?.open !== true'), 'detail dialog closed')
    const chooseFilter = (label, value) => evaluate(`(() => { const select = document.querySelector(${JSON.stringify(`[aria-label="${label}"]`)}); select.value = ${JSON.stringify(value)}; select.dispatchEvent(new Event('change', { bubbles: true })); return select.value })()`)
    assert.equal(await chooseFilter('按舞蹈筛选', '花吻'), '花吻')
    await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length === 1 && document.body.innerText.includes("花吻")'), 'dance filter')
    assert.equal(await chooseFilter('按人数筛选', 'group'), 'group')
    await until(() => evaluate('!!document.querySelector(".library-empty")'), 'cast filter excludes the dance')
    assert.equal(await chooseFilter('按人数筛选', 'single'), 'single')
    await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length === 1'), 'cast filter')
    assert.equal(await chooseFilter('按舞蹈筛选', ''), '')
    assert.equal(await chooseFilter('按人数筛选', ''), '')
    await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length > 4'), 'filters cleared')
    const beforeDelete = await evaluate('document.querySelectorAll(".virtual-list-cell").length')
    await click('.row-delete')
    await until(() => evaluate('document.querySelector(".app-dialog h2")?.textContent === "删除视频"'), 'delete confirmation')
    assert.equal(await evaluate('document.querySelector(".app-dialog").textContent.includes("永久删除") && document.querySelector(".app-dialog").textContent.includes("不可撤销")'), true, 'delete warning')
    await click('.app-dialog-actions button')
    await until(() => evaluate('!document.querySelector(".app-dialog")'), 'delete cancelled')
    assert.equal(await evaluate('document.querySelectorAll(".virtual-list-cell").length'), beforeDelete, 'cancel keeps the video')
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'desktop overflow')
    await screenshot('desktop')
    await click('.row-favorite')
    assert.equal(await evaluate('document.querySelector(".row-favorite").getAttribute("aria-pressed")'), 'true')
    await click('.library-tabs button:nth-child(3)')
    assert.equal(await evaluate('document.querySelectorAll(".virtual-list-cell").length'), 1, 'favorites filter')
    await click('.library-tabs button:first-child')
    await evaluate('let input = document.querySelector(".library-search input"); input.value = "不存在的视频"; input.dispatchEvent(new Event("input", { bubbles: true }))')
    await until(() => evaluate('!!document.querySelector(".library-empty")'), 'empty search')
    await click('.library-empty button')
    await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length > 4'), 'reset filter')
    await click('[aria-label="添加网络视频"]')
    assert.equal(await evaluate('!!document.querySelector("#network-video-form")'), true)
    await click('[aria-label="添加网络视频"]')
    await click('.player-sizes button:last-child')
    assert.equal(await evaluate('document.querySelector(".watch-layout").classList.contains("watch-layout--theater")'), true)
    await click('.player-sizes button:nth-child(2)')
    for (const width of [1280, 1100, 900, 390, 360]) {
      await cdp('Emulation.setDeviceMetricsOverride', { width, height: width < 500 ? 844 : 1000, deviceScaleFactor: 1, mobile: width < 500 })
      await pause(250)
      assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, `overflow at ${width}`)
      assert.equal(await evaluate('document.querySelector(".video-viewport").getBoundingClientRect().height > 150'), true, `stage at ${width}`)
      if (width === 390) await screenshot('mobile')
      if (width === 1100) {
        assert.equal(await evaluate('document.querySelectorAll(".library-tools .library-action").length'), 4, 'upload sits with the other library icons')
        assert.equal(await evaluate('!!document.querySelector(".library-tools .library-upload")'), true, 'upload is inside the icon row')
        assert.equal(await evaluate('(() => { const tools = [...document.querySelectorAll(".library-tools .library-action")]; const tops = tools.map((button) => Math.round(button.getBoundingClientRect().top)); return tools.length > 1 && tops.every((top) => top === tops[0]) })()'), true, 'library icons stay on one row')
        const uploadBox = await evaluate('(() => { const rect = document.querySelector(".library-upload").getBoundingClientRect(); return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 } })()')
        await cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: uploadBox.x, y: uploadBox.y })
        await pause(450)
        assert.equal(await evaluate('(() => { const tip = getComputedStyle(document.querySelector(".library-upload"), "::before"); const card = document.querySelector(".watch-library").getBoundingClientRect(); const button = document.querySelector(".library-upload").getBoundingClientRect(); return tip.opacity === "1" && tip.content.includes("上传视频") && button.bottom + 8 < card.bottom })()'), true, 'upload tooltip is visible')
        await click('.player-sizes button:first-child')
        await pause(300)
        assert.equal(await evaluate('(() => { const content = document.querySelector(".player-empty-button").getBoundingClientRect(); const frame = document.querySelector(".video-viewport").getBoundingClientRect(); return content.top >= frame.top && content.bottom <= frame.bottom })()'), true, 'compact intermediate action visible')
        await click('.player-sizes button:nth-child(2)')
      }
    }
    await click('.player-sizes button:first-child')
    await pause(300)
    assert.equal(await evaluate('document.querySelector(".video-viewport").clientHeight >= 220'), true, 'compact empty height')
    assert.equal(await evaluate('(() => { const content = document.querySelector(".player-empty-button").getBoundingClientRect(); const frame = document.querySelector(".video-viewport").getBoundingClientRect(); return content.top >= frame.top && content.bottom <= frame.bottom })()'), true, 'compact empty action visible')
    await screenshot('compact-mobile')
    await click('.player-sizes button:nth-child(2)')
    // The generated solid-color clip validates real decoding without using private media.
    await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
    await click('.library-video-select')
    await until(() => evaluate('!!document.querySelector("video")'), 'video selection')
    await evaluate('document.querySelector("video").play()')
    await until(() => evaluate('document.querySelector("video").currentTime > 0.3'), 'decoded playback')
    assert.equal(await evaluate('document.querySelector(".watch-title-copy h2").textContent.includes("海岸线")'), true)
    assert.equal(await evaluate('document.querySelector("video").controls'), true)
    await evaluate('let speed = document.querySelector(".speed-control select"); speed.value = "1.5"; speed.dispatchEvent(new Event("change", { bubbles: true }))')
    assert.equal(await evaluate('document.querySelector("video").playbackRate'), 1.5)
    await evaluate('document.querySelector("video").pause()')
    await until(() => evaluate('document.querySelector(".player-status").textContent.includes("已暂停")'), 'pause status')
    assert.equal(await evaluate('!!JSON.parse(localStorage.getItem("trave-map:video-progress"))["sample-0.mp4"]'), true, 'progress saved')
    await screenshot('playback')
    await click('.player-sizes button:nth-child(3)')
    await pause(300)
    const largeWidth = await evaluate('document.querySelector(".video-viewport").clientWidth')
    await click('.player-sizes button:nth-child(2)')
    await pause(300)
    assert.equal(await evaluate('document.querySelector(".video-viewport").clientWidth') < largeWidth, true, 'large differs from standard')
    const queueTitles = await evaluate('[...document.querySelectorAll(".library-video-copy strong")].slice(0, 2).map((node) => node.textContent)')
    const queueTotal = await evaluate('Number(document.querySelector(".library-result-count").textContent.match(/显示 (\\d+)/)[1])')
    await click('[aria-label="按此列表播放"]')
    await until(() => evaluate(`document.querySelector(".watch-title-copy h2").textContent === ${JSON.stringify(queueTitles[0])} && document.querySelector(".library-queue-status")?.textContent === ${JSON.stringify(`列表 1/${queueTotal}`)}`), 'filter queue starts at the current video')
    assert.equal(await evaluate('(() => { const row = document.querySelector(".library-result-row").getBoundingClientRect(); const card = document.querySelector(".watch-library").getBoundingClientRect(); return row.right <= card.right + 1 && row.left >= card.left - 1 })()'), true, 'queue controls stay inside the library')
    await screenshot('filter-queue')
    assert.equal(await chooseFilter('按舞蹈筛选', '花吻'), '花吻')
    await until(() => evaluate('document.querySelectorAll(".virtual-list-cell").length === 1'), 'dance filter during queue')
    assert.equal(await evaluate('document.querySelector(".library-queue-status")?.textContent'), `列表 1/${queueTotal}`, 'queue keeps the snapshot after the filter changes')
    await evaluate('document.querySelector("video").dispatchEvent(new Event("ended"))')
    await until(() => evaluate(`document.querySelector(".watch-title-copy h2").textContent === ${JSON.stringify(queueTitles[1])} && document.querySelector(".library-queue-status")?.textContent === ${JSON.stringify(`列表 2/${queueTotal}`)}`), 'queue advances to the snapshotted next video')
    await click('[aria-label="停止列表播放"]')
    await until(() => evaluate('!document.querySelector(".library-queue-status")'), 'queue stop clears the session list')
    assert.deepEqual(errors, [])
    console.log('PASS: 1440/1280/1100/900/390/360 layouts, favorites, filters, search, reset, network form, theater, decoded playback, pause, speed, progress and player sizes. Fixture covers intentionally unavailable; video is synthetic solid color. Screenshots: ' + output)
  }
  await cdp('Browser.close')
} finally { socket?.close(); browser.kill(); server.close() }
