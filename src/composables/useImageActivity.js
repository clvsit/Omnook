import { computed, onBeforeUnmount, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/image/activity'
const legacyKey = 'trave-map:image-last-folder'

export function useImageActivity() {
  const activity = ref({ favorites: [], history: [], folder: null })
  const favoriteIds = computed(() => new Set(activity.value.favorites))
  const activityError = ref('')
  const pending = []
  let writing = false
  let reading = false
  let disposed = false
  let migrated = false
  let generation = 0

  function apply(data) {
    if (!data?.revision) throw new Error('请更新图片服务')
    if (activity.value.revision !== data.revision) {
      if (!Array.isArray(data.favorites) || !Array.isArray(data.history)) throw new Error('浏览记录格式异常')
      activity.value = data
    }
    activityError.value = ''
  }

  async function flush() {
    if (writing) return
    writing = true
    try {
      while (pending.length) {
        try {
          const state = await mediaJson(endpoint, { method: 'PUT', keepalive: true, body: pending[0] })
          if (!state?.revision) throw new Error('请更新图片服务')
          pending.shift()
          if (!pending.length) apply(state)
        } catch (error) {
          if (error.status === 404) { pending.shift(); continue }
          activityError.value = '图片收藏或浏览记录尚未同步。' + error.message
          break
        }
      }
    } finally {
      writing = false
    }
  }

  function changeActivity(action, id = '') {
    generation++
    const current = activity.value
    if (action === 'favorite') current.favorites.unshift(id)
    if (action === 'unfavorite') current.favorites = current.favorites.filter(key => key !== id)
    if (action === 'view') current.history = [id, ...current.history.filter(key => key !== id)].slice(0, 200)
    if (action === 'clear') current.history = []
    if (action === 'folder') current.folder = id
    current.revision = ''
    pending.push({ action, id })
    return flush()
  }

  async function refreshActivity() {
    if (disposed || reading || writing) return
    if (pending.length) return flush()
    reading = true
    const token = generation
    try {
      let saved
      if (!migrated) {
        try { saved = localStorage.getItem(legacyKey) } catch { /* Storage may be disabled. */ }
      }
      const data = saved
        ? await mediaJson(endpoint, { method: 'PUT', body: { action: 'importFolder', id: saved } })
        : await mediaJson(endpoint + '?revision=' + (activity.value.revision || ''), { cache: 'no-store' })
      if (token !== generation || disposed) return
      apply(data)
      if (saved) localStorage.removeItem(legacyKey)
      migrated = true
    } catch (error) {
      activityError.value = '图片记录同步失败。' + error.message
    } finally {
      reading = false
    }
  }

  const check = () => { if (!document.hidden) return refreshActivity() }
  const timer = window.setInterval(check, 10000)
  window.addEventListener('focus', check)
  document.addEventListener('visibilitychange', check)
  onBeforeUnmount(() => {
    disposed = true
    window.clearInterval(timer)
    window.removeEventListener('focus', check)
    document.removeEventListener('visibilitychange', check)
    flush()
  })
  return { activity, favoriteIds, activityError, refreshActivity, changeActivity }
}
