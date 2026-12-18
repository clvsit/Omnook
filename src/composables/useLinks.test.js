import test from 'node:test'
import assert from 'node:assert/strict'
import { mergeLinkChanges } from '../utils/linkSync.js'
import { useLinks } from './useLinks.js'
import { QUICK_LINKS_KEY, defaultLinkGroups } from '../utils/quickLinks.js'

test('a fresh library transfers old bookmarks before clearing browser storage', async t => {
  const original = globalThis.fetch
  const legacy = new Map([
    ['bm-bookmarks', JSON.stringify([{ id: 'old', title: 'test', url: 'https://example.org', favorite: false }])],
    [QUICK_LINKS_KEY, JSON.stringify({ version: 1, groups: defaultLinkGroups().map((group, i) =>
      ({ ...group, links: i ? [] : [['test', 'https://example.org/', '']] })) })],
  ])
  globalThis.window = { localStorage: { getItem: k => legacy.get(k), removeItem: k => legacy.delete(k) } }
  let fail = true
  let data = { bookmarks: [], folders: [], tags: [], updatedAt: null, revision: 'empty' }
  globalThis.fetch = async (url, options) => {
    if (options.method === 'PUT') {
      if (fail) return Response.json({}, { status: 503 })
      data = { ...JSON.parse(options.body), updatedAt: 'now', revision: '1' }
    }
    return Response.json(data)
  }
  t.after(() => { globalThis.fetch = original; delete globalThis.window })
  const store = (await import('./useLinks.js?migration')).useLinks()
  await assert.rejects(store.load())
  assert.equal(legacy.size, 2)
  fail = false
  await store.load()
  assert.equal(legacy.size, 0)
  assert.equal(data.bookmarks.length, 1)
  assert.equal(data.bookmarks[0].id, 'old')
  assert.equal(data.bookmarks[0].favorite, true)
})

test('local changes do not resurrect deletions or replace remote edits', () => {
  const base = { folders: [], tags: [], bookmarks: [{ id: 'a', title: 'A' }, { id: 'b' }] }
  const local = structuredClone(base)
  local.bookmarks[0].favorite = true
  const remote = { ...base, bookmarks: [{ id: 'a', title: 'remote' }, { id: 'c' }] }
  assert.deepEqual(mergeLinkChanges(base, local, remote).bookmarks, [
    { id: 'a', title: 'remote', favorite: true }, { id: 'c' },
  ])
})

test('server wins over stale browser mirrors, retries rebase and remote refresh never writes back', async t => {
  const original = globalThis.fetch
  const legacy = new Map([['bm-bookmarks', '[{"id":"stale"}]'], ['bm-last-view', 'stale']])
  globalThis.window = { localStorage: {
    getItem: key => legacy.get(key), removeItem: key => legacy.delete(key),
    setItem: () => assert.fail('unexpected cache write'),
  } }
  globalThis.document = { hidden: false }
  t.after(() => {
    globalThis.fetch = original
    delete globalThis.window
    delete globalThis.document
  })
  const state = { folders: [], bookmarks: [{ id: 'a', title: 'A' }], tags: [], quickLinksMigrated: true,
    visits: {}, lastView: '__all__', revision: '1', updatedAt: '1' }
  let writes = 0
  globalThis.fetch = async (url, options) => {
    if (options.method === 'PUT') {
      writes++
      const body = JSON.parse(options.body)
      if (body.baseVersion !== state.updatedAt) return Response.json({}, { status: 409 })
      state.bookmarks = body.bookmarks
      state.updatedAt = state.revision = '3'
      return Response.json({ success: true, updatedAt: '3' })
    }
    if (options.method === 'PATCH') {
      const body = JSON.parse(options.body)
      state.visits = body.action === 'clear' ? {} : { [body.id]: 'now' }
    }
    return Response.json(state)
  }
  const links = useLinks()
  await links.load()
  assert.equal(legacy.size, 0)
  state.bookmarks[0].title = 'B'
  state.updatedAt = state.revision = '2'
  links.bookmarks.value[0].favorite = true
  await links.flush()
  assert.equal(state.bookmarks[0].title, 'B')
  assert.equal(state.bookmarks[0].favorite, true)
  await links.visit('a')
  assert.equal(links.visits.value.a, 'now')
  await links.clearHistory()
  assert.deepEqual(links.visits.value, {})
  state.bookmarks[0].favorite = false
  state.updatedAt = state.revision = '4'
  await links.sync()
  await links.flush()
  assert.equal(links.bookmarks.value[0].favorite, false)
  assert.equal(writes, 2)
})
