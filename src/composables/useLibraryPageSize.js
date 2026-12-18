import { ref, watch } from 'vue'

export const pageSizes = [12, 24, 36, 48, 60]

export function useLibraryPageSize(library) {
  const key = 'myhome.' + library + '.pageSize'
  const size = ref(24)
  try {
    const saved = Number(localStorage.getItem(key))
    if (pageSizes.includes(saved)) size.value = saved
  } catch {
    // Local storage can be disabled.
  }

  watch(size, value => {
    if (!pageSizes.includes(value)) return
    try {
      localStorage.setItem(key, String(value))
    } catch {
      // Keep the selection usable for this visit.
    }
  }, { flush: 'sync' })
  return size
}
