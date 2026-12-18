import test from 'node:test'
import assert from 'node:assert/strict'
import { createRenderer } from 'vue'
import { useImageActivity } from './useImageActivity.js'

test('folder migration, offline retry and cross-device activity refresh', async t => {
  let legacy = 'old-folder'
  let offline = true
  let tick
  const original = globalThis.fetch
  globalThis.localStorage = {
    getItem: key => key === 'trave-map:image-last-folder' ? legacy : null,
    removeItem: key => { assert.equal(key, 'trave-map:image-last-folder'); legacy = null },
    setItem: () => assert.fail('No browser writes expected'),
  }
  globalThis.document = new EventTarget()
  globalThis.window = Object.assign(new EventTarget(), {
    setInterval(fn, ms) { assert.equal(ms, 10000); tick = fn; return 1 },
    clearInterval() { tick = null },
  })
  const state = { favorites: [], history: [], folder: 'server-folder', revision: '1' }
  const changes = []
  globalThis.fetch = async (url, options) => {
    if (offline) throw new Error('offline')
    if (options.method === 'PUT') {
      const body = JSON.parse(options.body)
      changes.push(body)
      if (body.action === 'favorite') state.favorites = [body.id]
      if (body.action === 'view') state.history = [body.id]
      state.revision += 'x'
    }
    return Response.json(state)
  }
  let store
  const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {} })
  const app = renderer.createApp({ setup() { store = useImageActivity(); return () => null } })
  app.mount({})
  t.after(() => {
    app.unmount()
    globalThis.fetch = original
    delete globalThis.localStorage
    delete globalThis.window
    delete globalThis.document
    assert.equal(tick, null)
  })
  await store.refreshActivity()
  assert.equal(legacy, 'old-folder')
  offline = false
  await tick()
  assert.deepEqual(changes[0], { action: 'importFolder', id: 'old-folder' })
  assert.equal(legacy, null)
  assert.equal(store.activity.value.folder, 'server-folder')
  offline = true
  await store.changeActivity('favorite', 'a')
  assert.match(store.activityError.value, /offline/)
  await store.changeActivity('view', 'b')
  offline = false
  await tick()
  assert.equal(store.activityError.value, '')
  assert.deepEqual(state.favorites, ['a'])
  assert.deepEqual(state.history, ['b'])
  Object.assign(state, { favorites: [], history: ['c', 'b'], revision: 'remote' })
  await tick()
  assert.equal(store.favoriteIds.value.has('a'), false)
  assert.deepEqual(store.activity.value.history, ['c', 'b'])
})
