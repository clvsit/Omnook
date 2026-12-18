import { onMounted, onBeforeUnmount, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/prompts/activity'

export function usePromptActivity() {
  const activities = ref({})
  const activityError = ref('')
  const pendingFavorites = ref(new Set())
  const queue = []
  let version = '', generation = 0, timer, saving, reading = false, disposed = false

  function apply(state) {
    if (!state?.revision) throw new Error('请更新 Prompt 服务')
    if (state.revision !== version) {
      if (!state.activities) throw new Error('使用记录格式异常')
      activities.value = state.activities
      version = state.revision
    }
    activityError.value = ''
  }

  async function drain() {
    while (queue.length) {
      const body = queue[0]
      try {
        apply(await mediaJson(endpoint, { method: 'POST', body, keepalive: true }))
      } catch (error) {
        if (error.status === 404 || error.status === 400) {
          activityError.value = error.message
        } else {
          activityError.value = '收藏或使用记录未同步，将自动重试。' + error.message
          break
        }
      }
      queue.shift()
      if (body.action.endsWith('favorite')) pendingFavorites.value.delete(body.promptId)
    }
  }

  function flush() {
    saving ??= drain().finally(() => { saving = null })
    return saving
  }

  function submit(body) {
    generation++
    queue.push(body)
    return flush()
  }

  function toggleFavorite(promptId) {
    if (pendingFavorites.value.has(promptId)) return
    pendingFavorites.value.add(promptId)
    return submit({ action: activities.value[promptId]?.favorite ? 'unfavorite' : 'favorite', promptId })
  }

  function recordUse(promptId, variantId) {
    const eventId = crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
    return submit({ action: 'use', promptId, variantId, eventId })
  }

  async function syncActivity() {
    if (disposed || reading || saving || document.hidden) return
    if (queue.length) return flush()
    const token = generation
    reading = true
    try {
      const state = await mediaJson(endpoint + '?revision=' + version, { cache: 'no-store' })
      if (!disposed && token === generation) apply(state)
    } catch (error) {
      if (token === generation) activityError.value = '使用记录同步失败。' + error.message
    } finally { reading = false }
  }

  onMounted(() => {
    syncActivity()
    timer = window.setInterval(syncActivity, 10000)
    window.addEventListener('focus', syncActivity)
    document.addEventListener('visibilitychange', syncActivity)
  })
  onBeforeUnmount(() => {
    disposed = true
    window.clearInterval(timer)
    window.removeEventListener('focus', syncActivity)
    document.removeEventListener('visibilitychange', syncActivity)
    if (queue.length) flush()
  })

  return { activities, activityError, pendingFavorites, syncActivity, toggleFavorite, recordUse,
    clearUsage: () => submit({ action: 'clear' }) }
}
