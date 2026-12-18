import assert from 'node:assert/strict'
import test from 'node:test'
import { masonryLayout } from './useImageGridWindow.js'

test('mixed portrait and landscape photos stay within columns without overlapping', () => {
  const images = Array.from({ length: 300 }, (_, id) => ({ id }))
  const ratios = new Map(images.map(image => [`${image.id}:`, [.65, 1, 1.5, 2][image.id % 4]]))
  for (const width of [280, 600, 1000, 1600]) {
    const layout = masonryLayout(images, width, 220, ratios)
    const bottoms = new Map()
    for (const item of layout.items) {
      assert.ok(item.left + item.width <= width + .001)
      assert.ok(item.top >= (bottoms.get(item.left) || 0))
      bottoms.set(item.left, item.top + item.height)
      assert.ok(item.top + item.height <= layout.height + .001)
    }
    assert.equal(layout.items.length, images.length)
  }
})

test('pagination preserves existing positions and versioned dimensions do not leak', () => {
  const images = Array.from({ length: 10000 }, (_, id) => ({ id }))
  const small = masonryLayout(images.slice(0, 120), 1100)
  const large = masonryLayout(images, 1100)
  assert.deepEqual(large.items.slice(0, 120), small.items)
  const visible = large.items.filter(item => item.top + item.height >= 100000 - 600 && item.top <= 101500)
  assert.ok(visible.length > 0 && visible.length < 100)
  const changed = masonryLayout([{ id: 'a', imageVersion: 'new' }], 400, 220, new Map([['a:old', .6]]))
  assert.equal(changed.items[0].ratio, 4 / 3)
  assert.equal(masonryLayout([], 400).height, 0)
})
