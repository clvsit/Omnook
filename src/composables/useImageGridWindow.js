import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'

export function gridWindow(count, width, height, top, minWidth, mobile) {
  const columns = mobile ? 2 : Math.max(1, Math.floor((width + 12) / (minWidth + 12)))
  const cellWidth = Math.max(1, (width - (columns - 1) * 12) / columns)
  const rowHeight = (cellWidth - 2) * .75 + 84 + 12
  const rows = Math.ceil(count / columns)
  const first = Math.max(0, Math.floor(top / rowHeight) - 2)
  const end = Math.min(rows, Math.ceil((top + height) / rowHeight) + 2)
  return { columns, cellWidth, rowHeight, start: Math.min(count, first * columns), end: Math.min(count, end * columns), height: rows * rowHeight }
}

export function useImageGridWindow(images, gridSize) {
  const galleryEl = ref(null), gridEl = ref(null)
  const width = ref(800), height = ref(800), top = ref(0)
  let frame = 0, observer, disposed = false
  const ratios = ref(new Map())
  const metrics = computed(() => masonryLayout(images.value, width.value,
    { compact: 155, comfortable: 220, large: 310 }[gridSize.value], ratios.value))
  const windowImages = computed(() => metrics.value.items
    .filter(item => item.top + item.height >= top.value - 600 && item.top <= top.value + height.value + 600)
    .map(item => ({ image: item.image, style: { position: 'absolute', left: item.left + 'px',
      top: item.top + 'px', width: item.width + 'px', '--thumb-ratio': item.ratio } })))
  function onImageLoad(image, event) {
    const { naturalWidth, naturalHeight } = event.target
    const key = `${image.id}:${image.imageVersion || ''}`
    if (!naturalWidth || !naturalHeight || ratios.value.has(key)) return
    ratios.value.set(key, naturalWidth / naturalHeight)
  }
  function scheduleGrid() {
    if (frame || disposed) return
    frame = requestAnimationFrame(() => {
      frame = 0
      if (!galleryEl.value || !gridEl.value) return
      width.value = gridEl.value.clientWidth
      height.value = galleryEl.value.clientHeight
      top.value = Math.max(0, galleryEl.value.getBoundingClientRect().top - gridEl.value.getBoundingClientRect().top)
    })
  }
  watch([galleryEl, gridEl], () => {
    observer?.disconnect()
    observer = new ResizeObserver(scheduleGrid)
    if (galleryEl.value) observer.observe(galleryEl.value)
    if (gridEl.value) observer.observe(gridEl.value)
    scheduleGrid()
  }, { flush: 'post' })
  watch([images, gridSize, metrics], () => nextTick(scheduleGrid))
  function resetGrid() { if (galleryEl.value) galleryEl.value.scrollTop = 0; top.value = 0; scheduleGrid() }
  onBeforeUnmount(() => { disposed = true; cancelAnimationFrame(frame); observer?.disconnect() })
  return { galleryEl, gridEl, metrics, windowImages, scheduleGrid, resetGrid, onImageLoad }
}

// Keep positions independent of the viewport so offscreen photos can be unmounted.
export function masonryLayout(images, width, minWidth = 220, ratios = new Map()) {
  const gap = 16
  const columns = Math.max(1, Math.floor((width + gap) / (minWidth + gap)))
  const cellWidth = Math.max(1, (width - (columns - 1) * gap) / columns)
  const bottoms = Array(columns).fill(0)
  const items = images.map(image => {
    const column = bottoms.indexOf(Math.min(...bottoms))
    const measured = ratios.get(`${image.id}:${image.imageVersion || ''}`) || 4 / 3
    const ratio = Math.max(.6, Math.min(2, measured))
    const height = cellWidth / ratio + 54
    const item = { image, left: column * (cellWidth + gap), top: bottoms[column], width: cellWidth, height, ratio }
    bottoms[column] += height + gap
    return item
  })
  return { items, columns, height: Math.max(0, Math.max(...bottoms) - gap) }
}
