import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

// Exercise the component's actual request handlers with controlled response ordering.
const component = readFileSync(new URL('../../src/components/RssAggregator.vue', import.meta.url), 'utf8')
function handler(start, end) {
  return component.slice(component.indexOf(start), component.indexOf(end, component.indexOf(start)))
}
function harness() {
  const requests = []
  const notices = []
  const context = {
    AbortController, URLSearchParams, PAGE_SIZE: 60,
    listController: null, listVersion: 0, disposed: false,
    statusFilter: { value: 'all' }, selectedFeedId: { value: '' }, selectedCategory: { value: '' }, searchQuery: { value: '' },
    selectedDate: { value: '' },
    selectedPaperTopic: { value: '' }, paperTopicCounts: { value: {} },
    items: { value: [] }, selectedItem: { value: null }, page: { value: 1 },
    loading: { value: false }, loadingMore: { value: false },
    counts: { value: {} }, total: { value: 0 }, updatedAt: { value: null },
    showNotice: (...args) => notices.push(args),
    mediaJson: (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject })),
  }
  vm.createContext(context)
  vm.runInContext(handler('async function loadItems(', 'async function reload(') + handler('async function loadMore(', 'async function runRefreshJob('), context)
  vm.runInContext(handler('function setDateFilter(', 'async function markVisibleRead('), context)
  return { context, requests, notices }
}
const response = (id) => ({ items: [{ id }], total: 10, counts: { all: 10 } })

function readingHarness() {
  const requests = [], notices = []
  const first = { id: 'A', feedId: 'feed', isRead: false, archived: false, isFavorite: false }
  const second = { ...first, id: 'B' }
  const context = {
    AbortController, detailController: null, detailVersion: 0, disposed: false,
    detailReadyId: { value: null }, detailErrorId: { value: null }, selectedItem: { value: null },
    items: { value: [first, second] }, feeds: { value: [{ id: 'feed', unreadCount: 2 }] }, counts: { value: { unread: 2 } },
    showNotice: (...args) => notices.push(args), loadFeeds: async () => {}, loadItems: async () => {},
    mediaJson: (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject })),
  }
  vm.createContext(context)
  vm.runInContext(handler('async function selectItem(', 'function toggleItem('), context)
  return { context, first, second, requests, notices }
}

test('opening unread article immediately updates state/counts and starts saving before detail returns', async () => {
  const { context: c, first, requests: r } = readingHarness()
  const opening = c.selectItem(first)
  assert.equal(first.isRead, true)
  assert.equal(c.selectedItem.value.isRead, true)
  assert.equal(c.counts.value.unread, 1)
  assert.equal(c.feeds.value[0].unreadCount, 1)
  assert.equal(r[0].options.method, 'PATCH')
  assert.equal(r.length, 2)
  assert.equal(c.detailReadyId.value, null)
  r[0].resolve({ success: true })
  await Promise.resolve()
  assert.equal(c.counts.value.unread, 1) // Completion must not decrement twice.
  r[1].resolve({ item: { contentHtml: '<p>body</p>' } })
  await opening
  assert.equal(c.detailReadyId.value, 'A')
})

test('failed read persistence rolls back counts and flags without blocking article loading', async () => {
  const { context: c, first, requests: r, notices } = readingHarness()
  const opening = c.selectItem(first)
  r[0].reject(new Error('save failed'))
  await new Promise((resolve) => setImmediate(resolve))
  assert.equal(first.isRead, false)
  assert.equal(c.selectedItem.value.isRead, false)
  assert.equal(c.counts.value.unread, 2)
  assert.equal(c.feeds.value[0].unreadCount, 2)
  assert.equal(notices[0][0], 'save failed')
  r[1].resolve({ item: { contentHtml: '<p>body</p>' } })
  await opening
  assert.equal(c.detailReadyId.value, 'A')
})

test('article failure does not undo independently saved reading state', async () => {
  const { context: c, first, requests: r } = readingHarness()
  const opening = c.selectItem(first)
  r[1].reject(new Error('detail failed'))
  await opening
  assert.equal(c.detailErrorId.value, 'A')
  assert.equal(first.isRead, true)
  assert.equal(c.counts.value.unread, 1)
  r[0].resolve({ success: true })
  await Promise.resolve()
  assert.equal(c.counts.value.unread, 1)
})

test('successful persistence is not rolled back if a later list refresh fails', async () => {
  const { context: c, first, requests: r, notices } = readingHarness()
  c.loadFeeds = async () => { throw new Error('refresh failed') }
  const saving = c.setItem(first, { isRead: true })
  r[0].resolve({ success: true })
  await saving
  assert.equal(first.isRead, true)
  assert.equal(c.counts.value.unread, 1)
  assert.equal(notices[0][0], 'refresh failed')
})

test('retrying already-read state never decrements the badge twice', async () => {
  const { context: c, first, requests: r } = readingHarness()
  const initial = c.setItem(first, { isRead: true }, false)
  const duplicate = c.setItem(first, { isRead: true }, false)
  assert.equal(c.counts.value.unread, 1)
  r[0].resolve({ success: true })
  r[1].resolve({ success: true })
  await Promise.all([initial, duplicate])
  assert.equal(c.counts.value.unread, 1)
})

test('switching articles cancels only detail, not read persistence or the new article state', async () => {
  const { context: c, first, second, requests: r } = readingHarness()
  const a = c.selectItem(first)
  const b = c.selectItem(second)
  assert.equal(r[1].options.signal.aborted, true)
  assert.equal(r[0].options.signal, undefined)
  assert.equal(c.counts.value.unread, 0)
  r[0].reject(new Error('A save failed'))
  r[2].resolve({ success: true })
  r[3].resolve({ item: { contentHtml: 'B body' } })
  await b
  r[1].resolve({ item: { contentHtml: 'late A body' } })
  await a
  assert.equal(c.selectedItem.value.id, 'B')
  assert.equal(c.selectedItem.value.isRead, true)
  assert.equal(c.selectedItem.value.contentHtml, 'B body')
  assert.equal(c.counts.value.unread, 1)
})

function retentionHarness(confirm = true) {
  const calls = [], notices = []
  const context = {
    markingOlderRead: { value: false }, statusFilter: { value: 'unread' }, selectedFeedId: { value: 'feed-one' },
    retentionMonths: { value: 3 },
    feeds: { value: [{ id: 'feed-one', name: 'One' }] },
    window: { confirm: () => confirm }, encodeURIComponent,
    mediaJson: async (...args) => { calls.push(args); return { updated: 123 } },
    showNotice: (...args) => notices.push(args), loadFeeds: async () => {}, loadItems: async () => {},
  }
  vm.createContext(context)
  vm.runInContext(handler('async function markOlderUnreadRead(', 'async function exportOpml('), context)
  return { context, calls, notices }
}

test('retention dropdown offers months 1–6, defaults to 3, and follows page-read', () => {
  const template = component.slice(0, component.indexOf('<script setup>'))
  assert.match(template, /v-if="selectedFeedId && statusFilter === 'unread'"/)
  assert.ok(template.indexOf('@click="markOlderUnreadRead"') > template.indexOf('@click="markVisibleRead"'))
  assert.match(template, /v-model.number="retentionMonths"/)
  assert.match(template, /v-for="months in 6"/)
  assert.match(component, /const retentionMonths = ref\(3\)/)
})

test('retention request is source scoped, confirms before writing, and reports server count', async () => {
  const { context: c, calls, notices } = retentionHarness()
  await c.markOlderUnreadRead()
  assert.equal(calls.length, 1)
  assert.equal(calls[0][0], '/api/rss/feeds/feed-one/read-older?months=3')
  assert.equal(calls[0][1].method, 'POST')
  assert.match(notices[0][0], /123/)
  assert.equal(c.markingOlderRead.value, false)
})

test('retention sends selected month count and rejects invalid values', async () => {
  for (const months of [1, 2, 4, 5, 6]) {
    const { context: c, calls } = retentionHarness()
    c.retentionMonths.value = months
    await c.markOlderUnreadRead()
    assert.equal(calls[0][0], `/api/rss/feeds/feed-one/read-older?months=${months}`)
  }
  for (const months of [0, 7, 1.5, '3']) {
    const { context: c, calls } = retentionHarness()
    c.retentionMonths.value = months
    await c.markOlderUnreadRead()
    assert.equal(calls.length, 0)
  }
})

test('retention never writes on cancelled confirmation or wrong view', async () => {
  const cancelled = retentionHarness(false)
  await cancelled.context.markOlderUnreadRead()
  assert.equal(cancelled.calls.length, 0)
  const { context: c, calls } = retentionHarness()
  c.statusFilter.value = 'favorite'
  await c.markOlderUnreadRead()
  c.statusFilter.value = 'unread'
  c.selectedFeedId.value = ''
  await c.markOlderUnreadRead()
  assert.equal(calls.length, 0)
})

test('retention prevents duplicate submission and restores button after failure', async () => {
  const { context: c, calls, notices } = retentionHarness()
  c.markingOlderRead.value = true
  await c.markOlderUnreadRead()
  assert.equal(calls.length, 0)
  c.markingOlderRead.value = false
  c.mediaJson = async () => { throw new Error('offline') }
  await c.markOlderUnreadRead()
  assert.equal(c.markingOlderRead.value, false)
  assert.match(notices[0][0], /offline/)
})

function saveHarness(item = { id: 'item/1', title: 'A' }) {
  const requests = []
  const notices = []
  const pushes = []
  const context = {
    encodeURIComponent,
    savingArticle: { value: false },
    selectedItem: { value: item },
    items: { value: [item] },
    router: { push: (target) => pushes.push(target) },
    showNotice: (...args) => notices.push(args),
    mediaJson: (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject })),
  }
  vm.createContext(context)
  vm.runInContext(handler('async function saveToArticles(', 'async function setItem('), context)
  return { context, requests, notices, pushes, item }
}

test('preview can save one item into the article library and open it later', async () => {
  const template = component.slice(0, component.indexOf('<script setup>'))
  const actions = template.slice(template.indexOf('class="rss-preview-actions"'), template.indexOf('rss-preview-empty'))
  assert.match(actions, /@click="saveToArticles"/)
  assert.match(actions, /存入文章库/)
  assert.match(actions, /在文章库打开/)
  assert.match(actions, /正在保存/)

  const { context, requests, notices, pushes, item } = saveHarness()
  const pending = context.saveToArticles()
  assert.equal(context.savingArticle.value, true)
  assert.equal(requests.length, 1)
  assert.equal(requests[0].url, '/api/rss/items/item%2F1/save-article')
  assert.equal(requests[0].options.method, 'POST')
  requests[0].resolve({ path: 'Hello.md', alreadySaved: false })
  await pending
  assert.equal(context.savingArticle.value, false)
  assert.equal(item.articlePath, 'Hello.md')
  assert.equal(context.selectedItem.value.articlePath, 'Hello.md')
  assert.equal(notices[0][0], '已存入文章库，可再用按钮打开')

  await context.saveToArticles()
  assert.equal(requests.length, 1)
  assert.equal(pushes.length, 1)
  assert.equal(pushes[0].path, '/articles')
  assert.equal(pushes[0].query.path, 'Hello.md')
})

test('saving an article reports an existing file and a failed request', async () => {
  const existing = saveHarness()
  const pending = existing.context.saveToArticles()
  existing.requests[0].resolve({ path: 'Hello.md', alreadySaved: true })
  await pending
  assert.equal(existing.notices[0][0], '这篇已经在文章库里')
  assert.equal(existing.item.articlePath, 'Hello.md')

  const failed = saveHarness()
  const failing = failed.context.saveToArticles()
  failed.requests[0].reject(new Error('无法存入文章库'))
  await failing
  assert.equal(failed.context.savingArticle.value, false)
  assert.deepEqual(failed.notices[0], ['无法存入文章库', 'error'])
  assert.equal(failed.item.articlePath, undefined)

  failed.context.savingArticle.value = true
  await failed.context.saveToArticles()
  assert.equal(failed.requests.length, 1)
})

test('subscription management actions have a single location outside the page header', () => {
  const template = component.slice(0, component.indexOf('<script setup>'))
  const header = template.slice(template.indexOf('<header class="rss-header">'), template.indexOf('</header>'))
  assert.doesNotMatch(header, /openAddDialog|exportOpml|opmlInput\?\.click/)
  assert.match(header, /@click="refreshAll"/)
  assert.match(header, /@click="retryFailed"/)
  assert.doesNotMatch(template, /class="rss-manage-button"/)
  for (const action of ['@click="openAddDialog"', '@click="exportOpml"', '@click="opmlInput?.click()"']) {
    assert.equal(template.split(action).length - 1, 1, action)
  }
  const toolbar = template.slice(template.indexOf('class="rss-source-workspace-actions"'), template.indexOf('<div class="rss-source-table">'))
  assert.match(toolbar, /openAddDialog/)
  assert.match(toolbar, /exportOpml/)
  assert.match(toolbar, /opmlInput\?\.click/)
  assert.match(template, /ref="opmlInput"/)
  assert.match(template, /@change="importOpml"/)
})

test('switching articles resets only the reading pane after rendering', () => {
  const pane = { scrollTop: 640, scrollLeft: 20 }
  const selectedItem = { value: { id: 'first' } }
  let watcher
  const context = { previewEl: { value: pane }, selectedItem, watch: (source, callback, options) => { watcher = { source, callback, options } } }
  vm.createContext(context)
  vm.runInContext(handler('function resetPreviewScroll(', 'watch([() => selectedItem.value?.id, activeTab]'), context)
  assert.equal(watcher.options.flush, 'post')
  assert.equal(watcher.source(), 'first')
  selectedItem.value = { id: 'second' }
  assert.equal(watcher.source(), 'second')
  watcher.callback()
  assert.equal(pane.scrollTop, 0)
  assert.equal(pane.scrollLeft, 0)
  context.previewEl.value = null
  assert.doesNotThrow(() => watcher.callback())
})

test('late old response cannot replace latest filter results', async () => {
  const { context: c, requests: r } = harness()
  const old = c.loadItems()
  c.selectedFeedId.value = 'new-feed'
  const latest = c.loadItems()
  assert.equal(r[0].options.signal.aborted, true)
  r[1].resolve(response('new'))
  await latest
  r[0].resolve(response('old'))
  await old
  assert.equal(c.items.value[0].id, 'new')
})

test('old pagination cannot append to a new filter', async () => {
  const { context: c, requests: r } = harness()
  c.items.value = [{ id: 'first' }]
  const more = c.loadMore()
  c.selectedCategory.value = 'News'
  const latest = c.loadItems()
  r[1].resolve(response('news'))
  await latest
  r[0].resolve(response('old-page-2'))
  await more
  assert.equal(c.items.value.length, 1)
  assert.equal(c.items.value[0].id, 'news')
  assert.equal(c.page.value, 1)
})

test('changing the date clears the old results and starts a filtered first page', async () => {
  const { context: c, requests: r } = harness()
  c.items.value = [{ id: 'first' }]
  c.selectedItem.value = c.items.value[0]
  c.total.value = 120
  const more = c.loadMore()
  c.setDateFilter('2026-11-12')
  assert.equal(c.items.value.length, 0)
  assert.equal(c.total.value, 0)
  assert.equal(c.selectedItem.value, null)
  const latest = c.loadItems()
  const query = new URLSearchParams(r[1].url.split('?')[1])
  assert.equal(query.get('date'), '2026-11-12')
  assert.equal(query.get('page'), '1')
  r[1].resolve(response('dated'))
  r[0].resolve(response('stale'))
  await Promise.all([latest, more])
  assert.equal(c.items.value.length, 1)
  assert.equal(c.items.value[0].id, 'dated')
})

test('failed pagination retries same page and ignores repeated clicks', async () => {
  const { context: c, requests: r, notices } = harness()
  const first = c.loadMore()
  await c.loadMore()
  assert.equal(r.length, 1)
  r[0].reject(new Error('offline'))
  await first
  assert.equal(c.page.value, 1)
  assert.equal(notices.length, 1)
  const retry = c.loadMore()
  assert.equal(new URLSearchParams(r[1].url.split('?')[1]).get('page'), '2')
  r[1].resolve(response('second'))
  await retry
  assert.equal(c.page.value, 2)
})

test('response for changed filter is ignored even before next debounced request', async () => {
  const { context: c, requests: r } = harness()
  const request = c.loadItems()
  c.searchQuery.value = 'new search'
  r[0].resolve(response('stale'))
  await request
  assert.equal(c.items.value.length, 0)
})

test('paper topic is sent to the server and stale topic pagination cannot append', async () => {
  const { context: c, requests: r } = harness()
  c.selectedPaperTopic.value = 'agents'
  const initial = c.loadItems()
  assert.equal(new URLSearchParams(r[0].url.split('?')[1]).get('paperTopic'), 'agents')
  r[0].resolve({ ...response('agent'), paperTopics: { agents: 10 } })
  await initial
  const more = c.loadMore()
  c.selectedPaperTopic.value = 'rag'
  const fresh = c.loadItems()
  r[2].resolve(response('retrieval'))
  await fresh
  r[1].resolve(response('old-agent'))
  await more
  assert.deepEqual(Array.from(c.items.value, row => row.id), ['retrieval'])
})

test('background classification refresh keeps an open article even after it becomes read', async () => {
  const { context: c, requests: r } = harness()
  c.selectedItem.value = { id: 'reading', isRead: true, contentHtml: '<p>Article</p>' }
  const refresh = c.loadItems({ keepPreview: true })
  r[0].resolve(response('next-unread'))
  await refresh
  assert.equal(c.selectedItem.value.id, 'reading')
  assert.equal(c.selectedItem.value.contentHtml, '<p>Article</p>')
})
