import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { bookmarkColumns, layoutBookmarks, viewportBatch, windowItems } from './bookmarkLayout.js'

export function useBookmarkWindow(bookmarks, thumbType, gridSize = ref('comfortable')) {
  const scrollContainer = ref(null)
  const width = ref(1000), height = ref(800), scrollTop = ref(0)
  const visibleCount = ref(12)
  const pinnedIndex = ref(null)
  const heights = new Map()
  const measurements = ref(0)
  let frame = 0, disposed = false, viewportObserver, cardObserver
  const colCount = computed(() => bookmarkColumns(width.value, gridSize.value))
  const estimate = computed(() => {
    const cardWidth = Math.max(1, (width.value - (colCount.value - 1) * 8) / colCount.value - 2)
    return 58 + (thumbType.value === 'none' ? 0 : cardWidth * (thumbType.value === 'portrait' ? 4 / 3 : 9 / 16))
  })
  const batchSize = computed(() => viewportBatch(height.value, colCount.value, estimate.value))
  const layout = computed(() => {
    measurements.value
    return layoutBookmarks(bookmarks.value.slice(0, visibleCount.value), colCount.value, estimate.value, heights)
  })
  const totalHeight = computed(() => Math.max(0, ...layout.value.map(col => col.height)))
  const overscan = computed(() => Math.max(400, height.value * .75))
  const masonryColumns = computed(() => layout.value.map(col => windowItems(col.items,
    Math.max(0, scrollTop.value - overscan.value), scrollTop.value + height.value + overscan.value, pinnedIndex.value)))

  // One frame handles scroll, resize, measurements and data updates together.
  function schedule() {
    if (frame || disposed) return
    frame = requestAnimationFrame(() => {
      frame = 0
      const el = scrollContainer.value
      if (!el) return
      scrollTop.value = el.scrollTop
      const target = scrollTop.value + height.value + overscan.value
      if (totalHeight.value <= target && visibleCount.value < bookmarks.value.length) {
        visibleCount.value = Math.min(bookmarks.value.length, visibleCount.value + batchSize.value)
        nextTick(schedule)
      }
    })
  }

  function resetPagination() {
    heights.clear()
    measurements.value++
    visibleCount.value = batchSize.value
    scrollTop.value = 0
    if (scrollContainer.value) scrollContainer.value.scrollTop = 0
    schedule()
  }

  const vMeasureCard = {
    mounted(el, binding) {
      el.__bookmarkId = binding.value
      if (!cardObserver) cardObserver = new ResizeObserver(entries => {
        let changed = false
        for (const { target } of entries) {
          const size = target.getBoundingClientRect().height
          if (size > 0 && Math.abs((heights.get(target.__bookmarkId) ?? estimate.value) - size) > .5) {
            heights.set(target.__bookmarkId, size)
            changed = true
          }
        }
        if (changed) { measurements.value++; schedule() }
      })
      cardObserver.observe(el)
    },
    unmounted(el) { cardObserver?.unobserve(el) },
  }

  watch(scrollContainer, el => {
    viewportObserver?.disconnect()
    if (!el) return
    viewportObserver = new ResizeObserver(() => {
      const styles = getComputedStyle(el)
      const nextWidth = el.clientWidth - parseFloat(styles.paddingLeft) - parseFloat(styles.paddingRight)
      if (Math.abs(width.value - nextWidth) > .5) {
        heights.clear()
        measurements.value++
        width.value = nextWidth
      }
      height.value = el.clientHeight
      schedule()
    })
    viewportObserver.observe(el)
    schedule()
  }, { flush: 'post' })
  watch([thumbType, gridSize], resetPagination)
  watch(bookmarks, () => {
    visibleCount.value = Math.min(Math.max(batchSize.value, visibleCount.value), bookmarks.value.length)
    schedule()
  })
  onUnmounted(() => {
    disposed = true
    cancelAnimationFrame(frame)
    viewportObserver?.disconnect()
    cardObserver?.disconnect()
  })
  return { scrollContainer, masonryColumns, layout, schedule, resetPagination, vMeasureCard, pinnedIndex }
}
