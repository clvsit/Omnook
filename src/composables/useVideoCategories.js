import { onBeforeUnmount, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/video/categories'
const legacyKey = 'myhome.video.categories.v1'

export function useVideoCategories() {
  const categories = ref([])
  const assignments = ref(new Map())
  const category = ref('')
  const revision = ref('')
  const syncError = ref('')
  let interval, reading = false, writing = false, disposed = false
  let generation = 0
  let migrated = false

  function apply(state) {
    if (!state?.revision) throw new Error('请更新并重启媒体服务')
    if (revision.value === state.revision) return
    categories.value = state.categories
    assignments.value = new Map(state.files)
    revision.value = state.revision
    if (category.value !== 'none' && !state.categories.some(c => c.id === category.value)) category.value = ''
  }

  async function changeCategories(change) {
    if (writing || !revision.value) throw new Error('分类正在同步，请稍后重试')
    writing = true
    generation++
    try {
      const state = await mediaJson(endpoint, { method: 'POST', body: { revision: revision.value, ...change } })
      apply(state)
      syncError.value = ''
      return state
    } catch (error) {
      if (error.status === 409) await refreshCategories(true)
      throw error
    } finally {
      writing = false
    }
  }

  async function migrate() {
    let raw
    try { raw = localStorage.getItem(legacyKey) } catch { return }
    if (raw) {
      const saved = JSON.parse(raw)
      if (!Array.isArray(saved?.categories) || !Array.isArray(saved.files)) throw new Error('旧分类格式异常，未迁移')
      await changeCategories({ action: 'import', categories: saved.categories, assignments: saved.files })
      localStorage.removeItem(legacyKey)
    }
    migrated = true
  }

  async function refreshCategories(force = false) {
    if (disposed || (writing && !force) || (!force && (reading || document.hidden))) return
    const token = ++generation
    reading = true
    try {
      const state = await mediaJson(endpoint + '?revision=' + revision.value, { cache: 'no-store' })
      if (disposed || token !== generation || (writing && !force)) return
      apply(state)
      syncError.value = ''
      if (!migrated && !writing) await migrate()
    } catch (error) {
      if (!disposed) syncError.value = '分类同步失败：' + error.message
    } finally {
      reading = false
    }
  }

  const refreshVisible = () => refreshCategories()
  function startSync() {
    if (disposed) return
    if (!interval) {
      interval = window.setInterval(refreshVisible, 10000)
      document.addEventListener('visibilitychange', refreshVisible)
      window.addEventListener('focus', refreshVisible)
    }
    refreshVisible()
  }
  onBeforeUnmount(() => {
    disposed = true
    window.clearInterval(interval)
    document.removeEventListener('visibilitychange', refreshVisible)
    window.removeEventListener('focus', refreshVisible)
  })
  return { categories, assignments, category, revision, syncError, changeCategories, refreshCategories, startSync }
}
