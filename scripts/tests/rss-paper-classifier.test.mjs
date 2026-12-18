import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const source = readFileSync(new URL('../../src/components/RssPaperClassifier.vue', import.meta.url), 'utf8')
function harness() {
  const requests = [], changes = [], timers = []
  const ref = value => ({ value })
  const context = {
    props: { feedId: 'papers', date: '2026-11-23' }, disposed: false, timer: null, version: 0, lastProgress: null,
    data: ref(null), limit: ref(100), unreadOnly: ref(true), consent: ref(false), busy: ref(false), error: ref(''), message: ref(''),
    controller: new AbortController(), document: { hidden: false }, encodeURIComponent,
    emit: name => changes.push(name), clearTimeout: () => {}, setTimeout: fn => { timers.push(fn); return timers.length },
    mediaJson: (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject })),
  }
  context.active = { get value() { return context.data.value?.job?.state === 'running' } }
  context.job = { get value() { return context.data.value?.job } }
  vm.createContext(context)
  vm.runInContext(source.slice(source.indexOf('async function load()'), source.indexOf('onMounted(')), context)
  return { c: context, requests, changes, timers }
}
const status = (job = null) => ({ classified: job?.completed || 0, ai: { available: true, consentToken: 'token' }, job })

test('opening classifier restores state with GET only, never starts a model request', async () => {
  const { c, requests: r, timers } = harness()
  const pending = c.load()
  r[0].resolve(status({ id: 'job', state: 'running', completed: 4 }))
  await pending
  assert.equal(r[0].options.method, undefined)
  assert.equal(r.length, 1)
  assert.equal(timers.length, 1)
  await c.start()
  assert.equal(r.length, 1)
})

test('classification submits only chosen range and prevents duplicate clicks', async () => {
  const { c, requests: r } = harness()
  c.data.value = status(); c.consent.value = true
  const start = c.start()
  await c.start()
  assert.equal(r.length, 1)
  assert.equal(r[0].options.method, 'POST')
  assert.equal(r[0].options.body.date, '2026-11-23')
  assert.equal(r[0].options.body.limit, 100)
  assert.equal(r[0].options.body.unreadOnly, true)
  assert.equal(r[0].options.body.consentToken, 'token')
  r[0].resolve({ job: { id: 'job' } })
  await new Promise(resolve => setImmediate(resolve))
  r[1].resolve(status({ id: 'job', state: 'running', completed: 0 }))
  await start
  assert.equal(c.busy.value, false)
})

test('progress refreshes reading results and hidden page does not schedule polling', async () => {
  const { c, requests: r, changes, timers } = harness()
  let load = c.load()
  r[0].resolve(status({ id: 'job', state: 'running', completed: 0 }))
  await load
  c.document.hidden = true
  load = c.load()
  r[1].resolve(status({ id: 'job', state: 'running', completed: 8 }))
  await load
  assert.deepEqual(changes, ['changed'])
  assert.equal(timers.length, 1)
  assert.equal(r.every(request => request.options.method === undefined), true)
})

test('unmounted or superseded responses cannot overwrite classifier state', async () => {
  const { c, requests: r } = harness()
  const first = c.load(), second = c.load()
  r[1].resolve(status({ state: 'succeeded', completed: 10 }))
  await second
  r[0].resolve(status({ state: 'running', completed: 1 }))
  await first
  assert.equal(c.data.value.job.completed, 10)
  const pending = c.load()
  c.disposed = true
  r[2].resolve(status({ state: 'succeeded', completed: 20 }))
  await pending
  assert.equal(c.data.value.job.completed, 10)
})

test('a changed AI destination requires a fresh confirmation', async () => {
  const { c, requests: r } = harness()
  c.data.value = status(); c.consent.value = true
  const load = c.load()
  r[0].resolve({ ...status(), ai: { available: true, consentToken: 'new-service' } })
  await load
  assert.equal(c.consent.value, false)
})
