import test from 'node:test'
import assert from 'node:assert/strict'
import { createRenderer, h } from 'vue'
import { useVideoCategories } from './useVideoCategories.js'

test('legacy data survives a failed import, then syncs from the server without browser writes', async t => {
  const original = globalThis.fetch
  t.after(() => {
    globalThis.fetch = original
    for (const key of ['window', 'document', 'localStorage']) delete globalThis[key]
  })
  let legacy = JSON.stringify({ categories: [{ id: 'old', name: '学习' }], files: [['a', 'old']] })
  globalThis.localStorage = {
    getItem: () => legacy,
    removeItem: () => { legacy = null },
    setItem: () => assert.fail('unexpected local write'),
  }
  let tick
  globalThis.document = new EventTarget()
  globalThis.window = Object.assign(new EventTarget(), {
    setInterval(fn, delay) { assert.equal(delay, 10000); tick = fn; return 1 },
    clearInterval() { tick = null },
  })
  const state = { revision: '1', categories: [], files: [] }
  let fail = true
  globalThis.fetch = async (url, options) => {
    if (options.method === 'POST') {
      const body = JSON.parse(options.body)
      assert.equal(body.action, 'import')
      assert.deepEqual(body.assignments, [['a', 'old']])
      if (fail) return Response.json({ detail: 'offline' }, { status: 503 })
      Object.assign(state, { revision: '2', categories: [{ id: 'new', name: '学习' }], files: [['a', 'new']] })
    }
    return Response.json(state)
  }
  let store
  const renderer = createRenderer({ createElement: () => ({}), insert() {}, remove() {} })
  const app = renderer.createApp({ setup() { store = useVideoCategories(); return () => h('div') } })
  app.mount({})
  await store.refreshCategories()
  assert.ok(legacy)
  assert.match(store.syncError.value, /offline/)
  fail = false
  await store.refreshCategories()
  assert.equal(legacy, null)
  assert.equal(store.assignments.value.get('a'), 'new')
  store.category.value = 'new'
  store.startSync()
  await new Promise(resolve => setImmediate(resolve))
  Object.assign(state, { revision: '3', categories: [], files: [] })
  await tick()
  assert.equal(store.category.value, '')
  assert.equal(store.assignments.value.size, 0)
  app.unmount()
  assert.equal(tick, null)
})
