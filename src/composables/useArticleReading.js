import { ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/articles/library/reading'
const keys = ['trave-map:article-progress', 'trave-map:article-favorites', 'trave-map:article-recent', 'trave-map:last-article']
const normalize = path => path.replace(/^\/src\/assets\/articles\//, '')

function legacyChange() {
  let raw
  try { raw = keys.map(key => localStorage.getItem(key)) } catch { return }
  if (!raw.some(Boolean)) return
  const [points, favorites, recent, last] = raw
  const progress = Object.fromEntries(Object.entries(JSON.parse(points || '{}')).map(([path, value]) => {
    const point = typeof value === 'number' ? { position: value, furthest: value } : value
    const position = point.position ?? point.progress ?? 0
    return [normalize(path), { ...point, position, furthest: point.furthest ?? position }]
  }))
  return {
    legacy: true, progress,
    favorites: Object.fromEntries(JSON.parse(favorites || '[]').map(path => [normalize(path), true])),
    recent: [last, ...JSON.parse(recent || '[]')].filter(Boolean).map(normalize),
  }
}

function combine(before, after) {
  return {
    favorites: { ...before.favorites, ...after.favorites },
    progress: { ...before.progress, ...after.progress },
    recent: [...new Set([...(after.recent || []), ...(before.recent || [])])].slice(0, 100),
    finished: [...new Set([...(before.finished || []), ...(after.finished || [])])],
  }
}

export function useArticleReading() {
  const progressByPath = ref({})
  const favorites = ref([])
  const recentPaths = ref([])
  const syncError = ref('')
  let pending, writing, interval, timer
  let revision = ''
  let generation = 0
  let reading = false
  let migrated = false
  let disposed = false

  function apply(state) {
    if (!state?.revision) throw new Error('请更新文章服务')
    if (state.revision === revision) return
    if (!Array.isArray(state.favorites) || !state.progress || !Array.isArray(state.recent)) throw new Error('阅读记录格式不正确')
    progressByPath.value = state.progress
    favorites.value = state.favorites
    recentPaths.value = state.recent
    revision = state.revision
  }

  async function saveProgress() {
    window.clearTimeout(timer)
    if (!pending || writing) return
    const body = pending
    pending = null
    generation++
    writing = mediaJson(endpoint, {
      method: 'PUT', body, keepalive: new Blob([JSON.stringify(body)]).size < 60000,
    })
    let success = false
    try {
      const state = await writing
      if (!state?.revision) throw new Error('请更新文章服务')
      if (!pending && !disposed) apply(state)
      success = true
      syncError.value = ''
    } catch (error) {
      pending = combine(body, pending || {})
      syncError.value = '阅读记录尚未同步。' + error.message
    } finally {
      writing = null
      if (success && pending) saveProgress()
    }
  }

  function queueReading(change, delay = 0) {
    pending = combine(pending || {}, change)
    revision = ''
    generation++
    window.clearTimeout(timer)
    if (delay) timer = window.setTimeout(saveProgress, delay)
    else saveProgress()
  }

  async function refreshReading() {
    if (disposed || reading || writing) return
    if (pending) {
      await saveProgress()
      if (pending || writing) return
    }
    reading = true
    const token = generation
    try {
      const body = !migrated && legacyChange()
      const state = body
        ? await mediaJson(endpoint, { method: 'PUT', body })
        : await mediaJson(endpoint + '?revision=' + revision, { cache: 'no-store' })
      if (disposed || token !== generation) return
      apply(state)
      if (body) keys.forEach(key => localStorage.removeItem(key))
      migrated = true
      syncError.value = ''
    } catch (error) {
      syncError.value = '阅读记录同步失败。' + error.message
    } finally {
      reading = false
    }
  }

  function visibilityChanged() {
    if (document.hidden) saveProgress()
    else refreshReading()
  }

  async function startReadingSync() {
    await refreshReading()
    if (disposed) return
    interval = window.setInterval(visibilityChanged, 10000)
    document.addEventListener('visibilitychange', visibilityChanged)
    window.addEventListener('focus', refreshReading)
    window.addEventListener('pagehide', saveProgress)
  }

  function stopReadingSync() {
    disposed = true
    window.clearInterval(interval)
    document.removeEventListener('visibilitychange', visibilityChanged)
    window.removeEventListener('focus', refreshReading)
    window.removeEventListener('pagehide', saveProgress)
    saveProgress()
  }

  return { progressByPath, favorites, recentPaths, syncError, refreshReading,
    queueReading, saveProgress, startReadingSync, stopReadingSync }
}
