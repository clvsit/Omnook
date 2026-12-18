// Real Vue routes + FastAPI + disposable SQLite/RSS files. No real library access.
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { createServer } from 'vite'
import assert from 'node:assert/strict'

const root = resolve('data/booklight-acceptance')
await mkdir(root, {recursive:true})
const runDir = await mkdtemp(join(root, 'browser-'))
process.env.PLAYWRIGHT_BROWSERS_PATH ||= join(root, 'browsers')
const {chromium} = createRequire(join(root, 'tools/package.json'))('playwright')
const backend = spawn(resolve('.venv/Scripts/python.exe'), ['scripts/booklight-acceptance-server.py','--data-dir',runDir,'--port','18765'], {windowsHide:true,stdio:['ignore','pipe','pipe']})
let backendLog = ''
backend.stdout.on('data', data => {backendLog += data})
backend.stderr.on('data', data => {backendLog += data})
let server, browser, page
const checks = [], errors = []
const report = name => {checks.push(name); console.log('PASS',name)}
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms))
try {
 let ready = false
 for (let i=0;i<100;i++) {
  try { const response=await fetch('http://127.0.0.1:18765/__acceptance'); const data=await response.json(); assert.equal(data.data_dir, runDir); ready=true; break } catch {}
  if (backend.exitCode !== null) throw new Error('Acceptance backend exited: '+backendLog)
  await delay(100)
 }
 assert(ready,'Isolated backend did not start')
 server = await createServer({configFile:resolve('vite.config.js'),server:{port:15174,strictPort:true,proxy:{'/api':{target:'http://127.0.0.1:18765',changeOrigin:true}}}})
 await server.listen()
 browser = await chromium.launch({headless:true,channel:'chromium'})
 const context = await browser.newContext({viewport:{width:1440,height:1000}})
 page = await context.newPage()
 page.on('pageerror', error=>errors.push(error.message))
 const api = async (path, method='GET', data) => {
  const response = await context.request.fetch('http://127.0.0.1:18765'+path,{method,...(data ? {data}: {})})
  assert(response.ok(),`${method} ${path}: ${response.status()} ${await response.text()}`)
  return response.status()===204 ? null : response.json()
 }
 const go = async path=>{await page.goto('http://127.0.0.1:15174/booklight'+path); await page.locator('main').first().waitFor()}
 const click = name=>page.getByRole('button',{name,exact:true}).click()
 await go('')
 await click('添加内容');await click('粘贴正文')
 const dialog=page.locator('dialog[open]')
 await dialog.locator('input[maxlength="500"]').fill('浏览器导入草稿')
 await dialog.locator('textarea').fill('浏览器验收正文第一段。\n这是第二段内容，用来验证完整保存、笔记与阅读定位。')
 await click('提取并预览')
 await dialog.getByText('浏览器验收正文第一段。',{exact:false}).waitFor()
 assert.equal((await api('/api/v1/books')).items.length,2)
 await dialog.locator('input[maxlength="500"]').fill('浏览器验收文章')
 await dialog.locator('input[maxlength="300"]').fill('验收作者')
 await click('加入待读')
 await dialog.waitFor({state:'hidden'})
 let book=(await api('/api/v1/books')).items.find(item=>item.title==='浏览器验收文章')
 assert(book && book.author==='验收作者' && book.reading_status==='unread')
 report('正文预览不入库，编辑标题作者后保存为待读')
 await page.getByRole('button',{name:'浏览器验收文章操作',exact:true}).click()
 await page.locator('article.book-card').filter({hasText:'浏览器验收文章'}).getByRole('button',{name:'标记为已读',exact:true}).click()
 await page.getByLabel('阅读状态',{exact:true}).selectOption('read')
 await page.waitForFunction(()=>document.querySelectorAll('article.book-card').length===1)
 assert.equal((await api('/api/v1/books/'+book.id)).reading_status,'read')
 await page.screenshot({path:join(runDir,'library.png'),fullPage:true})
 report('手动阅读状态与书房筛选')
 await api('/api/v1/books/'+book.id,'PATCH',{reading_status:'unread'})
 const chapter=(await api(`/api/v1/books/${book.id}/chapters`)).items[0]
 const content=await api(`/api/v1/reading/${book.id}/chapters/${chapter.id}`)
 const paragraph=content.paragraphs[1]
 await api('/api/v1/notes','POST',{book_id:book.id,chapter_id:chapter.id,paragraph_id:paragraph.id,title:'验收笔记',content:'这是浏览器验收的笔记内容。'})
 await go('/notes')
 await page.getByText('这是浏览器验收的笔记内容。',{exact:true}).waitFor()
 await click('编辑标签');await page.locator('dialog[open] input').fill('验收，阅读');await click('保存')
 await page.locator('dialog[open]').waitFor({state:'hidden'})
 await page.getByLabel('按标签筛选').selectOption('阅读')
 await page.getByRole('link',{name:'回到原文',exact:true}).waitFor()
 await click('制作复习卡片');await click('保存卡片');await page.locator('dialog[open]').waitFor({state:'hidden'})
 await click('复习卡片')
 await click('显示答案');await click('记住了')
 await page.getByText('当前没有到期卡片。',{exact:true}).waitFor()
 const card=(await api('/api/v1/study/cards?due_only=false')).items[0]
 assert.equal(card.revision,1)
 const repeated=await context.request.post(`http://127.0.0.1:18765/api/v1/study/cards/${card.id}/grade`,{data:{grade:'good',revision:0}})
 assert.equal(repeated.status(),409)
 report('笔记标签、卡片创建、揭示答案后评分及重复评分拒绝')
 await click('全部笔记与摘录')
 const noteHref=await page.getByRole('link',{name:'回到原文',exact:true}).getAttribute('href')
 assert.equal(new URL(noteHref,'http://localhost').searchParams.get('paragraph'),paragraph.id)
 await page.getByRole('link',{name:'回到原文',exact:true}).click()
 await page.locator('#paragraph-'+paragraph.id).waitFor()
 await page.locator('#paragraph-'+paragraph.id+'.reader-search-hit').waitFor()
 // Trigger a real reader save by changing view after active time has elapsed.
 await delay(2200)
 await page.getByRole('link',{name:'退出阅读',exact:true}).click()
 await page.waitForURL('**/booklight/book/**')
 await go('')
 for(let i=0;i<30;i++) {book=await api('/api/v1/books/'+book.id);if(book.reading_status!=='unread')break;await delay(100)}
 assert.notEqual(book.reading_status,'unread')
 report('笔记跳转真实阅读器并记录有效阅读状态')
 await go('/topics')
 await page.getByLabel('选择专题').selectOption('acceptance')
 await page.getByPlaceholder('这些材料如何解释制度变迁？哪些观点一致，哪些存在分歧？').fill('比较雨水收集的好处与限制')
 await click('跨材料提问')
 const cite=page.locator('main article a').filter({hasText:'→'}).first()
 await cite.waitFor()
 await page.screenshot({path:join(runDir,'topics.png'),fullPage:true})
 const citationUrl=new URL(await cite.getAttribute('href'),'http://localhost')
 const quote=citationUrl.searchParams.get('quote')
 const targetId=citationUrl.searchParams.get('paragraph')
 await cite.click()
 await page.locator('#paragraph-'+targetId+'.reader-search-hit').waitFor()
 assert((await page.locator('#paragraph-'+targetId).textContent()).includes(quote))
 await page.screenshot({path:join(runDir,'citation-reader.png'),fullPage:true})
 report('专题检索、问答入库、校验引用及真实阅读器段落跳转（外部 AI 为测试响应）')
 await go('/sources');await click('RSS 订阅')
 await page.getByLabel('订阅地址').fill('https://example.org/acceptance.xml');await click('添加订阅')
 await page.getByText('RSS acceptance article',{exact:true}).waitFor()
 await click('预览并导入');await click('提取并预览')
 await page.locator('dialog[open]').getByText('RSS 完整正文',{exact:false}).first().waitFor()
 await click('加入待读');await page.locator('dialog[open]').waitFor({state:'hidden'})
 const rssBook=(await api('/api/v1/books')).items.find(item=>item.title==='RSS 完整正文')
 assert(rssBook && rssBook.source_url==='https://example.org/acceptance-article')
 report('真实 RSS 订阅存储与解析、原文导入（网络响应为固定夹具）')
 await page.getByLabel('订阅地址').fill('http://127.0.0.1/private');await click('添加订阅')
 await page.getByRole('alert').waitFor()
 assert(!(await page.getByRole('alert').textContent()).includes('请求失败（400）'))
 report('RSS 字符串 detail 错误显示')
 await page.setViewportSize({width:390,height:844})
 for(const [path,name] of [['/notes','study-mobile'],['/topics','topics-mobile'],['/sources','sources-mobile']]) {
  await go(path);await delay(350)
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`${name} overflows horizontally`)
  await page.screenshot({path:join(runDir,name+'.png'),fullPage:true})
 }
 report('390px 窄屏布局无横向溢出')
 assert.deepEqual(errors,[])
 report('浏览器无未捕获页面错误')
} catch(error) {
 console.error(error)
 errors.push(error.message)
 if(page) await page.screenshot({path:join(runDir,'failure.png'),fullPage:true}).catch(()=>{})
 process.exitCode=1
} finally {
 await writeFile(join(runDir,'results.json'),JSON.stringify({checks,errors},null,2))
 await writeFile(join(runDir,'backend.log'),backendLog)
 await browser?.close()
 await server?.close()
 backend.kill()
 console.log('Artifacts:',runDir)
}
