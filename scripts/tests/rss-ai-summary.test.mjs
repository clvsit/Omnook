import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'
import { SummaryController } from '../../src/rss/summaryController.js'

test('AI composable waits for article readiness and queries only once per ready article', async () => {
  const source = readFileSync(new URL('../../src/composables/useRssAiSummary.js', import.meta.url), 'utf8')
    .replace(/^import .*$/gm, '').replace('export function', 'function')
  const calls = []
  let watcher, cleanup, visibility
  let isReady = false
  const context = {
    SummaryController, reactive: (value) => value,
    mediaJson: async (url) => { calls.push(url); return url.endsWith('/status') ? ready : empty('A') },
    watch: (sources, callback) => { watcher = () => callback(sources.map((getter) => getter())); watcher() },
    onBeforeUnmount: (callback) => { cleanup = callback },
    document: { hidden: false, addEventListener: (event, callback) => { visibility = callback }, removeEventListener: () => {} },
    item: () => 'A', isReady: () => isReady,
  }
  vm.createContext(context)
  vm.runInContext(source + '\nuseRssAiSummary(item, isReady)', context)
  assert.equal(calls.length, 0)
  visibility()
  assert.equal(calls.length, 0)
  isReady = true
  watcher()
  await Promise.resolve()
  await Promise.resolve()
  assert.equal(calls.length, 2)
  assert.ok(calls.every((url) => url.startsWith('/api/rss/ai/')))
  cleanup()
})

function deferred() {
  let resolve, reject
  const promise = new Promise((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}
const ready = { available: true, consentToken: 'approved-target', destination: 'api.x.ai' }
const empty = (itemId) => ({ summary: null, job: null, sufficient: true, itemId })
function harness(request) {
  const state = {}
  const timers = new Map()
  let next = 0
  let visible = true
  const controller = new SummaryController({
    request, update: (patch) => Object.assign(state, patch),
    schedule: (callback) => { timers.set(++next, callback); return next },
    unschedule: (id) => timers.delete(id), visible: () => visible,
  })
  return { state, controller, timers, setVisible: (value) => { visible = value } }
}

test('late article A state cannot overwrite article B', async () => {
  const old = deferred()
  let signal
  const { state, controller } = harness((url, options) => {
    if (url.endsWith('/status')) return Promise.resolve(ready)
    if (url.includes('/A/')) { signal = options.signal; return old.promise }
    return Promise.resolve(empty('B'))
  })
  const first = controller.select('A')
  await controller.select('B')
  assert.equal(signal.aborted, true)
  old.resolve(empty('A'))
  await first
  assert.equal(state.data.itemId, 'B')
  controller.dispose()
})

test('late generate response after switching article does not overwrite or submit again', async () => {
  const post = deferred()
  const calls = []
  const { state, controller } = harness((url, options) => {
    calls.push({ url, options })
    if (options?.method === 'POST') return post.promise
    return Promise.resolve(url.endsWith('/status') ? ready : empty(url.includes('/A/') ? 'A' : 'B'))
  })
  await controller.select('A')
  const generation = controller.generate(false, ready.consentToken)
  await controller.select('B')
  post.resolve({ job: { id: 'job-A', state: 'queued' } })
  await generation
  assert.equal(state.data.itemId, 'B')
  const writes = calls.filter((call) => call.options?.method === 'POST')
  assert.equal(writes.length, 1)
  assert.deepEqual(writes[0].options.body, { force: false, consent: true, consentToken: 'approved-target' })
  assert.equal(writes[0].options.headers['X-RSS-AI-Request'], '1')
  controller.dispose()
})

test('reopening restores an active task using GET only and pauses polling while hidden', async () => {
  const methods = []
  const { controller, timers, setVisible } = harness((url, options) => {
    methods.push(options?.method || 'GET')
    return Promise.resolve(url.endsWith('/status') ? ready : { ...empty('A'), job: { id: 'job-A', state: 'running' } })
  })
  await controller.select('A')
  assert.equal(timers.size, 1)
  setVisible(false)
  controller.pause()
  assert.equal(timers.size, 0)
  setVisible(true)
  await controller.resume()
  assert.equal(timers.size, 1)
  assert.ok(methods.every((method) => method === 'GET'))
  controller.dispose()
  assert.equal(timers.size, 0)
})

test('poll completion loads cached result without creating another task', async () => {
  let complete = false
  const summary = { overview: 'Cached result' }
  const calls = []
  const { state, controller } = harness((url, options) => {
    calls.push({ url, options })
    if (url.endsWith('/status')) return Promise.resolve(ready)
    if (url.includes('/jobs/')) return Promise.resolve({ job: { id: 'job', state: 'succeeded' } })
    return Promise.resolve({ ...empty('A'), summary: complete ? summary : null, job: { id: 'job', state: complete ? 'succeeded' : 'running' } })
  })
  await controller.select('A')
  complete = true
  await controller.poll('job', controller.epoch)
  assert.equal(state.data.summary, summary)
  assert.ok(calls.every((call) => !call.options?.method))
  controller.dispose()
})

test('failed regeneration preserves the prior summary and remains retryable', async () => {
  const oldSummary = { overview: 'Previous result' }
  const { state, controller } = harness((url, options) => {
    if (options?.method === 'POST') return Promise.reject(new Error('Daily quota reached'))
    return Promise.resolve(url.endsWith('/status') ? ready : { ...empty('A'), summary: oldSummary })
  })
  await controller.select('A')
  await controller.generate(true, ready.consentToken)
  assert.equal(state.data.summary, oldSummary)
  assert.equal(state.busy, false)
  assert.match(state.error, /quota/)
  controller.dispose()
})

test('disposing while a response is pending never updates the disposed component', async () => {
  const late = deferred()
  const { state, controller } = harness((url) => url.endsWith('/status') ? Promise.resolve(ready) : late.promise)
  const loading = controller.select('A')
  controller.dispose()
  late.resolve(empty('A'))
  await loading
  assert.equal(state.data, null)
})

test('AI result rendering stays plain text and entry is scoped to reading pane', () => {
  const panel = readFileSync(new URL('../../src/components/RssAiSummary.vue', import.meta.url), 'utf8')
  const aggregator = readFileSync(new URL('../../src/components/RssAggregator.vue', import.meta.url), 'utf8')
  assert.doesNotMatch(panel, /v-html/)
  assert.match(panel, /{{ summary.overview }}/)
  assert.match(panel, /可能产生费用/)
  assert.match(aggregator, /:ready="detailReadyId === selectedItem.id"/)
})
