// Offline browser smoke test. Run after pnpm build; uses a temporary Edge profile.
import { createServer } from 'node:http'
import { readFile, mkdtemp, rm } from 'node:fs/promises'
import { join, resolve, extname, dirname, basename } from 'node:path'
import { tmpdir } from 'node:os'
import { spawn } from 'node:child_process'
import assert from 'node:assert/strict'

const root = resolve('dist')
const errors = [], bodyRequests = [], galleryRequests = []
let abortedBodies = 0, abortedGalleries = 0
const media = Array.from({ length: 1500 }, (_, i) => ({ fileName: `v${String(i).padStart(4, '0')}.mp4`, title: `Video ${String(i).padStart(4, '0')}`, author: 'Fixture', playCount: 0 }))
const audio = media.map((item, i) => ({ ...item, fileName: `a${String(i).padStart(4, '0')}.mp3`, title: `Audio ${String(i).padStart(4, '0')}` }))
const articles = Array.from({ length: 12 }, (_, i) => ({ path: `${i}.md`, title: `Article ${String(i).padStart(2, '0')}`, wordCount: 120, name: `${i}.md`, readingMinutes: 2, searchText: `article ${i}` }))
const rssItems = Array.from({ length: 1000 }, (_, i) => ({ id: `r${i}`, feedId: 'feed', feedName: 'Feed', title: `RSS ${String(i).padStart(4, '0')}`, summary: 'A variable length summary. '.repeat(i % 3 + 1), author: 'Editor', isRead: true, published: '2026-11-01T12:00:00' }))
const prompts = ['p1', 'p2'].map(id => ({ id, title: `Prompt ${id}`, categoryId: 'cat', type: 'standard', variants: [], content: '', description: '', updatedAt: '2026-11-01' }))
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost')
  const json = data => { if (!res.destroyed) { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify(data)) } }
  if (url.pathname === '/api/video/info') return json({ videos: media })
  if (url.pathname === '/api/audio/info') return json({ audios: audio })
  if (/^\/api\/(audio|video)\/file\//.test(url.pathname)) { res.statusCode = 404; return res.end() }
  if (url.pathname === '/api/articles/library/catalog') return json({ success: true, articles })
  if (url.pathname.startsWith('/api/articles/library/content/')) {
    const id = url.pathname.split('/').pop().replace('.md', '')
    bodyRequests.push(id)
    res.on('close', () => { if (!res.writableEnded) abortedBodies++ })
    setTimeout(() => json({ success: true, content: `# Body ${id}\n\nThis is article ${id}.` }), id === '0' ? 700 : 10)
    return
  }
  if (url.pathname === '/api/rss/feeds') return json({ feeds: [{ id: 'feed', name: 'Feed', category: 'News', unreadCount: 0 }] })
  if (url.pathname === '/api/rss/categories') return json({ categories: [{ name: 'News', feedCount: 1 }] })
  if (url.pathname === '/api/rss/items') {
    const page = Number(url.searchParams.get('page') || 1), size = Number(url.searchParams.get('pageSize') || 60)
    return json({ items: rssItems.slice((page - 1) * size, page * size), total: 1000, counts: { all: 1000, unread: 1000, favorite: 0, later: 0, archived: 0 } })
  }
  if (/^\/api\/rss\/items\/[^/]+$/.test(url.pathname)) return json({ item: { contentHtml: '<p>RSS body</p>' } })
  if (url.pathname === '/api/prompts/categories') return json({ categories: [{ id: 'cat', name: 'Category' }] })
  if (url.pathname === '/api/prompts') return json({ prompts })
  if (/^\/api\/prompts\/[^/]+\/gallery$/.test(url.pathname)) {
    const id = url.pathname.split('/')[3], page = Number(url.searchParams.get('page') || 1), size = Number(url.searchParams.get('page_size') || 10)
    galleryRequests.push({ id, page })
    res.on('close', () => { if (!res.writableEnded) abortedGalleries++ })
    const items = Array.from({ length: size }, (_, i) => { const name = `${id}_${(page - 1) * size + i}`; return { name, url: `/fixture/${name}.svg`, thumbnailUrl: `/fixture/${name}.svg` } })
    setTimeout(() => json({ items, total: 1000, page, hasMore: true }), id === 'p1' ? 700 : 10)
    return
  }
  if (url.pathname.startsWith('/fixture/')) {
    res.setHeader('Content-Type', 'image/svg+xml')
    const height = Number(url.pathname.match(/_(\d+)/)?.[1] || 0) % 2 ? 120 : 220
    return res.end(`<svg xmlns="http://www.w3.org/2000/svg" width="200" height="${height}"><rect width="200" height="${height}" fill="#a8cfc7"/></svg>`)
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
let socket, inspect, sequence = 0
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
    if (data.method === 'Runtime.consoleAPICalled' && data.params.type === 'error') errors.push(data.params.args.map(arg => arg.description || arg.value).join(' '))
  })
  const cdp = (method, params = {}) => new Promise((resolve, reject) => { const id = ++sequence; pending.set(id, { resolve, reject }); socket.send(JSON.stringify({ id, method, params })) })
  const evaluate = async expression => {
    const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails))
    return result.result.value
  }
  inspect = evaluate
  await cdp('Runtime.enable')
  const navigate = async (path, ready) => { await cdp('Page.navigate', { url: base + path }); await poll(() => evaluate(ready), path) }
  const counts = {}
  await navigate('/video?file=v0900.mp4', 'Boolean(document.querySelector(".video-list button"))')
  await poll(() => evaluate('Boolean(document.querySelector(".video-list button.bg-indigo-50"))'), 'selected video location')
  counts.video = await evaluate('document.querySelectorAll(".video-list button").length')
  assert.ok(counts.video < 60)
  await evaluate('document.querySelector(".video-list").scrollTop=0')
  await sleep(100)
  await evaluate('[...document.querySelectorAll("button")].find(button=>button.title==="定位当前视频").click()')
  await poll(() => evaluate('document.querySelector(".video-list").scrollTop > 10000'), 'locate selected video')
  await evaluate('(()=>{const el=document.querySelector(".video-list");el.scrollTop=el.scrollHeight;el.dispatchEvent(new Event("scroll"));})()')
  await poll(() => evaluate('document.querySelector(".video-list").textContent.includes("Video 1499")'), 'video tail')

  await navigate('/audio?file=a0900.mp3', 'Boolean(document.querySelector(".track-item.active"))')
  counts.audio = await evaluate('document.querySelectorAll(".track-item").length')
  assert.ok(counts.audio < 100)
  await evaluate('(()=>{const el=document.querySelector(".track-list");el.scrollTop=el.scrollHeight;el.dispatchEvent(new Event("scroll"));})()')
  await poll(() => evaluate('document.querySelector(".track-list").textContent.includes("Audio 1499")'), 'audio tail')
  await evaluate('[...document.querySelectorAll("button")].find(button=>button.textContent.trim()==="定位当前").click()')
  await poll(() => evaluate('document.querySelector(".track-list").textContent.includes("Audio 0900")'), 'locate selected audio')

  await navigate('/rss', 'Boolean(document.querySelector(".rss-item"))')
  for (let i = 0; i < 5; i++) {
    await evaluate('document.querySelector(".rss-load-more").click()')
    await sleep(100)
  }
  counts.rss = await evaluate('document.querySelectorAll(".rss-item").length')
  assert.ok(counts.rss < 60)
  await evaluate('(()=>{const el=document.querySelector(".rss-items");el.scrollTop=el.scrollHeight;el.dispatchEvent(new Event("scroll"));})()')
  await poll(() => evaluate('document.querySelector(".rss-items").textContent.includes("RSS 0359")'), 'RSS appended tail')
  await evaluate('document.querySelector(".rss-item").click()')
  await poll(() => evaluate('document.querySelector(".rss-preview").textContent.includes("RSS body")'), 'RSS preview')

  await navigate('/prompts?id=p1', 'Boolean(document.querySelector(".pm-child-card"))')
  await poll(() => galleryRequests.some(request => request.id === 'p1'), 'first gallery request')
  await evaluate('[...document.querySelectorAll(".pm-child-card")].find(card=>card.textContent.includes("Prompt p2")).click()')
  await poll(() => evaluate('document.querySelector(".pm-gallery-card img")?.alt.startsWith("p2_")'), 'second gallery')
  await sleep(750)
  assert.ok(abortedGalleries > 0)
  assert.ok(await evaluate('[...document.querySelectorAll(".pm-gallery-card img")].every(image=>image.alt.startsWith("p2_"))'))
  for (let i = 0; i < 12; i++) {
    await evaluate('document.querySelector(".pm-load-more-btn").click()')
    const expected = i + 2
    await poll(() => galleryRequests.some(request => request.id === 'p2' && request.page === expected), 'gallery page ' + expected)
    await poll(() => evaluate(`document.querySelector('.pm-gallery-grid .virtual-list-cell')?.getAttribute('aria-setsize') === '${expected * 10}'`), 'gallery appended ' + expected)
  }
  counts.gallery = await evaluate('document.querySelectorAll(".pm-gallery-card").length')
  assert.ok(counts.gallery < 80)
  await evaluate('(()=>{const el=document.querySelector(".pm-gallery-grid");el.scrollTop=el.scrollHeight;el.dispatchEvent(new Event("scroll"));})()')
  await poll(() => evaluate('[...document.querySelectorAll(".pm-gallery-card img")].some(image=>image.alt==="p2_129")'), 'gallery tail')

  await navigate('/articles', 'Boolean(document.querySelector(".article-list button"))')
  await poll(() => bodyRequests.includes('0'), 'initial article request')
  async function selectArticle(id) {
    await evaluate(`[...document.querySelectorAll('.article-list button')].find(button=>button.textContent.includes('Article ${String(id).padStart(2, '0')}')).click()`)
    await poll(() => evaluate(`document.querySelector('.article-body')?.textContent.includes('Body ${id}')`), `article ${id}`)
  }
  await selectArticle(1)
  await sleep(750)
  assert.ok(abortedBodies > 0)
  assert.ok(await evaluate('document.querySelector(".article-body").textContent.includes("Body 1")'))
  await selectArticle(2); await selectArticle(1)
  assert.equal(bodyRequests.filter(id=>id==='1').length, 1)
  for (let id = 3; id <= 9; id++) await selectArticle(id)
  await selectArticle(1)
  assert.equal(bodyRequests.filter(id=>id==='1').length, 2, 'old body must be evicted from bounded cache')
  assert.equal(errors.length, 0, JSON.stringify(errors))
  console.log(JSON.stringify({ passed: true, renderedNodes: counts, abortedBodies, abortedGalleries, checks: ['variable-height lists', 'media location', 'RSS append and preview', 'gallery cancellation and virtualization', 'article cancellation', 'cache hit and eviction', 'no runtime exceptions'] }))
} catch (error) {
  console.log(JSON.stringify({ errors, bodyRequests, galleryRequests, state: await inspect?.('({url:location.href, article:document.querySelector(".reader-shell")?.textContent, gallery:[...document.querySelectorAll(".pm-gallery-card img")].map(image=>image.alt), scroll:[...document.querySelectorAll(".pm-gallery-grid")].map(el=>({top:el.scrollTop,height:el.scrollHeight,viewport:el.clientHeight}))})') }))
  throw error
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
