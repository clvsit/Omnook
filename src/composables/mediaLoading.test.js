import assert from 'node:assert/strict'
import test from 'node:test'
import { createRenderer, nextTick, ref } from 'vue'
import { useLiveSearch } from './useLiveSearch.js'
import { usePagedImages } from './usePagedImages.js'
import { updateImagePrefix } from './imagePageUpdates.js'
import { gridWindow } from './useImageGridWindow.js'

function mount(setup) {
  let value
  const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {}, parentNode() {}, nextSibling() {} })
  const app = renderer.createApp({ setup() { value = setup(); return () => null } })
  app.mount({})
  return { value, close: () => app.unmount() }
}
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b }); return { promise, resolve, reject } }
const wait = () => new Promise(resolve => setTimeout(resolve, 5))

test('search rejects stale successes and failures, clears immediately and cancels on close', async () => {
  const query = ref('first'), enabled = ref(true), calls = []
  const scope = mount(() => useLiveSearch(query, (text, signal) => {
    const request = deferred(); calls.push({ text, signal, ...request }); return request.promise
  }, { delay: 0, enabled }))
  const api = scope.value
  const first = api.runSearch()
  query.value = 'second'
  assert.equal(calls[0].signal.aborted, true)
  await wait()
  calls[0].resolve({ items: ['stale'] }); await first
  assert.equal(api.data.value, null)
  assert.equal(api.loading.value, true)
  calls[1].resolve({ items: ['fresh'] }); await wait()
  assert.deepEqual(api.data.value.items, ['fresh'])
  query.value = 'third'; await wait()
  query.value = ''
  assert.equal(api.loading.value, false)
  calls[2].reject(new Error('old error')); await wait()
  assert.equal(api.error.value, '')
  assert.equal(api.data.value, null)
  query.value = 'close'; await wait()
  enabled.value = false
  assert.equal(calls[3].signal.aborted, true)
  calls[3].resolve({ items: ['hidden'] }); await wait()
  assert.equal(api.data.value, null)
  query.value = 'unmount'; enabled.value = true
  scope.close(); await wait()
  assert.equal(calls.length, 4)
})

test('Enter cancels the scheduled search and unmount rejects in-flight results', async () => {
  const query = ref(''), calls = []
  const scope = mount(() => useLiveSearch(query, (text, signal) => {
    const request = deferred(); calls.push({ signal, ...request }); return request.promise
  }, { delay: 0 }))
  query.value = 'enter'
  const pending = scope.value.runSearch()
  await wait()
  assert.equal(calls.length, 1)
  scope.close()
  assert.equal(calls[0].signal.aborted, true)
  calls[0].resolve({ total: 99 }); await pending
  assert.equal(scope.value.data.value, null)
})

test('paged images merge loads once, reject old filters and refill at the post-delete offset', async () => {
  const calls = []
  const scope = mount(() => usePagedImages((offset, limit, signal) => {
    const request = deferred(); calls.push({ offset, limit, signal, ...request }); return request.promise
  }, 2))
  const api = scope.value
  const stale = api.loadImages()
  const current = api.loadImages()
  assert.ok(calls[0].signal.aborted)
  calls[0].resolve({ images: [{ id: 'old' }], total: 1 }); await stale
  assert.deepEqual(api.images.value, [])
  calls[1].resolve({ images: [{ id: 'a' }, { id: 'b' }], total: 4, hasMore: true }); await current
  const more = api.loadImages(true)
  assert.equal(api.loadImages(true), more)
  calls[2].resolve({ images: [{ id: 'c' }, { id: 'd' }], total: 4, hasMore: false }); await more
  assert.deepEqual(api.images.value.map(x => x.id), ['a', 'b', 'c', 'd'])
  const reset = api.loadImages()
  calls[3].resolve({ images: [{ id: 'a' }, { id: 'b' }], total: 4, hasMore: true }); await reset
  api.remove(['a'])
  const refill = api.loadImages(true)
  assert.equal(calls[4].offset, 1)
  calls[4].resolve({ images: [{ id: 'c' }, { id: 'd' }], total: 3, hasMore: false }); await refill
  assert.deepEqual(api.images.value.map(x => x.id), ['b', 'c', 'd'])
  assert.equal(api.total.value, 3)
  assert.equal(api.hasMore.value, false)
  scope.close()
})

test('grid windows stay bounded with 10000 images and cover the viewport after resizing', () => {
  for (const [width, mobile] of [[1200, false], [390, true], [300, false]]) {
    const result = gridWindow(10000, width, 900, 100000, 185, mobile)
    assert.ok(result.end - result.start < 120)
    assert.ok(Math.floor(result.start / result.columns) * result.rowHeight <= 100000)
    assert.ok(Math.ceil(result.end / result.columns) * result.rowHeight >= 100900)
  }
  assert.equal(gridWindow(0, 500, 900, 0, 185, false).end, 0)
})


test('local edits, moves and uploads preserve pagination boundaries', () => {
  const items = [{ id: 'a', rank: 1 }, { id: 'b', rank: 2 }]
  const compare = (a, b) => a.rank - b.rank
  const matches = image => !image.excluded
  const uploadLater = updateImagePrefix(items, [{ id: 'z', rank: 9 }], 10, true, matches, compare)
  assert.deepEqual(uploadLater.images.map(x => x.id), ['a', 'b'])
  assert.equal(uploadLater.total, 11)
  const uploadBefore = updateImagePrefix(items, [{ id: 'z', rank: 0 }], 10, true, matches, compare)
  assert.deepEqual(uploadBefore.images.map(x => x.id), ['z', 'a', 'b'])
  const renamed = updateImagePrefix(items, [{ id: 'a', rank: 9 }], 10, true, matches, compare)
  assert.deepEqual(renamed.images.map(x => x.id), ['b'])
  assert.equal(renamed.total, 10)
  const moved = updateImagePrefix(items, [{ id: 'a', excluded: true }], 10, true, matches, compare)
  assert.deepEqual(moved.images.map(x => x.id), ['b'])
  assert.equal(moved.total, 9)
})
