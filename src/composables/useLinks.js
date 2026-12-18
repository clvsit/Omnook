import { ref, watch } from 'vue'
import { mediaJson } from '../api/client.js'
import { QUICK_LINKS_KEY } from '../utils/quickLinks.js'
import { migrateQuickLinks } from '../utils/linkMigration.js'
import { mergeLinkChanges } from '../utils/linkSync.js'

const endpoint = '/api/bookmarks'
const folders = ref([])
const bookmarks = ref([])
const tags = ref([])
const visits = ref({})
const ready = ref(false)
const error = ref('')
const status = ref('')
const activityError = ref('')
let lastView = '__all__'
let base, revision, timer, saving, loading, syncing
let applying = false
let dirty = false
let generation = 0
const activities = []
let sending

function snapshot() {
  return JSON.parse(JSON.stringify({ folders: folders.value, bookmarks: bookmarks.value, tags: tags.value }))
}

function replaceRows(state) {
  applying = true
  try {
    folders.value = state.folders
    bookmarks.value = state.bookmarks
    tags.value = state.tags
  } finally { applying = false }
}

function apply(state) {
  if (state.revision && state.revision === revision) return
  if (!base || base.updatedAt !== state.updatedAt) {
    replaceRows(state)
    base = { ...snapshot(), updatedAt: state.updatedAt }
  }
  visits.value = state.visits || {}
  lastView = state.lastView || '__all__'
  revision = state.revision
}

function put(rows, version) {
  const body = { ...rows, quickLinksMigrated: true, baseVersion: version || '' }
  return mediaJson(endpoint, { method: 'PUT', body, keepalive: new Blob([JSON.stringify(body)]).size < 60000 })
}

async function saveChanges() {
  let conflicts = 0
  status.value = '正在保存…'
  while (dirty) {
    const rows = snapshot()
    dirty = false
    try {
      const result = await put(rows, base.updatedAt)
      base = { ...rows, updatedAt: result.updatedAt }
      revision = ''
      error.value = ''
    } catch (cause) {
      dirty = true
      if (cause.status !== 409 || ++conflicts > 3) throw cause
      const remote = await mediaJson(endpoint, { cache: 'no-store' })
      replaceRows(mergeLinkChanges(base, snapshot(), remote))
      base = remote
    }
  }
  status.value = '已保存到链接库'
}

function flush() {
  clearTimeout(timer)
  if (!ready.value || !dirty || saving) return saving || Promise.resolve()
  saving = saveChanges().catch(cause => {
    error.value = '当前修改尚未保存，请重试。' + cause.message
    status.value = ''
    throw cause
  }).finally(() => { saving = null })
  saving.catch(() => {})
  return saving
}

watch([folders, bookmarks, tags], () => {
  if (applying || !ready.value) return
  dirty = true
  generation++
  clearTimeout(timer)
  status.value = '等待保存…'
  timer = setTimeout(flush, 450)
}, { deep: true, flush: 'sync' })

async function initialize() {
  let state = await mediaJson(endpoint, { cache: 'no-store' })
  let storage
  try { storage = window.localStorage } catch { /* Backend works without browser storage. */ }
  // Old bm-* keys mirrored successful server writes. Only seed a brand-new library.
  if (!state.quickLinksMigrated) {
    if (!state.updatedAt && !state.bookmarks.length && !state.folders.length && !state.tags.length) {
      for (const key of ['folders', 'bookmarks', 'tags']) {
        const raw = storage?.getItem('bm-' + key)
        if (!raw) continue
        const rows = JSON.parse(raw)
        if (!Array.isArray(rows)) throw new Error('旧链接数据格式异常')
        state[key] = rows
      }
      state.lastView = storage?.getItem('bm-last-view') || state.lastView
    }
    const migrated = migrateQuickLinks(state, storage?.getItem(QUICK_LINKS_KEY))
    try {
      await put({ folders: migrated.folders, tags: migrated.tags, bookmarks: migrated.bookmarks, lastView: migrated.lastView }, state.updatedAt)
    } catch (cause) {
      if (cause.status !== 409) throw cause
    }
    state = await mediaJson(endpoint, { cache: 'no-store' })
    if (!state.quickLinksMigrated) throw new Error('链接库已更新，请重试迁移')
  }
  apply(state)
  ready.value = true
  error.value = ''
  try {
    for (const key of ['bm-folders', 'bm-bookmarks', 'bm-tags', 'bm-last-view', QUICK_LINKS_KEY]) storage?.removeItem(key)
  } catch { /* Storage may be blocked. */ }
  return lastView
}

function load() {
  if (ready.value) return Promise.resolve(lastView)
  loading ??= initialize().catch(cause => {
    error.value = '无法加载或迁移链接库：' + cause.message
    throw cause
  }).finally(() => { loading = null })
  return loading
}

async function drainActivities() {
  while (activities.length) {
    const body = activities[0]
    try {
      if (body.id && !base.bookmarks.some(row => row.id === body.id) && (dirty || saving)) await flush()
      const state = await mediaJson(endpoint + '/activity', { method: 'PATCH', body, keepalive: true })
      activities.shift()
      visits.value = state.visits
      lastView = state.lastView
      activityError.value = ''
    } catch (cause) {
      if (cause.status === 404) { activities.shift(); continue }
      activityError.value = '浏览记录未同步。' + cause.message
      break
    }
  }
}

function sendActivities() {
  sending ??= drainActivities().finally(() => { sending = null })
  return sending
}

function activity(action, id = '') {
  generation++
  activities.push({ action, id })
  return sendActivities()
}

async function sync() {
  if (!ready.value || syncing || document.hidden) return
  syncing = true
  try {
    if (dirty && !saving) await flush()
    if (activities.length) await sendActivities()
    if (dirty || saving || activities.length) return
    const token = generation
    const state = await mediaJson(endpoint + '?revision=' + encodeURIComponent(revision || ''), { cache: 'no-store' })
    if (token === generation && !dirty && !saving) apply(state)
    if (!activities.length) activityError.value = ''
  } catch (cause) {
    activityError.value = '链接库同步失败。' + cause.message
  } finally { syncing = false }
}

export function useLinks() {
  return { folders, bookmarks, tags, visits, ready, error, activityError, status, load, flush, sync,
    visit: id => activity('visit', id), clearHistory: () => activity('clear'), setLastView: id => activity('view', id) }
}
