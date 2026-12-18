import test from 'node:test'
import assert from 'node:assert/strict'
import { bookmarkColumns, layoutBookmarks, viewportBatch, windowItems } from './bookmarkLayout.js'
import { useBookmarkWindow } from './useBookmarkWindow.js'
import { createRenderer, nextTick, ref } from 'vue'

const items = n => Array.from({ length: n }, (_, id) => ({ id: String(id) }))

test('variable heights keep row-major drag indices and non-overlapping positions', () => {
  const cols = layoutBookmarks(items(7), 3, 100, new Map([['0', 180], ['3', 50]]))
  assert.deepEqual(cols[0].items.map(x => [x.origIdx, x.top]), [[0, 0], [3, 188], [6, 246]])
  assert.equal(cols[0].height, 354)
  assert.deepEqual(cols[1].items.map(x => x.origIdx), [1, 4])
})

test('10000 cards retain a bounded visible window and a pinned drag source', () => {
  const cols = layoutBookmarks(items(10000), 6, 100)
  const visible = cols.flatMap(col => windowItems(col.items, 50000, 52000, 0))
  assert.ok(visible.length < 130)
  assert.ok(visible.some(x => x.origIdx === 0))
  assert.ok(visible.filter(x => x.origIdx !== 0).every(x => x.top + x.height >= 50000 && x.top <= 52000))
  assert.deepEqual(windowItems([], 0, 100), [])
})

test('view size chooses how many columns fit the same width', () => {
  assert.equal(bookmarkColumns(1200, 'comfortable'), 5)
  assert.equal(bookmarkColumns(476, 'comfortable'), 2)
  assert.ok(bookmarkColumns(1200, 'compact') > bookmarkColumns(1200, 'comfortable'))
  assert.ok(bookmarkColumns(1200, 'comfortable') > bookmarkColumns(1200, 'large'))
  assert.equal(bookmarkColumns(350, 'compact'), 3)
  assert.equal(bookmarkColumns(350, 'large'), 1)
  assert.equal(bookmarkColumns(0, 'large'), 1)
})

test('batch sizes adapt to viewport height, column count and card height', () => {
  assert.ok(viewportBatch(1500, 6, 100) > viewportBatch(500, 6, 100))
  assert.ok(viewportBatch(800, 6, 100) > viewportBatch(800, 2, 100))
  assert.equal(viewportBatch(300, 2, 1000), 4)
})

test('scroll scheduling is coalesced, pagination fills the viewport, reset and teardown work', async () => {
  const saved = Object.fromEntries(['requestAnimationFrame', 'cancelAnimationFrame', 'ResizeObserver', 'getComputedStyle'].map(k => [k, globalThis[k]]))
  const frames = new Map(), observers = []
  let sequence = 0, api
  globalThis.requestAnimationFrame = cb => { frames.set(++sequence, cb); return sequence }
  globalThis.cancelAnimationFrame = id => frames.delete(id)
  globalThis.getComputedStyle = () => ({ paddingLeft: '12', paddingRight: '12' })
  globalThis.ResizeObserver = class {
    constructor(callback) { this.callback = callback; observers.push(this) }
    observe() {}
    unobserve() {}
    disconnect() { this.disconnected = true }
  }
  const renderer = createRenderer({
    createComment: () => ({}), insert() {}, remove() {}, parentNode() {}, nextSibling() {},
  })
  const data = ref(items(10000)), thumb = ref('none'), size = ref('comfortable')
  const app = renderer.createApp({ setup() { api = useBookmarkWindow(data, thumb, size); return () => null } })
  async function flush() {
    await nextTick()
    for (let i = 0; i < 20 && frames.size; i++) {
      const callbacks = [...frames.values()]; frames.clear()
      callbacks.forEach(cb => cb())
      await nextTick()
    }
    assert.equal(frames.size, 0, 'must settle without a render loop')
  }
  try {
    app.mount({})
    api.scrollContainer.value = { scrollTop: 0, clientWidth: 1224, clientHeight: 800 }
    await nextTick()
    observers[0].callback()
    api.schedule(); api.schedule(); api.schedule()
    assert.equal(frames.size, 1)
    await flush()
    assert.ok(api.layout.value[0].height >= 1400)
    assert.ok(api.masonryColumns.value.flat().length < 200)
    api.scrollContainer.value.scrollTop = api.layout.value[0].height - 500
    api.schedule()
    await flush()
    assert.ok(api.masonryColumns.value.flat().some(x => x.origIdx > 50))
    // Measure a card, then change width and thumb mode to invalidate old sizes.
    const measured = { __bookmarkId: '0', getBoundingClientRect: () => ({ height: 160 }) }
    api.vMeasureCard.mounted(measured, { value: '0' })
    observers[1].callback([{ target: measured }])
    await flush()
    assert.equal(api.layout.value[0].items[0].height, 160)
    api.scrollContainer.value.clientWidth = 500
    observers[0].callback()
    await flush()
    assert.equal(api.layout.value.length, 2)
    assert.notEqual(api.layout.value[0].items[0].height, 160)
    size.value = 'large'
    await flush()
    assert.equal(api.layout.value.length, 1)
    size.value = 'compact'
    await flush()
    assert.equal(api.layout.value.length, bookmarkColumns(476, 'compact'))
    size.value = 'comfortable'
    await flush()
    assert.equal(api.layout.value.length, 2)
    thumb.value = 'portrait'
    await flush()
    assert.equal(api.scrollContainer.value.scrollTop, 0)
    assert.ok(api.layout.value[0].items[0].height > 300)
    api.vMeasureCard.unmounted(measured)
    data.value = items(3)
    api.resetPagination()
    await flush()
    assert.equal(api.scrollContainer.value.scrollTop, 0)
    assert.equal(api.masonryColumns.value.flat().length, 3)
    data.value = []
    await flush()
    assert.equal(api.masonryColumns.value.flat().length, 0)
    api.schedule()
    app.unmount()
    assert.equal(frames.size, 0)
    assert.ok(observers.every(observer => observer.disconnected))
  } finally {
    app.unmount()
    Object.assign(globalThis, saved)
  }
})
