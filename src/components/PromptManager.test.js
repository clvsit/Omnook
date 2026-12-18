import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import * as vue from 'vue'
import { compileScript, parse } from 'vue/compiler-sfc'
import { createLatestRequest } from '../composables/latestRequest.js'
import { usePromptActivity } from '../composables/usePromptActivity.js'

const source = readFileSync(new URL('./PromptManager.vue', import.meta.url), 'utf8')
const compiled = compileScript(parse(source).descriptor, { id: 'prompt-test' }).content
  .replace(/^import .+ from .+\r?\n/gm, '').replace('export default', 'return')
const items = [
  { id: 'story', categoryId: 'source', title: '故事线', type: 'storyline' },
  { id: 'child', categoryId: 'source', storylineId: 'story', title: '匹配子项', type: 'standard' },
  { id: 'hidden', categoryId: 'source', storylineId: 'story', title: '其他子项', type: 'standard' },
  { id: 'orphan', categoryId: 'source', title: '独立项', type: 'standard' },
]

async function mount(t, moveHandler, cleanupHandler, activityHandler) {
  const calls = []
  let app
  t.after(() => app?.unmount())
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url, options })
    if (url.includes('/activity')) return activityHandler?.(options) || Response.json({ revision: '1', activities: {} })
    if (url.includes('/orphan-assets/')) return cleanupHandler(url, options)
    if (url.endsWith('/move-batch')) return moveHandler(url, options)
    return Response.json(url.endsWith('/categories')
      ? { categories: [{ id: 'source', name: '来源' }, { id: 'target', name: '目标' }] }
      : { prompts: items })
  })
  for (const [name, value] of Object.entries({
    document: { addEventListener() {}, removeEventListener() {} },
    window: { addEventListener() {}, removeEventListener() {}, setInterval() { return 1 }, clearInterval() {} },
    localStorage: { getItem() { return null }, setItem() {} },
  })) {
    const original = Object.getOwnPropertyDescriptor(globalThis, name)
    Object.defineProperty(globalThis, name, { value, configurable: true, writable: true })
    t.after(() => original ? Object.defineProperty(globalThis, name, original) : delete globalThis[name])
  }
  const dependencies = { ...vue, createLatestRequest, usePromptActivity, VirtualList: {}, StorylineGraphEditor: {},
    applyRouteQuery: () => ({ query: {} }), useVisualHeight() {}, MEDIA_API_BASE: '' }
  const component = new Function(...Object.keys(dependencies), compiled)(...Object.values(dependencies))
  let api
  const renderer = vue.createRenderer({ createComment: () => ({}), insert() {}, remove() {}, parentNode() {}, nextSibling() {} })
  app = renderer.createApp({ setup() {
    api = component.setup({}, { expose() {} })
    return () => null
  } })
  app.mount({})
  await new Promise(resolve => setImmediate(resolve))
  await api.selectCategory('source')
  await vue.nextTick()
  return { api, calls }
}

test('copy only counts on success, retry keeps event id and sync preserves edits', async t => {
  const state = { revision: '1', activities: {} }
  const writes = []
  let fail = true
  const { api } = await mount(t, null, null, options => {
    if (options.method === 'POST') {
      const body = JSON.parse(options.body)
      writes.push(body)
      if (fail) return Response.json({ detail: 'offline' }, { status: 503 })
      state.revision = '2'
      state.activities.child = { count: 1, variantId: 'v1', lastUsedAt: '2026-12-17T01:00:00Z' }
    }
    return Response.json(state)
  })
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator')
  t.after(() => original ? Object.defineProperty(globalThis, 'navigator', original) : delete globalThis.navigator)
  let denied = true
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { clipboard: {
    async writeText() { if (denied) throw new Error('denied') },
  } } })
  document.createElement = () => ({ style: {}, select() {} })
  document.body = { appendChild() {}, removeChild() {} }
  document.execCommand = () => false
  api.selectedPromptId.value = 'child'
  api.selectedVariantId.value = 'v1'
  api.editForm.content = '未保存的文本'
  api.hasUnsavedChanges.value = true
  await api.copyPromptContent()
  assert.equal(writes.length, 0)
  denied = false
  await api.copyPromptContent()
  await new Promise(resolve => setImmediate(resolve))
  assert.match(api.activityError.value, /offline/)
  fail = false
  await api.syncActivity()
  assert.equal(writes.length, 2)
  assert.equal(writes[0].eventId, writes[1].eventId)
  assert.equal(writes[0].variantId, 'v1')
  assert.equal(writes[0].content, undefined)
  api.activityFilter.value = 'history'
  assert.deepEqual(api.filteredPrompts.value.map(p => p.id), ['child'])
  state.revision = '3'
  state.activities.story = { favorite: true }
  await api.syncActivity()
  api.activityFilter.value = 'favorite'
  assert.deepEqual(api.filteredPrompts.value.map(p => p.id), ['story'])
  assert.equal(api.editForm.content, '未保存的文本')
  assert.equal(api.hasUnsavedChanges.value, true)
})

test('filtered bulk selection includes all storyline children and preserves unsaved edits', async t => {
  const { api } = await mount(t)
  api.hasUnsavedChanges.value = true
  api.toggleBatchSelection()
  assert.equal(api.batchSelecting.value, false)
  api.hasUnsavedChanges.value = false
  api.toggleBatchSelection()
  api.searchQuery.value = '匹配子项'
  api.toggleBatchVisible(true)
  assert.deepEqual([...api.batchSelection.value], ['story'])
  assert.equal(api.batchIncludedCount.value, 3)
  api.batchMove.categoryId = 'target'
  assert.equal(api.batchMovingCount.value, 3)
  api.toggleBatchPrompt(api.prompts.value.find(item => item.id === 'child'))
  assert.deepEqual([...api.batchSelection.value], ['story'])
  api.searchQuery.value = ''
  api.toggleBatchVisible(true)
  assert.equal(api.batchIncludedCount.value, 4)
  api.toggleBatchVisible(false)
  assert.equal(api.batchSelection.value.size, 0)
})

test('failed migration retains selection; retry blocks duplicate actions and updates category counts', async t => {
  let attempts = 0
  let finishMove
  const { api, calls } = await mount(t, async () => {
    attempts += 1
    if (attempts === 1) return Response.json({ detail: '迁移失败' }, { status: 500 })
    return new Promise(resolve => { finishMove = () => resolve(Response.json({
      success: true, prompts: items.map(item => ({ ...item, categoryId: 'target' })), skippedIds: [],
    })) })
  })
  api.toggleBatchSelection()
  api.toggleBatchVisible(true)
  api.batchMove.categoryId = 'target'
  await api.moveSelectedPrompts()
  assert.equal(api.batchMove.error, '迁移失败')
  assert.equal(api.batchSelection.value.size, 2)
  assert.equal(api.currentPrompts.value.length, 4)
  const pending = api.moveSelectedPrompts()
  assert.equal(api.batchMove.busy, true)
  await api.moveSelectedPrompts()
  api.toggleBatchSelection()
  await api.selectCategory(null)
  assert.equal(api.batchSelecting.value, true)
  assert.equal(api.selectedCategoryId.value, 'source')
  finishMove()
  await pending
  assert.equal(api.batchMove.busy, false)
  assert.equal(api.batchSelection.value.size, 0)
  assert.equal(api.currentPrompts.value.length, 0)
  assert.equal(api.categorySummary('target').total, 4)
  assert.equal(calls.filter(call => call.url.endsWith('/move-batch')).length, 2)
  assert.deepEqual(JSON.parse(calls.at(-1).options.body), { promptIds: ['story', 'orphan'], categoryId: 'target' })
})

test('time sorting respects groups, direction, unknown dates and saved manual order', async t => {
  const { api } = await mount(t)
  const date = day => `2026-12-0${day}T00:00:00Z`
  api.prompts.value = [
    { id: 'late', categoryId: 'source', type: 'storyline', title: '晚创建', order: 0, createdAt: date(3), updatedAt: date(1) },
    { id: 'early', categoryId: 'source', type: 'storyline', title: '早创建', order: 1, createdAt: date(1), updatedAt: date(3) },
    { id: 'a', categoryId: 'source', type: 'standard', storylineId: 'late', title: '匹配子项', order: 2, createdAt: date(1), updatedAt: date(3) },
    { id: 'b', categoryId: 'source', type: 'standard', storylineId: 'late', title: '另一子项', order: 0, createdAt: date(2), updatedAt: date(2) },
    { id: 'unknown', categoryId: 'source', type: 'standard', storylineId: 'late', title: '旧数据', order: 1, updatedAt: 'invalid' },
    { id: 'old', categoryId: 'source', type: 'standard', title: '独立旧项', order: 0, createdAt: date(1), updatedAt: date(3) },
    { id: 'new', categoryId: 'source', type: 'standard', title: '独立新项', order: 1, createdAt: date(3), updatedAt: date(1) },
    { id: 'tie', categoryId: 'source', type: 'standard', title: '相同时间', order: 2, createdAt: '2026-12-03T08:00:00+08:00', updatedAt: date(1) },
  ]
  const original = JSON.stringify(api.prompts.value)
  const groupOrder = () => api.promptGroups.value.map(group => group.id)
  const children = id => api.promptGroups.value.find(group => group.id === id).children.map(prompt => prompt.id)
  assert.equal(api.canReorderPrompts.value, true)
  for (const [sort, stories, childIds, orphanIds] of [
    ['createdAt-desc', ['late', 'early'], ['b', 'a', 'unknown'], ['new', 'tie', 'old']],
    ['createdAt-asc', ['early', 'late'], ['a', 'b', 'unknown'], ['old', 'new', 'tie']],
    ['updatedAt-desc', ['early', 'late'], ['a', 'b', 'unknown'], ['old', 'new', 'tie']],
    ['updatedAt-asc', ['late', 'early'], ['b', 'a', 'unknown'], ['new', 'tie', 'old']],
  ]) {
    api.promptSort.value = sort
    assert.deepEqual(groupOrder(), [...stories, '__orphans__'])
    assert.deepEqual(children('late'), childIds)
    assert.deepEqual(children('__orphans__'), orphanIds)
    assert.equal(api.canReorderPrompts.value, false)
  }
  api.promptSort.value = 'default'
  assert.deepEqual(groupOrder(), ['late', 'early', '__orphans__'])
  assert.deepEqual(children('late'), ['b', 'unknown', 'a'])
  assert.equal(api.canReorderPrompts.value, true)
  assert.equal(JSON.stringify(api.prompts.value), original)

  api.promptSort.value = 'createdAt-desc'
  api.searchQuery.value = '匹配子项'
  assert.deepEqual(groupOrder(), ['late'])
  assert.deepEqual(children('late'), ['a'])
  api.searchQuery.value = ''
  await api.selectCategory(api.ALL_CATEGORY_ID)
  assert.equal(api.promptSort.value, 'createdAt-desc')
  api.promptSort.value = 'default'
  assert.equal(api.currentPrompts.value[0].updatedAt, date(3))
  assert.equal(api.canReorderPrompts.value, false)
  api.prompts.value.find(prompt => prompt.id === 'late').updatedAt = date(4)
  assert.equal(api.currentPrompts.value[0].id, 'late')
})

const cleanupPreview = { scanId: 'preview-token', items: [{ promptId: 'gone', bytes: 1024, fileCount: 1,
  paths: [{ path: 'prompts/gone', kind: 'directory', bytes: 1024, fileCount: 1 }] }], totalBytes: 1024, fileCount: 1, warnings: [] }

test('cleanup scans on click and requires explicit confirmation before deletion', async t => {
  let finishDelete
  const { api, calls } = await mount(t, null, (url) => url.endsWith('/scan')
    ? Response.json(cleanupPreview)
    : new Promise(resolve => { finishDelete = () => resolve(Response.json({ deleted: [{ path: 'prompts/gone' }], deletedBytes: 1024, skipped: [], failed: [] })) }))
  assert.equal(calls.filter(call => call.url.includes('/orphan-assets/')).length, 0)
  await api.openCleanup()
  assert.equal(api.cleanup.phase, 'ready')
  assert.equal(api.cleanup.totalBytes, 1024)
  assert.equal(calls.filter(call => call.url.endsWith('/cleanup')).length, 0)
  api.closeCleanup()
  assert.equal(api.cleanup.visible, false)
  assert.equal(calls.filter(call => call.url.endsWith('/cleanup')).length, 0)
  await api.openCleanup()
  const pending = api.confirmCleanup()
  await api.confirmCleanup()
  api.closeCleanup()
  assert.equal(api.cleanup.visible, true)
  assert.equal(api.cleanup.phase, 'deleting')
  finishDelete()
  await pending
  assert.equal(api.cleanup.phase, 'done')
  assert.equal(api.cleanup.result.deletedBytes, 1024)
  assert.equal(api.cleanup.scanId, '')
  const deletes = calls.filter(call => call.url.endsWith('/cleanup'))
  assert.equal(deletes.length, 1)
  assert.deepEqual(JSON.parse(deletes[0].options.body), { scanId: 'preview-token' })
})

test('cancelled scans cannot overwrite reopened results and failed cleanup requires rescan', async t => {
  let finishOldScan, scans = 0
  const { api } = await mount(t, null, url => {
    if (url.endsWith('/cleanup')) return Response.json({ detail: '扫描结果已过期，请重新扫描' }, { status: 409 })
    if (++scans === 1) return new Promise(resolve => { finishOldScan = () => resolve(Response.json({ ...cleanupPreview, scanId: 'stale' })) })
    return Response.json({ ...cleanupPreview, scanId: 'new' })
  })
  const first = api.openCleanup()
  await new Promise(resolve => setImmediate(resolve))
  api.closeCleanup()
  await api.openCleanup()
  finishOldScan()
  await first
  assert.equal(api.cleanup.scanId, 'new')
  await api.confirmCleanup()
  assert.equal(api.cleanup.phase, 'error')
  assert.match(api.cleanup.error, /过期/)
  assert.equal(api.cleanup.scanId, '')
  await api.scanCleanup()
  assert.equal(api.cleanup.phase, 'ready')
  assert.equal(api.cleanup.error, '')
})

test('closing an editor cancels gallery loading and ignores its late response', async t => {
  const { api } = await mount(t)
  let finish, signal
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    signal = options.signal
    return new Promise(resolve => { finish = () => resolve(Response.json({ items: [{ name: 'late.png' }], total: 1, hasMore: false, page: 1 })) })
  })
  await api.selectPrompt(api.prompts.value.find(item => item.id === 'orphan'))
  assert.equal(api.galleryLoading.value, true)
  await api.closePromptDetail()
  assert.equal(api.selectedPrompt.value, null)
  assert.equal(api.hasUnsavedChanges.value, false)
  assert.equal(api.galleryLoading.value, false)
  assert.equal(signal.aborted, true)
  finish()
  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(api.galleryItems.value, [])
  assert.equal(api.galleryTotal.value, 0)
})

test('closing protects unsaved edits and waits for in-progress saves', async t => {
  const { api } = await mount(t)
  api.selectedPromptId.value = 'orphan'
  api.syncEditForm()
  api.editForm.title = '未保存的标题'
  api.hasUnsavedChanges.value = true
  api.saving.value = true
  await api.closePromptDetail()
  assert.equal(api.selectedPromptId.value, 'orphan')
  assert.equal(api.confirmDialog.visible, false)
  api.saving.value = false
  const cancel = api.closePromptDetail()
  assert.equal(api.confirmDialog.visible, true)
  api.settleConfirm(false)
  await cancel
  assert.equal(api.selectedPromptId.value, 'orphan')
  assert.equal(api.editForm.title, '未保存的标题')
  assert.equal(api.hasUnsavedChanges.value, true)
  const discard = api.closePromptDetail()
  api.settleConfirm(true)
  await discard
  assert.equal(api.selectedPromptId.value, null)
  assert.equal(api.hasUnsavedChanges.value, false)
  assert.equal(api.prompts.value.find(item => item.id === 'orphan').title, '独立项')
})
