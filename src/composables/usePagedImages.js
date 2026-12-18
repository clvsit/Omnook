import { onBeforeUnmount, ref } from 'vue'
import { createLatestRequest } from './latestRequest.js'

export function usePagedImages(fetchPage, pageSize = 120) {
  const images = ref([]), total = ref(0), hasMore = ref(false)
  const loading = ref(false), loadingMore = ref(false), error = ref('')
  const requests = createLatestRequest()
  let pending = null, generation = 0, disposed = false
  function cancel() {
    generation++
    requests.cancel()
    pending = null
    loading.value = loadingMore.value = false
  }
  function loadImages(append = false) {
    if (disposed) return Promise.resolve(false)
    if (append && pending) return pending
    if (append && !hasMore.value) return Promise.resolve(false)
    if (!append) { cancel(); images.value = []; total.value = 0; hasMore.value = false }
    const current = generation
    const request = requests.start()
    const offset = append ? images.value.length : 0
    if (append) loadingMore.value = true
    else loading.value = true
    error.value = ''
    pending = (async () => {
      try {
        const data = await fetchPage(offset, pageSize, request.signal)
        if (!request.isCurrent() || disposed) return false
        const known = new Set(append ? images.value.map(item => item.id) : [])
        images.value = [...(append ? images.value : []), ...(data.images || []).filter(item => !known.has(item.id))]
        total.value = data.total || 0
        hasMore.value = Boolean(data.hasMore) && (data.images || []).length > 0
        return true
      } catch (err) {
        if (request.isCurrent() && err.name !== 'AbortError') error.value = err.message || '加载图片失败'
        return false
      } finally {
        if (current === generation && request.isCurrent()) {
          loading.value = loadingMore.value = false
          pending = null
        }
      }
    })()
    return pending
  }
  async function loadAll() {
    const current = generation
    while (hasMore.value && current === generation && !disposed) {
      if (!await loadImages(true)) return false
    }
    return current === generation && !disposed
  }
  function remove(ids) {
    cancel()
    const removed = new Set(ids)
    const count = images.value.filter(item => removed.has(item.id)).length
    images.value = images.value.filter(item => !removed.has(item.id))
    total.value = Math.max(0, total.value - count)
    hasMore.value = images.value.length < total.value
  }
  onBeforeUnmount(() => { disposed = true; cancel() })
  return { images, total, hasMore, loading, loadingMore, error, loadImages, loadAll, cancel, remove }
}
