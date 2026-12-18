import assert from 'node:assert/strict'
import test from 'node:test'
import { anchorFromFraction, locateAnchor, readingRatio } from '../../src/composables/articleAnchor.js'

const blocks = [
  { start: 0, length: 100 },
  { start: 100, length: 50 },
  { start: 150, length: 20 },
]

test('locateAnchor stays on the same block when only the fraction changes', () => {
  const early = locateAnchor(blocks, 10)
  const late = locateAnchor(blocks, 90)
  assert.equal(early.index, 0)
  assert.equal(late.index, 0)
  assert.ok(late.fraction > early.fraction)
  assert.equal(locateAnchor(blocks, 120).index, 1)
})

test('anchorFromFraction round-trips through locateAnchor', () => {
  const anchor = anchorFromFraction(100, 50, 0.4)
  const located = locateAnchor(blocks, anchor)
  assert.equal(located.index, 1)
  assert.equal(anchor, 120)
  assert.ok(Math.abs(located.fraction - 0.4) < 0.02)
})

test('readingRatio reports how far the anchor is through the text', () => {
  assert.equal(readingRatio(150, 200), 75)
  assert.equal(readingRatio(0, 0), 0)
  assert.equal(readingRatio(500, 200), 100)
})
