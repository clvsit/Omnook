import assert from 'node:assert/strict'
import { test } from 'node:test'
import { groupSearchResults, resolveReadingStart } from '../../src/booklight/utils/reader.js'
import { collectReaderPages, pageForReadingPosition } from '../../src/booklight/utils/readerPagination.js'
import { paragraphSegments, selectionToolbarPosition } from '../../src/booklight/utils/annotations.js'

const chapters = [{ id: 'first' }, { id: 'second' }]
const saved = {
  chapter_id: 'second', paragraph_id: 'paragraph', scroll_offset: 150,
  locator: { page_index: 3, paragraph_fraction: 0.35 },
}

test('resume uses the saved paragraph and retains legacy fallbacks', () => {
  assert.deepEqual(resolveReadingStart(chapters, saved, {}), {
    chapterId: 'second', paragraphId: 'paragraph', fraction: 0.35,
    pageIndex: 3, scrollOffset: 150, center: false,
  })
  const legacy = resolveReadingStart(chapters, { ...saved, paragraph_id: null }, {})
  assert.equal(legacy.scrollOffset, 150)
  assert.equal(legacy.pageIndex, 3)
  assert.equal(legacy.paragraphId, null)
})

test('an explicit paragraph link overrides saved progress and a removed chapter falls back safely', () => {
  const linked = resolveReadingStart(chapters, saved, { chapter: 'second', paragraph: 'linked' })
  assert.equal(linked.paragraphId, 'linked')
  assert.equal(linked.fraction, 0)
  assert.equal(linked.center, true)
  const stale = resolveReadingStart(chapters.slice(0, 1), saved, { chapter: 'second', paragraph: 'linked' })
  assert.equal(stale.chapterId, 'first')
  assert.equal(stale.paragraphId, null)
})

test('pagination restores the saved fragment and clamps older page indexes', () => {
  const layout = collectReaderPages([
    { paragraphId: 'before', fragments: [{ page: 0, height: 50 }] },
    { paragraphId: 'paragraph', fragments: [{ page: 0, height: 100 }, { page: 1, height: 100 }, { page: 2, height: 50 }] },
  ], 3)
  assert.equal(pageForReadingPosition(layout, { paragraphId: 'paragraph', fraction: 0.4 }), 1)
  assert.equal(pageForReadingPosition(layout, { paragraphId: 'paragraph', fraction: 0.9 }), 2)
  assert.equal(pageForReadingPosition(layout, { paragraphId: 'missing', pageIndex: 5 }), 2)
})

test('an evidence link carries the quote into the reader location', () => {
  const linked = resolveReadingStart(chapters, saved, { chapter: 'first', paragraph: 'p', quote: '原文依据' })
  assert.equal(linked.quote, '原文依据')
  assert.equal(linked.highlight, true)
  assert.equal(linked.paragraphId, 'p')
})

test('overlapping highlights preserve source text and offsets', () => {
  const segments = paragraphSegments({
    content: 'A😀BCDE',
    highlights: [{ start_offset: 1, end_offset: 4 }, { start_offset: 3, end_offset: 6 }],
  })
  assert.equal(segments.map((segment) => segment.text).join(''), 'A😀BCDE')
})

test('the selection toolbar uses the space below text at the top of a narrow viewport', () => {
  const position = selectionToolbarPosition(
    { left: 12, right: 74, top: 62, bottom: 82 },
    { left: 0, right: 320, top: 60, bottom: 540 },
    { width: 290, height: 48 },
  )
  assert.deepEqual(position, { left: 8, top: 90 })
})

test('search groups by chapter id even when chapters have the same title', () => {
  const hit = (chapter, paragraph) => ({ chapter_id: chapter, chapter_title: 'Untitled', paragraph_id: paragraph })
  const groups = groupSearchResults([hit('first', 'a'), hit('second', 'b'), hit('first', 'c')])
  assert.deepEqual(groups.map((group) => [group.id, group.items.map((item) => item.paragraph_id)]), [
    ['first', ['a', 'c']], ['second', ['b']],
  ])
})
