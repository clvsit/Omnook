import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createChapterNoteDrafts } from '../../src/booklight/utils/chapterNoteDrafts.js'

function memoryStorage() {
  const values = new Map()
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  }
}

function deferred() {
  let resolve
  const promise = new Promise((done) => { resolve = done })
  return { promise, resolve }
}

const settle = () => new Promise((resolve) => setImmediate(resolve))

test('the autosave timer submits the latest edit', { timeout: 1000 }, async () => {
  const storage = memoryStorage()
  const submitted = deferred()
  const drafts = createChapterNoteDrafts({
    storage: () => storage,
    delay: 5,
    loadNote: async () => ({ content: '' }),
    saveNote: async (_, __, content) => {
      submitted.resolve(content)
      return { content }
    },
  })
  const chapter = drafts.open('book', 'chapter')
  await settle()
  drafts.edit(chapter, 'first edit')
  drafts.edit(chapter, 'latest edit')
  assert.equal(await submitted.promise, 'latest edit')
  await settle()
  assert.equal(storage.getItem(chapter.key), null)
  drafts.close(chapter)
})

test('switching chapters flushes the previous draft without changing the next chapter', async () => {
  const storage = memoryStorage()
  const save = deferred()
  const writes = []
  const drafts = createChapterNoteDrafts({
    storage: () => storage,
    loadNote: async (_, chapterId) => ({ content: chapterId }),
    saveNote: async (...args) => {
      writes.push(args)
      return save.promise
    },
  })
  const first = drafts.open('book', 'first')
  await settle()
  drafts.edit(first, 'first draft')
  assert.equal(storage.getItem(first.key), 'first draft')
  drafts.close(first)

  const second = drafts.open('book', 'second')
  await settle()
  assert.deepEqual(writes, [['book', 'first', 'first draft']])
  save.resolve({ content: 'first draft' })
  await settle()
  assert.equal(second.state.content, 'second')
  assert.equal(storage.getItem(first.key), null)
  drafts.close(second)
})

test('reopening a chapter serializes writes and retains newer edits until they are confirmed', async () => {
  const storage = memoryStorage()
  const writes = []
  const drafts = createChapterNoteDrafts({
    storage: () => storage,
    loadNote: async () => ({ content: 'original' }),
    saveNote: async (_, __, content) => {
      const request = deferred()
      writes.push({ content, ...request })
      return request.promise
    },
  })
  const chapter = drafts.open('book', 'chapter')
  await settle()
  drafts.edit(chapter, 'first edit')
  drafts.close(chapter)

  const reopened = drafts.open('book', 'chapter')
  assert.equal(reopened.state.content, 'first edit')
  drafts.edit(reopened, 'original')
  drafts.close(reopened)
  assert.deepEqual(writes.map((write) => write.content), ['first edit'])
  writes[0].resolve({ content: 'first edit' })
  await settle()
  assert.deepEqual(writes.map((write) => write.content), ['first edit', 'original'])
  assert.equal(storage.getItem(chapter.key), 'original')
  writes[1].resolve({ content: 'original' })
  await settle()
  assert.equal(storage.getItem(chapter.key), null)
})

test('failed saves survive a reload, including drafts that clear a note', async () => {
  const storage = memoryStorage()
  const writes = []
  let online = true
  let rejectWrites = true
  const options = {
    storage: () => storage,
    loadNote: async () => {
      if (!online) throw new Error('offline')
      return { content: 'server note' }
    },
    saveNote: async (_, __, content) => {
      writes.push(content)
      if (rejectWrites) throw new Error('offline')
      return { content }
    },
  }
  const beforeReload = createChapterNoteDrafts(options)
  const chapter = beforeReload.open('book', 'chapter')
  await settle()
  beforeReload.edit(chapter, '')
  await beforeReload.save(chapter)
  assert.equal(chapter.state.saveError, 'offline')
  assert.equal(storage.getItem(chapter.key), '')
  beforeReload.close(chapter)

  online = false
  const afterReload = createChapterNoteDrafts(options)
  const restored = afterReload.open('book', 'chapter')
  await settle()
  assert.equal(restored.state.loadError, 'offline')
  assert.equal(restored.state.content, '')
  assert.equal(restored.state.restored, true)

  online = true
  rejectWrites = false
  await afterReload.load(restored)
  assert.equal(restored.state.content, '')
  assert.deepEqual(writes, [''])
  await afterReload.save(restored)
  assert.deepEqual(writes, ['', ''])
  assert.equal(restored.state.dirty, false)
  assert.equal(storage.getItem(chapter.key), null)
  afterReload.close(restored)
})

test('reverting after an ambiguous save failure still sends the reverted text', async () => {
  const storage = memoryStorage()
  let serverContent = 'original'
  let timedOut = true
  const drafts = createChapterNoteDrafts({
    storage: () => storage,
    loadNote: async () => ({ content: serverContent }),
    saveNote: async (_, __, content) => {
      serverContent = content
      if (timedOut) throw new Error('timeout')
      return { content }
    },
  })
  const chapter = drafts.open('book', 'chapter')
  await settle()
  drafts.edit(chapter, 'first edit')
  await drafts.save(chapter)

  drafts.edit(chapter, 'original')
  assert.equal(storage.getItem(chapter.key), 'original')
  timedOut = false
  await drafts.save(chapter)
  assert.equal(serverContent, 'original')
  assert.equal(storage.getItem(chapter.key), null)
  drafts.close(chapter)
})
