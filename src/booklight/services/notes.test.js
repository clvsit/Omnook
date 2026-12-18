import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  createHighlight, createNote, deleteNote, exportBookNotes, getBookNotes,
  recordNoteReturn, updateNote,
} from './notes'

describe('notes service', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )))
  })

  it('uses the annotation endpoints', async () => {
    await createHighlight({ book_id: 'book-1' })
    await createNote({ book_id: 'book-1', content: '笔记' })
    await getBookNotes('book-1', { query: '笔记' })
    await updateNote('note-1', { content: '更新' })
    await recordNoteReturn('note-1')
    await exportBookNotes('book-1', 'export-test-1')
    await deleteNote('note-1')
    expect(fetch.mock.calls.map(([path]) => path)).toEqual([
      '/api/v1/notes/highlights',
      '/api/v1/notes',
      '/api/v1/notes/books/book-1?query=%E7%AC%94%E8%AE%B0',
      '/api/v1/notes/note-1',
      '/api/v1/notes/note-1/return-events',
      '/api/v1/notes/books/book-1/exports',
      '/api/v1/notes/note-1',
    ])
  })
})
