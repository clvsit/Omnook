import test from 'node:test'
import assert from 'node:assert/strict'
import { buildRows, visibleRows } from './virtualRows.js'
import { createArticleCache } from './articleCache.js'
import { createLatestRequest } from './latestRequest.js'

test('variable grid rows use the tallest cell and preserve original indices', () => {
  const items = Array.from({ length: 7 }, (_, id) => ({ id }))
  const layout = buildRows(items, item => item.id, 3, 100, new Map([[0, 180], [3, 50], [4, 70], [5, 60]]), 8)
  assert.deepEqual(layout.rows.map(row => [row.top, row.height]), [[0, 180], [188, 70], [266, 100]])
  assert.equal(layout.height, 366)
  assert.deepEqual(layout.rows[1].cells.map(cell => cell.index), [3, 4, 5])
  assert.deepEqual(visibleRows(layout.rows, 190, 210).map(row => row.cells[0].key), [3])
})

test('10000 rows keep a bounded render window at the start, middle and end', () => {
  const items = Array.from({ length: 10000 }, (_, id) => ({ id }))
  for (const columns of [1, 2, 4]) {
    const layout = buildRows(items, item => item.id, columns, 120, new Map(), 8)
    for (const top of [0, 50000, layout.height - 900]) {
      const rows = visibleRows(layout.rows, Math.max(0, top - 900), top + 1800)
      assert.ok(rows.flatMap(row => row.cells).length < 100)
      assert.ok(rows[0].top <= top)
      assert.ok(rows.at(-1).top + rows.at(-1).height >= Math.min(layout.height, top + 900))
    }
  }
  assert.deepEqual(buildRows([], item => item.id, 1, 100, new Map()), { rows: [], height: 0 })
})

test('article cache refreshes recency and evicts by both entry count and string bytes', () => {
  const cache = createArticleCache({ maxEntries: 2, maxBytes: 100 })
  const body = { content: 'text', html: '<p>text</p>' }
  cache.set('a', body); cache.set('b', body)
  assert.equal(cache.get('a'), body)
  cache.set('c', body)
  assert.equal(cache.get('b'), null)
  assert.equal(cache.size, 2)
  assert.equal(cache.bytes, 60)
  cache.set('large', { content: 'x'.repeat(30), html: 'x'.repeat(10) })
  assert.equal(cache.size, 1)
  assert.equal(cache.get('a'), null)
  assert.equal(cache.bytes, 80)
  cache.set('oversized', { content: 'x'.repeat(100), html: '' })
  assert.equal(cache.get('oversized'), null)
  assert.equal(cache.size, 1)
  cache.clear()
  assert.equal(cache.size, 0)
  assert.equal(cache.bytes, 0)
})

test('article cache replacement releases previous size and does not retain oversize replacements', () => {
  const cache = createArticleCache({ maxEntries: 6, maxBytes: 40 })
  cache.set('a', { content: 'hello', html: 'world' })
  cache.set('a', { content: 'small', html: '' })
  assert.equal(cache.bytes, 10)
  cache.set('a', { content: 'x'.repeat(30), html: '' })
  assert.equal(cache.size, 0)
  assert.equal(cache.bytes, 0)
})

test('gallery and article requests are invalidated even if transport ignores abort', () => {
  const requests = createLatestRequest()
  const old = requests.start(), latest = requests.start()
  assert.ok(old.signal.aborted)
  assert.equal(old.isCurrent(), false)
  assert.equal(latest.isCurrent(), true)
  requests.cancel()
  assert.ok(latest.signal.aborted)
  assert.equal(latest.isCurrent(), false)
})
