import test from 'node:test'
import assert from 'node:assert/strict'
import { createRenderer, ref } from 'vue'
import { useChoiceWheelGroups } from './useChoiceWheelGroups.js'
import { useWheelSync } from './useWheelSync.js'

test('migration waits for confirmation and failed spin retries reuse the event id', async t => {
  const options = [{ label: 'A', weight: 2 }, { label: 'B', weight: 1 }]
  let legacy = JSON.stringify({ options, groups: [{ id: 'g', name: 'Test', options }] })
  const state = { revision: '1', favorite: true, history: [], uses: 0, groups: [], stars: [] }
  let offline = true
  const spins = []
  const original = globalThis.fetch
  globalThis.window = Object.assign(new EventTarget(), { setTimeout, clearTimeout, setInterval, clearInterval })
  globalThis.document = new EventTarget()
  globalThis.localStorage = { getItem: () => legacy, removeItem: () => { legacy = null } }
  globalThis.fetch = async (_, request) => {
    if (request.body) {
      const body = JSON.parse(request.body)
      if (body.spin) spins.push(body.spin.id)
      if (offline) throw new Error('offline')
      if (body.legacy) Object.assign(state, { draft: body.draft, groups: body.groups })
      if (body.spin) state.uses++
      state.revision += 'x'
    }
    return Response.json(state)
  }
  const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {}, parentNode() {}, nextSibling() {} })
  let model, sync
  const app = renderer.createApp({
    setup() {
      model = useChoiceWheelGroups([])
      sync = useWheelSync(model, ref(false))
      return () => null
    },
  })
  t.after(() => {
    app.unmount()
    globalThis.fetch = original
    delete globalThis.window
    delete globalThis.document
    delete globalThis.localStorage
  })
  app.mount({})
  await new Promise(setImmediate)
  assert.ok(legacy)
  assert.ok(sync.storageMessage.value)
  assert.equal(sync.favorite.value, true)
  offline = false
  await sync.sync()
  assert.equal(legacy, null)
  assert.equal(model.groups.value[0].name, 'Test')
  offline = true
  await sync.recordSpin('A', 'Test')
  assert.ok(sync.storageMessage.value)
  offline = false
  await sync.sync()
  assert.equal(spins.length, 2)
  assert.equal(spins[0], spins[1])
  assert.equal(sync.uses.value, 1)
  assert.equal(sync.storageMessage.value, '')
})

