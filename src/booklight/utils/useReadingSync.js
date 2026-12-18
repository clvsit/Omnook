import { onMounted, onBeforeUnmount } from 'vue'

export function useReadingSync(refresh, immediate = false) {
  let timer, busy = false
  async function check() {
    if (busy || document.hidden) return
    busy = true
    try {
      await refresh()
    } catch {
      // Keep the current view usable. A failed background check retries on the next tick.
    } finally {
      busy = false
    }
  }
  onMounted(() => {
    if (immediate) check()
    timer = window.setInterval(check, 10000)
    document.addEventListener('visibilitychange', check)
    window.addEventListener('focus', check)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', check)
    window.removeEventListener('focus', check)
  })
  return check
}
