// Isolated category fixtures: never writes to the user's article library.
import { createServer } from 'node:http'
import { readFile, mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve, extname } from 'node:path'
import { spawn } from 'node:child_process'
import assert from 'node:assert/strict'

const output = resolve('tmp/article-categories-qa')
await mkdir(output, { recursive: true })
const profile = await mkdtemp(resolve(output, 'edge-'))
let categories = [{ id: 'c1', name: '随笔' }, { id: 'c2', name: '技术与那些值得反复阅读的长篇笔记' }]
const articles = [
  { path: 'spring.md', name: 'spring.md', title: '春天的阅读笔记', categoryId: 'c1' },
  { path: 'code.md', name: 'code.md', title: '开发手记', categoryId: 'c2' },
  { path: 'note.md', name: 'note.md', title: '留给周末的一篇文章', categoryId: '' }
]
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' }
let failNext = false
let uploadMetadata = null
let failUpload = false
let failEntry = ''
let partialUpload = false
const uploadCalls = []
const translationStates = new Map()
let translationStarts = 0, failDraftSave = false
const server = createServer(async (req, res) => {
  if (!req.url.startsWith('/api/')) {
    const url = new URL(req.url, 'http://localhost')
    try {
      const path = url.pathname.startsWith('/assets/') ? resolve('dist', '.' + url.pathname) : resolve('dist/index.html')
      res.setHeader('Content-Type', mime[extname(path)] || 'application/octet-stream')
      res.end(await readFile(path))
    } catch { res.writeHead(404); res.end() }
    return
  }
  res.setHeader('Content-Type', 'application/json')
  const reply = data => res.end(JSON.stringify(data))
  const url = new URL(req.url, 'http://localhost')
  if (url.pathname.includes('/library/entry/')) {
    const path = decodeURIComponent(url.pathname.split('/library/entry/')[1])
    if (failEntry === path) { failEntry = ''; res.statusCode = 500; return reply({ detail: '保存暂时失败' }) }
    let body = ''; for await (const chunk of req) body += chunk
    const article = articles.find(a => a.path === path)
    Object.assign(article, JSON.parse(body))
    return reply({ success: true, entry: { categoryId: article.categoryId || '', title: article.title, author: article.author || '' } })
  }
  if (url.pathname.endsWith('/library/upload')) {
    const chunks = []
    for await (const chunk of req) chunks.push(chunk)
    const form = await new Response(Buffer.concat(chunks), { headers: { 'Content-Type': req.headers['content-type'] } }).formData()
    const uploadedFiles = form.getAll('files').filter(f => /\.(txt|md)$/.test(f.name))
    uploadCalls.push(uploadedFiles.map(f => f.name))
    uploadMetadata = JSON.parse(form.get('metadata'))
    if (failUpload) { failUpload = false; res.statusCode = 500; return reply({ detail: '上传失败，请重试' }) }
    const skipped = partialUpload ? [{ name: uploadedFiles.at(-1).name, reason: '临时失败' }] : []
    partialUpload = false
    const saved = uploadedFiles.filter(f => !skipped.some(s => s.name === f.name)).map(file => {
      articles.push({ path: file.name, name: file.name, ...uploadMetadata[file.name] })
      return { path: file.name, name: file.name, originalName: file.name }
    })
    return reply({ success: true, saved, covers: [], skipped, renamed: [] })
  }
  if (url.pathname.endsWith('/library/catalog')) return reply({ success: true, categories, articles: articles.map(a => ({ ...a, categoryName: categories.find(c => c.id === a.categoryId)?.name || '', searchText: a.title, readingMinutes: 3, wordCount: 1000 })) })
  if (url.pathname.includes('/library/categories')) {
    if (failNext) { failNext = false; res.statusCode = 500; return reply({ detail: '暂时无法保存，请重试' }) }
    let body = ''
    for await (const chunk of req) body += chunk
    const id = url.pathname.split('/')[5]
    if (req.method === 'POST') categories.push({ id: 'c' + Date.now(), name: JSON.parse(body).name })
    if (req.method === 'PATCH') categories.find(c => c.id === id).name = JSON.parse(body).name
    if (req.method === 'DELETE') { categories = categories.filter(c => c.id !== id); articles.forEach(a => { if (a.categoryId === id) a.categoryId = '' }) }
    return reply({ success: true, categories })
  }
  if (url.pathname.includes('/library/content/')) return reply({ success: true, content: '# 阅读笔记\n\n' + '隔离测试正文。阅读应当从一个舒适的版心开始。\n\n'.repeat(18) + '## 关于专注\n\n' + '保留注意力，留给每一段值得读的文字。\n\n'.repeat(20) + '## 回到日常\n\n这里是文章结尾。' })
  if (url.pathname.includes('/library/translation/')) {
    const path = decodeURIComponent(url.pathname.split('/library/translation/')[1])
    if (!translationStates.has(path)) translationStates.set(path, { success: true, path, sourceHash: 'fixture-source-hash', status: 'missing', suggestedLang: 'en', targetLang: 'en', content: '', translatedContent: '', draft: null, job: null, done:0,total:2, reads:0 })
    const state = translationStates.get(path)
    if (req.method === 'PUT') {
      let body = ''; for await (const chunk of req) body += chunk
      const data = JSON.parse(body)
      if (failDraftSave) { failDraftSave = false; res.statusCode=500; return reply({ detail:'模拟保存失败，请重试' }) }
      state.draft = { ...data, revision: (state.draft?.revision || 0) + 1, stale:false }
      return reply({ success:true,draft:state.draft })
    }
    if (req.method === 'POST') {
      let body = ''; for await (const chunk of req) body += chunk
      const data=JSON.parse(body); assert.equal(data.consent,true)
      translationStarts++; Object.assign(state,{ status:'running',content:'',translatedContent:'',reads:0,targetLang:data.targetLang,done:0,job:{state:'running',done:0,total:2} })
      return reply({success:true,job:state.job})
    }
    if (req.method === 'DELETE') { state.status='partial'; state.job={state:'cancelled'}; return reply({success:true,job:state.job}) }
    if (state.status==='running') {
      state.reads++; state.done=Math.min(state.reads,2)
      state.content=state.translatedContent=state.reads>=2?'# AI translation\n\nGenerated text for comparison.':'# AI translation'
      if(state.reads>=2){state.status='ready';state.job={state:'done'}}
    }
    return reply(state)
  }
  if (url.pathname.includes('/library/search')) return reply({ success: true, matches: [] })
  reply({ success: true })
})
await new Promise(r => server.listen(0, '127.0.0.1', r))
const browser = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { windowsHide: true, stdio: 'ignore' })
const pause = ms => new Promise(r => setTimeout(r, ms))
async function until(fn, label) { for (let i = 0; i < 100; i++) { const value = await fn().catch(() => false); if (value) return value; await pause(100) } throw new Error('Timed out: ' + label) }
let socket
try {
  const port = await until(async () => (await readFile(resolve(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0], 'browser startup')
  const target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' }).then(r => r.json())
  socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise(r => socket.addEventListener('open', r))
  let id = 0
  const pending = new Map(), errors = []
  socket.addEventListener('message', event => { const msg = JSON.parse(event.data); if (msg.id) { const item = pending.get(msg.id); pending.delete(msg.id); msg.error ? item.reject(msg.error) : item.resolve(msg.result) } if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text) })
  function cdp(method, params = {}) { return new Promise((resolve, reject) => { const key = ++id; pending.set(key, { resolve, reject }); socket.send(JSON.stringify({ id: key, method, params })) }) }
  async function evaluate(expression) { const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true }); if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails)); return result.result.value }
  const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`)
  const setName = value => evaluate(`(() => { const el = document.querySelector('#article-category-name'); el.value = ${JSON.stringify(value)}; el.dispatchEvent(new Event('input', { bubbles: true })) })()`)
  const save = () => evaluate('document.querySelector(".category-form").requestSubmit()')
  const ready = () => until(() => evaluate('document.querySelector(".category-manager")?.getAttribute("aria-busy") === "false"'), 'mutation completed')
  async function screenshot(name) { const { data } = await cdp('Page.captureScreenshot', { format: 'png' }); await writeFile(resolve(output, name + '.png'), Buffer.from(data, 'base64')) }
  await cdp('Runtime.enable'); await cdp('Page.enable')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  await cdp('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/articles` })
  await until(() => evaluate('document.querySelectorAll(".article-card").length === 3'), 'article library')
  await screenshot('library-desktop')
  await click('.category-manage-button')
  await until(() => evaluate('!!document.querySelector(".category-manager")'), 'manager opens')
  await screenshot('desktop')
  await setName('随笔'); await save()
  await until(() => evaluate('document.querySelector("#category-error")?.textContent.includes("同名")'), 'duplicate error')
  await setName('生活'); failNext = true; await save(); await ready()
  assert.match(await evaluate('document.querySelector("#category-error").textContent'), /暂时无法保存/)
  await save(); await ready()
  assert.equal(categories.length, 3)
  await click('[aria-label="重命名随笔"]'); await setName('散文'); await save(); await ready()
  assert.equal(categories[0].name, '散文')
  await click('[aria-label="查看散文的文章"]')
  await until(() => evaluate('document.querySelector(".article-card")?.textContent.includes("春天")'), 'category browse')
  assert.equal(await evaluate('document.querySelectorAll(".article-card").length'), 1)
  await click('.category-manage-button'); await click('[aria-label="删除散文"]')
  assert.match(await evaluate('document.querySelector(".delete-confirm").textContent'), /1 篇文章/)
  await evaluate('document.querySelector(".delete-confirm button:last-child").click()')
  assert.equal(categories.length, 3)
  await click('[aria-label="删除散文"]'); await click('.delete-confirm .danger'); await ready()
  assert.equal(categories.length, 2)
  assert.match(await evaluate('document.querySelector(".default-category").textContent'), /2 篇文章/)
  for (const width of [390, 360]) {
    await cdp('Emulation.setDeviceMetricsOverride', { width, height: 844, deviceScaleFactor: 1, mobile: true })
    await pause(300)
    await screenshot('mobile-' + width)
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'page overflow')
    assert.equal(await evaluate('document.querySelector(".category-manager").scrollWidth <= document.querySelector(".category-manager").clientWidth'), true, 'manager overflow')
  }
  await cdp('Page.reload')
  await until(() => evaluate('document.querySelector(".category-manage-button")?.disabled === false'), 'reload')
  await click('.category-manage-button')
  await until(() => evaluate('document.querySelectorAll(".category-manager li").length === 3'), 'persisted categories')
  for (const name of categories.map(c => c.name)) {
    await click(`[aria-label="删除${name}"]`)
    await click('.delete-confirm .danger'); await ready()
  }
  assert.match(await evaluate('document.querySelector(".category-manager .empty").textContent'), /还没有自建类目/)
  assert.match(await evaluate('document.querySelector(".default-category").textContent'), /3 篇文章/)
  await setName('上传归档'); await save(); await ready()
  await click('.category-manager header > button')
  await click('.upload-button')
  await until(() => evaluate('document.querySelector(".article-upload-dialog")?.open'), 'upload dialog opens')
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
  await cdp('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
  await until(() => evaluate('!document.querySelector(".article-upload-dialog")'), 'escape closes dialog')
  await click('.upload-button')
  const fixture = resolve(output, 'upload-note.md')
  await writeFile(fixture, '# 上传测试\n\n隔离正文。')
  const { root } = await cdp('DOM.getDocument')
  const { nodeId } = await cdp('DOM.querySelector', { nodeId: root.nodeId, selector: '.article-upload-dialog input[type=file]' })
  await cdp('DOM.setFileInputFiles', { nodeId, files: [fixture] })
  await until(() => evaluate('!!document.querySelector("#upload-title-0")'), 'metadata fields')
  await evaluate('(() => { for (const [id, value] of [["upload-title-0", "我的逻辑标题"], ["upload-author-0", "测试作者"]]) { const el = document.getElementById(id); el.value = value; el.dispatchEvent(new Event("input", { bubbles: true })) } })()')
  await evaluate('(() => { const el = document.querySelector("#upload-category-0"); el.value = el.options[1].value; el.dispatchEvent(new Event("change", { bubbles: true })) })()')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  await screenshot('upload-desktop')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 360, height: 844, deviceScaleFactor: 1, mobile: true })
  await pause(200); await screenshot('upload-mobile')
  assert.equal(await evaluate('document.querySelector(".article-upload-dialog").scrollWidth <= document.querySelector(".article-upload-dialog").clientWidth'), true, 'upload dialog overflow')
  failUpload = true
  await evaluate('document.querySelector(".article-upload-dialog form").requestSubmit()')
  await until(() => evaluate('!!document.querySelector(".upload-error")'), 'upload failure')
  assert.equal(await evaluate('document.querySelector("#upload-author-0").value'), '测试作者')
  await evaluate('document.querySelector(".article-upload-dialog form").requestSubmit()')
  await until(() => evaluate('!!document.querySelector(".upload-result")'), 'upload succeeds')
  assert.deepEqual(uploadMetadata, { 'upload-note.md': { title: '我的逻辑标题', author: '测试作者', categoryId: categories[0].id } })
  await click('.article-upload-dialog footer button')
  await until(() => evaluate('[...document.querySelectorAll(".article-card")].some(el => el.textContent.includes("我的逻辑标题") && el.textContent.includes("测试作者"))'), 'uploaded metadata in library')
  // Metadata editing, author search and persistence.
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  await click('[aria-label="编辑我的逻辑标题的信息"]')
  await until(() => evaluate('!!document.querySelector(".article-info-panel")'), 'info editor')
  await evaluate('(() => { const fields = document.querySelectorAll(".article-info-panel input"); fields[0].value="修改后的逻辑标题"; fields[1].value="改稿作者"; fields.forEach(el=>el.dispatchEvent(new Event("input",{bubbles:true}))) })()')
  await screenshot('library-info-desktop')
  await cdp('Emulation.setDeviceMetricsOverride', { width: 360, height: 844, deviceScaleFactor: 1, mobile: true })
  await screenshot('library-info-mobile')
  await evaluate('document.querySelector(".article-info-panel form").requestSubmit()')
  await until(() => evaluate('!document.querySelector(".article-info-panel")'), 'metadata saved')
  assert.equal(articles.find(a=>a.path==='upload-note.md').author, '改稿作者')
  await evaluate('(() => { const el=document.querySelector(".library-search input"); el.value="改稿作者"; el.dispatchEvent(new Event("input",{bubbles:true})) })()')
  await until(() => evaluate('document.querySelectorAll(".article-row").length === 1'), 'author search')
  await evaluate('(() => { const el=document.querySelector(".library-search input"); el.value=""; el.dispatchEvent(new Event("input",{bubbles:true})) })()')
  await until(() => evaluate('document.querySelectorAll(".article-row").length === 4'), 'search clears')
  // Batch failures retain only failed rows and can be retried.
  await click('.article-table-header input')
  failEntry = 'code.md'
  await evaluate('(() => { const el=document.querySelector(".batch-toolbar select"); el.value=el.options[1].value; el.dispatchEvent(new Event("change",{bubbles:true})) })()')
  await click('.batch-toolbar button')
  await until(() => evaluate('document.querySelector(".batch-toolbar")?.textContent.includes("重试归类")'), 'partial batch failure')
  assert.match(await evaluate('document.querySelector(".batch-toolbar").textContent'), /已选 1 篇/)
  await click('.batch-toolbar button')
  await until(() => evaluate('!document.querySelector(".batch-toolbar")'), 'batch retry complete')
  await click('.article-table-header input')
  await evaluate('[...document.querySelectorAll(".batch-toolbar button")].find(b=>b.textContent==="标为已读").click()')
  assert.equal(await evaluate('Object.values(JSON.parse(localStorage.getItem("trave-map:article-progress"))).filter(p=>p.furthest===100).length'), 4)
  for (const width of [1440, 1280, 390, 360]) {
    await cdp('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: width < 500 })
    await pause(150); await screenshot('library-' + width)
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'library overflow')
  }
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
  const queueTitles = await evaluate('[...document.querySelectorAll(".article-row .article-title")].map(b=>b.textContent)')
  await click('.article-row .article-title')
  await until(() => evaluate('document.querySelectorAll(".reading-content h2").length === 2'), 'reader content')
  assert.equal(await evaluate('getComputedStyle(document.querySelector(".shell-sidebar")).display'), 'none', 'reader hides site navigation')
  if (!await evaluate('!!document.querySelector(".reader-outline")')) await evaluate('[...document.querySelectorAll(".reader-toolbar button")].find(b=>b.textContent==="目录").click()')
  await screenshot('reader-desktop')
  await click('.reader-outline > button:last-child')
  assert.equal(await evaluate('document.querySelector(".reader-scroll").scrollTop > 0'), true, 'outline navigates')
  await click('.reader-footer button:last-child')
  await until(() => evaluate(`document.querySelector(".reader-toolbar p").textContent === ${JSON.stringify(queueTitles[1])}`), 'queue follows original order')
  await until(() => evaluate('document.querySelector(".reader-toolbar [title*=音色]").disabled === false'), 'next article loaded')
  await click('[title="系统朗读或本机模型音色"]')
  await until(() => evaluate('!!document.querySelector("#article-voice-mode")'), 'voice controls open')
  assert.equal(await evaluate('document.querySelector("#article-voice-mode").options.length'), 2)
  await click('[title="系统朗读或本机模型音色"]')
  await evaluate('document.querySelector(".reader-outline header button")?.click()')
  // Opening translation is local UI; only the explicit AI action calls the model endpoint.
  const sourceBeforeTranslation=await evaluate('document.querySelector(".reading-content").innerHTML')
  await click('[title="打开原文与译文对照编辑"]')
  await until(()=>evaluate('!!document.querySelector(".translation-panel .cm-content[contenteditable=true]")'),'translation editor mounts')
  assert.equal(translationStarts,0,'opening split view never starts AI')
  assert.equal(await evaluate('document.querySelector(".reading-content").innerHTML'),sourceBeforeTranslation)
  assert.equal(await evaluate('document.querySelector(".translation-word-count").textContent'), '0 字符')
  await evaluate('document.querySelector(".translation-panel .cm-content").focus()')
  await cdp('Input.insertText',{text:'# 手工译文\n\n这里是手动填写的内容。'})
  await until(()=>evaluate('document.querySelector(".translation-panel").textContent.includes("有未保存的修改")'),'manual typing tracked')
  await click('[aria-label="撤销译文编辑"]')
  await until(()=>evaluate('document.querySelector(".translation-word-count").textContent === "0 字符"'),'editor undo')
  await click('[aria-label="重做译文编辑"]')
  await until(()=>evaluate('document.querySelector(".translation-panel .cm-content").textContent.includes("手工译文")'),'editor redo')
  await evaluate('[...document.querySelectorAll(".translation-panel button")].find(b=>b.textContent==="预览").click()')
  assert.equal(await evaluate('document.querySelector(".translation-preview h1").textContent'), '手工译文')
  await evaluate('[...document.querySelectorAll(".translation-panel button")].find(b=>b.textContent==="返回编辑").click()')
  failDraftSave=true
  await click('.translation-panel footer .primary')
  await until(()=>evaluate('document.querySelector(".translation-error")?.textContent.includes("模拟保存失败")'),'save failure keeps text')
  assert.equal(await evaluate('document.querySelector(".translation-panel .cm-content").textContent.includes("手工译文")'),true)
  await click('.translation-panel footer .primary')
  await until(()=>evaluate('document.querySelector(".translation-panel footer").textContent.includes("译文已保存")'),'manual translation saved')
  await screenshot('translation-desktop')
  await click('[aria-label="关闭对照翻译"]')
  await until(()=>evaluate('!document.querySelector(".translation-panel")'),'split closes')
  await click('[title="打开原文与译文对照编辑"]')
  await until(()=>evaluate('document.querySelector(".translation-panel .cm-content")?.textContent.includes("手工译文")'),'saved manual translation restores')
  await evaluate('[...document.querySelectorAll(".translation-panel button")].find(b=>b.textContent==="AI 翻译并填入").click()')
  await until(()=>evaluate('document.querySelector(".app-dialog")?.textContent.includes("替换右侧当前译文")'),'AI overwrite consent')
  await evaluate('document.querySelector(".app-dialog button[type=submit]").click()')
  await until(()=>evaluate('document.querySelector(".translation-panel .cm-content")?.textContent.includes("Generated text for comparison")'),'AI fills editor')
  await until(()=>evaluate('document.querySelector(".translation-panel footer").textContent.includes("AI 译文已填入")'),'AI content saved')
  assert.equal(translationStarts,1)
  assert.equal(await evaluate('document.querySelector(".reading-content").innerHTML'),sourceBeforeTranslation,'AI never replaces source')
  for(const width of [390,360]){
    await cdp('Emulation.setDeviceMetricsOverride',{width,height:844,deviceScaleFactor:1,mobile:true})
    await pause(150);await screenshot('translation-'+width)
    assert.equal(await evaluate('document.documentElement.scrollWidth<=innerWidth'),true,'translation mobile overflow')
    assert.equal(await evaluate('document.querySelector(".translation-panel").getBoundingClientRect().height>200'),true,'translation editor remains usable')
  }
  await evaluate('document.querySelector(".translation-panel .cm-content").focus()')
  await cdp('Input.insertText',{text:'本机暂存内容。'})
  await click('[aria-label="关闭对照翻译"]')
  await until(()=>evaluate('document.querySelector(".app-dialog")?.textContent.includes("尚未保存")'),'unsaved-close guard')
  await evaluate('document.querySelector(".app-dialog button[type=submit]").click()')
  await until(()=>evaluate('!document.querySelector(".translation-panel")'),'unsaved content retained on device')
  await click('[title="打开原文与译文对照编辑"]')
  await until(()=>evaluate('document.querySelector(".app-dialog")?.textContent.includes("恢复未保存的译文")'),'recovery offered')
  await evaluate('document.querySelector(".app-dialog button[type=submit]").click()')
  await until(()=>evaluate('document.querySelector(".translation-panel .cm-content")?.textContent.includes("本机暂存内容")'),'unsaved draft restores')
  await click('.translation-panel footer .primary')
  await until(()=>evaluate('document.querySelector(".translation-panel footer").textContent.includes("译文已保存")'),'recovered draft saved')
  await click('[aria-label="关闭对照翻译"]')
  for (const width of [390, 360]) {
    await cdp('Emulation.setDeviceMetricsOverride', { width, height: 844, deviceScaleFactor: 1, mobile: true })
    await pause(150); await screenshot('reader-' + width)
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'reader overflow')
    assert.equal(await evaluate('getComputedStyle(document.querySelector(".shell-sidebar")).display'), 'none', 'mobile reader hides site navigation')
  }
  await click('[title="返回文章列表"]')
  assert.notEqual(await evaluate('getComputedStyle(document.querySelector(".shell-sidebar")).display'), 'none')
  assert.equal(await evaluate('Object.values(JSON.parse(localStorage.getItem("trave-map:article-progress"))).filter(p=>p.furthest===100).length'), 4, 'marked read stays read after reading')
  await cdp('Page.reload')
  await until(() => evaluate('document.querySelectorAll(".article-row").length === 4'), 'reload metadata')
  assert.equal(await evaluate('[...document.querySelectorAll(".article-row")].some(el=>el.textContent.includes("修改后的逻辑标题")&&el.textContent.includes("改稿作者"))'), true)
  // A partial upload retries only failed files, preserving independent metadata.
  await click('.upload-button')
  const extraFiles = [resolve(output,'batch-first.md'), resolve(output,'batch-second.md')]
  await Promise.all(extraFiles.map(path=>writeFile(path,'# Batch fixture')))
  const doc2 = await cdp('DOM.getDocument')
  const input2 = await cdp('DOM.querySelector',{ nodeId: doc2.root.nodeId, selector: '.article-upload-dialog input[type=file]' })
  await cdp('DOM.setFileInputFiles',{ nodeId:input2.nodeId,files:extraFiles })
  await until(()=>evaluate('document.querySelectorAll(".upload-file-list button").length===2'),'upload file list')
  await evaluate('(() => {const el=document.querySelector("#upload-category-0");el.value=el.options[1].value;el.dispatchEvent(new Event("change",{bubbles:true}))})()')
  await click('.apply-upload-category')
  await click('.upload-file-list button:last-child')
  assert.equal(await evaluate('document.querySelector("#upload-category-1").value'), categories[0].id)
  partialUpload = true
  await evaluate('document.querySelector(".article-upload-dialog form").requestSubmit()')
  await until(()=>evaluate('!!document.querySelector(".upload-result")'),'partial upload results')
  await evaluate('[...document.querySelectorAll(".article-upload-dialog footer button")].find(b=>b.textContent.includes("仅重试失败项")).click()')
  await until(()=>evaluate('document.querySelectorAll(".upload-file-list button").length===1'),'only failed file retained')
  await evaluate('document.querySelector(".article-upload-dialog form").requestSubmit()')
  await until(()=>evaluate('!!document.querySelector(".upload-result")'),'failed file retry succeeds')
  assert.deepEqual(uploadCalls.at(-1), ['batch-second.md'])
  assert.deepEqual(errors, [])
  console.log('PASS: article management regressions; translation split, blank editor, typing, undo/redo, Markdown preview, save/reopen, failure retry, AI overwrite consent/fill, source unchanged, unsaved recovery; 1440/1280/390/360 layouts. Screenshots: ' + output)
  await cdp('Browser.close')
} finally { socket?.close(); browser.kill(); server.close() }
