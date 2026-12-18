// Runs the real Vue screens with deterministic API fixtures in isolated Chromium.
// No live library data or provider requests are used.
import { build } from 'vite'
import { mkdtemp, readFile, writeFile, readdir } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'

const entry = `
import { createApp, h, nextTick } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createMemoryHistory, RouterView } from 'vue-router'
import LibraryView from '/src/booklight/views/LibraryView.vue'
import StudyView from '/src/booklight/views/StudyView.vue'
import TopicsView from '/src/booklight/views/TopicsView.vue'
import SourcesView from '/src/booklight/views/SourcesView.vue'
import '/src/booklight/style.css'
const calls = []
let delayTopic = false
const book = { id:'book', title:'制度史', author:'作者', kind:'book', format:'epub', category:'历史', status:'ready', reading_status:'unread', progress:0, note_count:1, shelves:[] }
const note = { id:'note', type:'note', book_id:'book', book_title:'制度史', chapter_id:'ch', paragraph_id:'p', chapter_title:'第一章', title:'税制', content:'制度改革笔记', excerpt:'财政制度改革。', tags:['制度'] }
const card = { id:'card', book_id:'book', book_title:'制度史', question:'改革影响？', answer:'影响地方财政。', due_at:'2020-01-01T00:00:00Z', revision:0, interval_days:0 }
const answer = { id:'answer', question:'财政制度改革', answer:'依据两篇材料比较。', covered_books:[{id:'book', title:'制度史', matched:true}], citations:[{book_id:'book',book_title:'制度史',chapter_id:'ch',paragraph_id:'p',chapter_title:'第一章',quote:'财政制度改革。',available:true}] }
window.fetch = async (url, opts={}) => {
  const path = String(url).split('?')[0]
  const method = opts.method || 'GET'
  const body = opts.body && JSON.parse(opts.body)
  calls.push({path,method,body})
  if (delayTopic && (path === '/api/v1/books' || path.endsWith('/answers'))) await new Promise(resolve=>setTimeout(resolve,180))
  let result = {}
  if (path === '/api/v1/books/imports/preview') result = {draft_id:'12345678-1234-1234-1234-123456789abc',kind:'article',title:body.title || '文章',author:'',excerpt:body.text || '文章正文',chapter_count:1,source_url:body.url}
  else if (path === '/api/v1/books/imports/commit') result = {id:'imported',status:'ready',title:body.title}
  else if (path === '/api/v1/books' || path === '/api/v1/books/recent') result = {items:[book],total:1,categories:['历史']}
  else if (path === '/api/v1/books/book' && method === 'PATCH') result = {...book,...body}
  else if (path === '/api/v1/shelves') result = [{id:'shelf',name:'制度专题',book_count:1}]
  else if (path === '/api/v1/achievements') result = {items:[],level:1,unlocked_count:0}
  else if (path === '/api/v1/study/notes') result = {items:[note],total:1,tags:['制度']}
  else if (path.endsWith('/tags')) result = {tags:body.tags}
  else if (path === '/api/v1/study/cards') result = method === 'GET' ? {items:[card]} : card
  else if (path.endsWith('/grade')) result = {...card,revision:1}
  else if (path.endsWith('/answers')) result = {items:[]}
  else if (path.endsWith('/ask')) result = answer
  else if (path === '/api/v1/sources/search') result = {items:[{id:'source',title:'公开文章',author:'维基文库',url:'https://example.org/article'}],has_next:false}
  else if (path === '/api/rss/feeds') result = {feeds:[{id:'feed',name:'测试订阅'}]}
  else if (path === '/api/rss/items') result = {items:[{id:'rss',title:'订阅文章',link:'https://example.org/rss',feedName:'测试订阅'}],total:1}
  return new Response(JSON.stringify(result), {status:200,headers:{'Content-Type':'application/json'}})
}
const routes = [
  {path:'/',name:'library',component:LibraryView}, {path:'/notes',name:'booklight-notes',component:StudyView},
  {path:'/topics',name:'booklight-topics',component:TopicsView}, {path:'/sources',name:'booklight-sources',component:SourcesView},
  ...['reader','book','achievements','rss'].map(name => ({path:'/'+name+'/:id?',name,component:{render:()=>h('p','Target')}}))
]
const router = createRouter({history:createMemoryHistory(),routes})
const app = createApp({render:()=>h('div',{class:'booklight-scope','data-theme':'booklight'},[h(RouterView)])})
app.use(createPinia());app.use(router)
const errors = []
app.config.errorHandler = error => errors.push(error.message)
window.addEventListener('error',event=>errors.push(event.message))
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms))
const settle = async()=>{await nextTick();await delay(45);await nextTick()}
const assert = (ok,message)=>{if(!ok)throw new Error(message)}
const button = text => [...document.querySelectorAll('button')].find(el=>el.textContent.trim()===text)
const click = async text => {const el=button(text);assert(el,'Missing button '+text);assert(!el.disabled,'Disabled '+text);el.click();await settle()}
const fill = (selector,value)=>{const el=document.querySelector(selector);assert(el,'Missing '+selector);el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))}
const go = async name => {await router.push({name});await settle()}
async function test(){
 await router.push('/');await router.isReady();app.mount('#app');await settle()
 await click('添加内容');await click('粘贴正文')
 assert(document.querySelector('dialog[open]')?.matches(':modal'),'Import dialog is not modal')
 fill('dialog[open] input[maxlength="500"]','文章测试');fill('dialog[open] textarea','正文第一段。\\n正文第二段。');await settle();await click('提取并预览')
 assert(document.querySelector('dialog[open]').textContent.includes('正文第一段'),'Preview missing')
 fill('dialog[open] input[maxlength="500"]','修改后的标题');await settle();await click('加入待读')
 assert(calls.some(call=>call.path.endsWith('/commit')&&call.body.title==='修改后的标题'),'Edited title not committed')
 assert(!document.querySelector('dialog[open]'),'Import dialog remained open')
 await click('标记为已读')
 assert(calls.some(call=>call.path==='/api/v1/books/book'&&call.body.reading_status==='read'),'Reading status not saved')
 await go('booklight-notes');assert(document.querySelector('#app').textContent.includes('制度改革笔记'),'Notes failed to render')
 await click('编辑标签');fill('dialog[open] input','制度，财政');await settle();await click('保存')
 assert(calls.some(call=>call.path.endsWith('/tags')&&call.body.tags.includes('财政')),'Tags not saved')
 await click('制作复习卡片');await click('保存卡片');await click('复习卡片');await click('显示答案');await click('记住了')
 assert(calls.some(call=>call.path.endsWith('/grade')&&call.body.grade==='good'),'Review not graded')
 await go('booklight-topics');fill('textarea','财政制度改革');await settle();await click('跨材料提问')
 assert(document.querySelector('#app').textContent.includes('依据两篇材料比较。'),'Topic answer missing')
 assert([...document.querySelectorAll('a')].some(el=>el.textContent.includes('财政制度改革。')&&el.href.includes('quote=')),'Citation navigation missing')
 fill('select[aria-label="选择专题"]','');await settle();delayTopic=true
 fill('select[aria-label="选择专题"]','shelf');await settle()
 fill('select[aria-label="选择专题"]','');await settle();await delay(220)
 assert(!document.querySelector('#app').textContent.includes('正在加载专题'),'Clearing topic left loading active')
 assert(!document.querySelector('#app').textContent.includes('依据两篇材料比较。'),'Stale topic response overwrote cleared selection')
 await go('booklight-sources');fill('input[aria-label="搜索公开内容"]','汉书');await settle();await click('搜索');await click('预览并导入')
 assert(document.querySelector('dialog[open] input[type="url"]').value==='https://example.org/article','Source URL not passed to import')
 document.querySelector('button[aria-label="关闭添加内容"]').click();await settle();await click('RSS 订阅')
 assert(document.querySelector('#app').textContent.includes('订阅文章'),'RSS items not rendered')
 await click('预览并导入');await click('提取并预览');await click('加入待读')
 assert(calls.some(call=>call.path.endsWith('/preview')&&call.body.url==='https://example.org/rss'),'RSS original URL not previewed')
 assert(errors.length===0,errors.join('; '))
 const marker=document.createElement('pre');marker.id='smoke-result';marker.textContent='BOOKLIGHT_WORKFLOW PASS';document.body.append(marker);console.log(marker.textContent)
}
test().catch(error=>{const marker=document.createElement('pre');marker.id='smoke-result';marker.textContent='BOOKLIGHT_WORKFLOW FAIL '+error.message;document.body.append(marker);console.error(marker.textContent)})
`

const temporary = await mkdtemp(join(tmpdir(), 'booklight-workflow-'))
const outDir = join(temporary, 'build')
await build({
  configFile: resolve('vite.config.js'), publicDir: false, logLevel: 'error',
  plugins: [{name:'booklight-workflow-fixture',resolveId:id=>id==='virtual:workflow'?'\0workflow':null,load:id=>id==='\0workflow'?entry:null}],
  build: {outDir,cssCodeSplit:false,minify:false,rollupOptions:{input:'virtual:workflow',output:{inlineDynamicImports:true,entryFileNames:'app.js'}}},
})
const script = await readFile(join(outDir, 'app.js'), 'utf8')
const assetFiles = await readdir(join(outDir,'assets'))
const css = (await Promise.all(assetFiles.filter(name=>name.endsWith('.css')).map(name=>readFile(join(outDir,'assets',name),'utf8')))).join('\n')
const htmlPath = join(temporary, 'smoke.html')
await writeFile(htmlPath, `<!DOCTYPE html><meta charset="utf-8"><style>${css}</style><div id="app"></div><script type="module">${script.replaceAll('</script', '<\\/script')}</script>`)
if (process.env.BOOKLIGHT_SMOKE_BROWSER !== 'edge') {
 process.env.PLAYWRIGHT_BROWSERS_PATH ||= resolve('data/booklight-acceptance/browsers')
 const require = createRequire(import.meta.url)
 let chromium
 try { ({chromium} = require('playwright')) }
 catch { ({chromium} = createRequire(resolve('data/booklight-acceptance/tools/package.json'))('playwright')) }
 const browser = await chromium.launch({headless:true,channel:'chromium'})
 try {
  const page = await browser.newPage({viewport:{width:1280,height:900}})
  await page.goto(pathToFileURL(htmlPath).href)
  await page.waitForSelector('#smoke-result', {timeout:25000})
  const result = await page.locator('#smoke-result').textContent()
  await page.screenshot({path:join(temporary,'result.png'),fullPage:true})
  console.log(result)
  console.log('Artifacts:', temporary)
  if (!result.includes(' PASS')) process.exitCode=1
 } finally { await browser.close() }
} else {
const edgeRoot = 'C:/Program Files (x86)/Microsoft/Edge/Application'
const version = (await readdir(edgeRoot)).filter(name=>/^\d+\./.test(name)).sort().at(-1)
const edge = spawn(join(edgeRoot, version, 'msedge.exe'), [
  '--headless','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking',
  '--disable-features=RendererAppContainer','--allow-file-access-from-files',
  ...(process.env.BOOKLIGHT_SMOKE_SINGLE_PROCESS === '1' ? ['--single-process','--no-sandbox'] : []),
  `--user-data-dir=${join(temporary,'profile')}`,'--enable-logging=stderr','--window-size=1280,900',
  '--virtual-time-budget=6000','--dump-dom',pathToFileURL(htmlPath).href,
], {windowsHide:true,stdio:['ignore','pipe','pipe']})
let output='',errors=''
edge.stdout.on('data',chunk=>{output+=chunk})
edge.stderr.on('data',chunk=>{errors+=chunk})
const timer=setTimeout(()=>edge.kill(),20000)
const exit=await new Promise(resolve=>edge.once('exit',code=>resolve(code)))
clearTimeout(timer)
const result = output.match(/<pre id="smoke-result">([^<]+)/)?.[1] || errors.match(/BOOKLIGHT_WORKFLOW (?:PASS|FAIL)[^"\r\n]*/)?.[0]
console.log(result || `Browser did not return a test verdict (exit ${exit}). Fixture: ${htmlPath}`)
if (!result?.includes(' PASS')) { console.log(errors.slice(-1200)); process.exitCode=1 }
}
