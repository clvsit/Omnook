import test from 'node:test'
import assert from 'node:assert/strict'
import { useArticleReading } from './useArticleReading.js'

test('migration retries and preserves anchors, pending scroll flushes before page hide', async t => {
  const storage = new Map([
    ['trave-map:article-progress', JSON.stringify({ '/src/assets/articles/a.md': 35 })],
    ['trave-map:article-favorites', '["a.md"]'],
    ['trave-map:last-article', 'a.md'],
    ['trave-map:article-recent', '["b.txt"]'],
  ])
  const original = globalThis.fetch
  t.after(() => {
    reader.stopReadingSync()
    globalThis.fetch = original
    delete globalThis.localStorage
    delete globalThis.window
    delete globalThis.document
  })
  globalThis.localStorage = { getItem: k => storage.get(k), removeItem: k => storage.delete(k) }
  globalThis.window = Object.assign(new EventTarget(), { clearTimeout, setTimeout, setInterval, clearInterval })
  globalThis.document = new EventTarget()
  const state = { favorites: ['a.md'], progress: {}, recent: ['a.md', 'b.txt'], revision: '1' }
  let offline = true
  const puts = []
  globalThis.fetch = async (url, options) => {
    if (offline) return Response.json({ detail: 'offline' }, { status: 503 })
    if (options.method === 'PUT') {
      const body = JSON.parse(options.body)
      puts.push(body)
      Object.assign(state.progress, body.progress)
      state.revision = String(Number(state.revision) + 1)
    }
    return Response.json(state)
  }
  const reader = useArticleReading()
  await reader.startReadingSync()
  assert.equal(storage.size, 4)
  assert.match(reader.syncError.value, /offline/)
  offline = false
  await reader.refreshReading()
  assert.equal(storage.size, 0)
  assert.equal(puts[0].legacy, true)
  assert.equal(puts[0].progress['a.md'].position, 35)
  assert.equal(puts[0].favorites['a.md'], true)
  assert.equal(reader.recentPaths.value[0], 'a.md')
  for (const anchor of [120, 150]) {
    reader.queueReading({ progress: { 'a.md': { anchor, position: 20, furthest: 35 } } }, 500)
  }
  window.dispatchEvent(new Event('pagehide'))
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(puts.length, 2)
  assert.equal(puts[1].progress['a.md'].anchor, 150)
  state.favorites = []
  state.revision = '5'
  await reader.refreshReading()
  assert.equal(reader.favorites.value.length, 0)
  offline = true
  reader.queueReading({ favorites: { 'b.txt': true } })
  await new Promise(resolve => setImmediate(resolve))
  assert.match(reader.syncError.value, /offline/)
  offline = false
  await reader.refreshReading()
  assert.equal(puts.at(-1).favorites['b.txt'], true)
})
