import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/comics/reading'
const prefix = 'myhome:comic-progress:'

export function useComicReading() {
  const favorites = ref([])
  const favoriteIds = computed(() => new Set(favorites.value))
  const positions = ref({})
  const syncError = ref('')
  const pending = new Map()
  let revision = ''
  let generation = 0
  let saving, refreshing, interval, timer
  let migrated = false
  let disposed = false

  function apply(state) {
    if (!state?.revision) throw new Error('请更新漫画服务')
    if (state.revision === revision) return
    if (!state.positions || !Array.isArray(state.favorites)) throw new Error('漫画阅读记录格式异常')
    positions.value = state.positions
    favorites.value = state.favorites
    revision = state.revision
  }

  async function migrate() {
    let keys
    try { keys = Object.keys(window.localStorage).filter(key => key.startsWith(prefix)) }
    catch { migrated = true; return }
    if (keys.length) {
      const legacy = Object.fromEntries(keys.map(key =>
        [key.slice(prefix.length), JSON.parse(window.localStorage.getItem(key))]))
      const state = await mediaJson(endpoint, { method: 'PUT', body: { legacy: true, positions: legacy } })
      if (!state?.revision || !state.positions) throw new Error('旧进度未迁移')
      keys.forEach(key => {
        if (state.positions[key.slice(prefix.length)]) window.localStorage.removeItem(key)
      })
    }
    migrated = true
  }

  async function drain() {
    while (pending.size) {
      const [id, change] = pending.entries().next().value
      pending.delete(id)
      const body = {}
      if (change.favorite !== undefined) body.favorites = { [id]: change.favorite }
      if (change.point) body.positions = { [id]: change.point }
      try {
        const state = await mediaJson(endpoint, { method: 'PUT', keepalive: true, body })
        if (!state?.revision) throw new Error('请更新漫画服务')
        if (!pending.size) apply(state)
        if (migrated) syncError.value = ''
      } catch (error) {
        if (error.status !== 404) pending.set(id, { ...change, ...pending.get(id) })
        syncError.value = '漫画记录未同步。' + error.message
        break
      }
    }
  }

  function flush() {
    window.clearTimeout(timer)
    if (saving) return saving
    if (pending.size) saving = drain().finally(() => { saving = null })
    return saving
  }

  function queue(id, change, delay) {
    generation++
    revision = ''
    pending.set(id, { ...pending.get(id), ...change })
    window.clearTimeout(timer)
    if (delay) timer = window.setTimeout(flush, 450)
    else flush()
  }

  function toggleFavorite(id) {
    const favorite = !favoriteIds.value.has(id)
    favorites.value = favorite ? [...favorites.value, id] : favorites.value.filter(key => key !== id)
    queue(id, { favorite })
  }

  function savePosition(id, point, delay = false) {
    positions.value[id] = { ...point, readAt: new Date().toISOString() }
    queue(id, { point }, delay)
  }

  async function read() {
    await flush()
    if (pending.size || disposed) return
    const token = generation
    try {
      if (!migrated) {
        try { await migrate() }
        catch (error) { syncError.value = '旧漫画进度迁移失败。' + error.message }
      }
      const state = await mediaJson(endpoint + '?revision=' + revision, { cache: 'no-store' })
      if (token !== generation || disposed) return
      apply(state)
      if (migrated) syncError.value = ''
    } catch (error) {
      syncError.value = '漫画记录同步失败。' + error.message
    }
  }

  function refresh() {
    refreshing ??= read().finally(() => { refreshing = null })
    return refreshing
  }

  function visibility() {
    if (document.hidden) flush()
    else refresh()
  }
  onMounted(() => {
    interval = window.setInterval(visibility, 10000)
    window.addEventListener('focus', refresh)
    window.addEventListener('pagehide', flush)
    document.addEventListener('visibilitychange', visibility)
  })
  onBeforeUnmount(() => {
    disposed = true
    window.clearInterval(interval)
    window.removeEventListener('focus', refresh)
    window.removeEventListener('pagehide', flush)
    document.removeEventListener('visibilitychange', visibility)
    flush()
  })
  return { positions, favoriteIds, toggleFavorite, savePosition, syncError, refresh, flush }
}
