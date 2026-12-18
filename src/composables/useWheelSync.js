import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { mediaJson } from '../api/client.js'
import { snapshot, validOptions, wheelId, useChoiceWheelGroups } from './useChoiceWheelGroups.js'

const endpoint = '/api/tools/choice-wheel'
const legacyKey = 'myhome:choice-wheel:v1'
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)

export function useWheelSync(model, busy) {
  const { groups, options, presetId, selectedGroupId, groupName, activeGroup } = model
  const favorite = ref(false)
  const stars = ref([])
  const history = ref([])
  const uses = ref(0)
  const storageMessage = ref('')
  const initializing = ref(true)
  const queue = []
  let revision = '', timer, interval, writing, reading = false, disposed = false
  let applying = false, dirty = false, migrated = false, generation = 0
  let previousGroups = []

  function currentDraft() {
    return { presetId: presetId.value, selectedGroupId: selectedGroupId.value, options: snapshot(options.value) }
  }

  function apply(state) {
    if (!state?.revision) throw new Error('请更新工具台服务')
    if (state.revision === revision) return
    favorite.value = state.favorite
    stars.value = state.stars
    history.value = state.history
    uses.value = state.uses
    if (dirty || busy.value || queue.length) return
    const editingName = groupName.value !== (activeGroup.value?.name || '')
    const updateDraft = state.draft && !same(currentDraft(), state.draft)
    if (editingName && updateDraft) return
    applying = true
    try {
      if (updateDraft) model.restore({ ...state.draft, groups: state.groups })
      else if (!same(groups.value, state.groups)) {
        groups.value = state.groups
        if (!activeGroup.value) selectedGroupId.value = ''
        if (!editingName) groupName.value = activeGroup.value?.name || ''
      }
      previousGroups = structuredClone(state.groups)
      revision = state.revision
    } finally { applying = false }
  }

  function capture() {
    window.clearTimeout(timer)
    if (!dirty || !validOptions(options.value)) return
    const rows = JSON.parse(JSON.stringify(groups.value))
    const changes = rows.filter(row => !same(row, previousGroups.find(item => item.id === row.id)))
    const removed = previousGroups.filter(row => !rows.some(item => item.id === row.id)).map(row => row.id)
    queue.push({ draft: currentDraft(), groups: changes, removed })
    previousGroups = rows
    dirty = false
  }

  function patch(body) {
    return mediaJson(endpoint, { method: 'PATCH', body, keepalive: JSON.stringify(body).length < 15000 })
  }

  async function drain() {
    while (queue.length) {
      try {
        const state = await patch(queue[0])
        queue.shift()
        apply(state)
        if (migrated) storageMessage.value = ''
      } catch (error) {
        if (error.status === 409 || error.status === 422) {
          queue.shift()
          revision = ''
          model.groupMessage.value = '保存失败：' + error.message
          continue
        }
        storageMessage.value = '未能同步，将自动重试。' + error.message
        return
      }
    }
  }

  function flush() {
    capture()
    if (queue.length && !writing) writing = drain().finally(() => { writing = null })
    return writing
  }

  function commit(body) {
    generation++
    capture()
    queue.push(body)
    return flush()
  }

  watch([options, presetId, groups, selectedGroupId], () => {
    if (applying) return
    dirty = true
    generation++
    window.clearTimeout(timer)
    timer = window.setTimeout(flush, 450)
  }, { deep: true, flush: 'sync' })

  async function migrate() {
    let raw
    try { raw = localStorage.getItem(legacyKey) } catch { migrated = true; return }
    if (raw) {
      const saved = JSON.parse(raw)
      const legacy = useChoiceWheelGroups([])
      legacy.restore(saved)
      if (!validOptions(saved?.options) && !legacy.groups.value.length) throw new Error('旧转盘数据格式异常')
      const draft = validOptions(saved?.options) ? {
        options: snapshot(saved.options), selectedGroupId: legacy.selectedGroupId.value, presetId: legacy.presetId.value,
      } : null
      const state = await patch({ legacy: true, draft, groups: legacy.groups.value })
      if (!state?.revision) throw new Error('迁移未完成')
      localStorage.removeItem(legacyKey)
    }
    migrated = true
  }

  async function sync() {
    if (disposed || reading || document.hidden) return
    reading = true
    try {
      if (!migrated) {
        try { await migrate() }
        catch (error) { storageMessage.value = '旧数据未迁移，将自动重试。' + error.message }
      }
      await flush()
      if (queue.length || disposed || busy.value) return
      const token = generation
      const state = await mediaJson(endpoint + '?revision=' + revision, { cache: 'no-store' })
      if (token === generation && !disposed) {
        apply(state)
        if (migrated) storageMessage.value = ''
      }
    } catch (error) {
      storageMessage.value = '同步失败，将自动重试。' + error.message
    } finally {
      initializing.value = false
      reading = false
    }
  }

  function visibility() {
    if (document.hidden) flush()
    else sync()
  }
  onMounted(() => {
    sync()
    interval = window.setInterval(sync, 10000)
    window.addEventListener('focus', sync)
    window.addEventListener('pagehide', flush)
    document.addEventListener('visibilitychange', visibility)
  })
  onBeforeUnmount(() => {
    disposed = true
    window.clearInterval(interval)
    window.removeEventListener('focus', sync)
    window.removeEventListener('pagehide', flush)
    document.removeEventListener('visibilitychange', visibility)
    flush()
  })
  return { favorite, stars, history, uses, initializing, storageMessage, sync, flush,
    toggleFavorite: () => commit({ favorite: !favorite.value }),
    toggleStar: id => commit({ stars: { [id]: !stars.value.includes(id) } }),
    recordSpin: (label, source) => commit({ spin: { id: wheelId(), label, source } }),
    clearHistory: () => commit({ clear: true }) }
}
