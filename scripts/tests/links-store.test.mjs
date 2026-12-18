import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

test('both views share state; saves serialize and failures can be retried', async () => {
  const originalFetch = globalThis.fetch
  const originalStorage = globalThis.localStorage
  const saved = []
  let failing = false
  let active = 0
  let maximum = 0
  globalThis.localStorage = { getItem: () => null, setItem() {} }
  globalThis.fetch = async (_url, options) => {
    if (options.method === 'GET') return { ok: true, json: async () => ({ quickLinksMigrated: true, folders: [], bookmarks: [{ id: 'one', title: '原名称', url: 'https://example.com/', favorite: false }], tags: [] }) }
    active++
    maximum = Math.max(maximum, active)
    await new Promise(resolve => setTimeout(resolve, 5))
    active--
    if (failing) return { ok: false }
    saved.push(JSON.parse(options.body))
    return { ok: true, json: async () => ({ success: true }) }
  }
  const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
  try {
    const { useLinks } = await server.ssrLoadModule('/src/composables/useLinks.js')
    const quick = useLinks()
    const all = useLinks()
    await quick.load()
    quick.bookmarks.value[0].favorite = true
    assert.equal(all.bookmarks.value[0].favorite, true)
    const first = quick.flush()
    all.bookmarks.value[0].title = '修改名称'
    const second = all.flush()
    await Promise.all([first, second])
    assert.equal(maximum, 1)
    assert.equal(saved.at(-1).bookmarks[0].title, '修改名称')
    assert.equal(saved.at(-1).quickLinksMigrated, true)
    failing = true
    all.bookmarks.value = []
    await assert.rejects(all.flush())
    assert.match(quick.error.value, /重试保存/)
    failing = false
    await quick.flush()
    assert.equal(quick.error.value, '')
    assert.deepEqual(saved.at(-1).bookmarks, [])
  } finally {
    await server.close()
    globalThis.fetch = originalFetch
    globalThis.localStorage = originalStorage
  }
})
