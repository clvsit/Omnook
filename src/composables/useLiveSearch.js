import { onBeforeUnmount, ref, watch } from 'vue'
import { createLatestRequest } from './latestRequest.js'

export function useLiveSearch(query, search, { delay = 220, enabled = ref(true), beforeSearch = () => {} } = {}) {
  const data = ref(null), loading = ref(false), error = ref('')
  const requests = createLatestRequest()
  let timer
  function clear() {
    clearTimeout(timer)
    requests.cancel()
    data.value = null
    loading.value = false
    error.value = ''
  }
  async function runSearch() {
    clear()
    if (!enabled.value) return
    const text = query.value.trim()
    beforeSearch(text)
    if (!text) return
    const request = requests.start()
    loading.value = true
    try {
      const result = await search(text, request.signal)
      if (request.isCurrent()) data.value = result
    } catch (err) {
      if (request.isCurrent() && err.name !== 'AbortError') error.value = err.message || '搜索失败'
    } finally {
      if (request.isCurrent()) loading.value = false
    }
  }
  watch([query, enabled], () => {
    clear()
    if (enabled.value && !query.value.trim()) beforeSearch('')
    if (enabled.value && query.value.trim()) {
      loading.value = true
      timer = setTimeout(runSearch, delay)
    }
  }, { flush: 'sync' })
  onBeforeUnmount(clear)
  return { data, loading, error, runSearch }
}
