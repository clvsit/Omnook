const MIN_CARD = 108
const GAP = 8

export function bookmarkColumns(width, size = 'comfortable') {
  const base = width < 560 ? 2 : width < 768 ? 3 : width < 1024 ? 4 : width < 1280 ? 5 : 6
  const delta = size === 'compact' ? 2 : size === 'large' ? -2 : 0
  const wanted = Math.max(1, base + delta)
  const widest = Math.max(1, Math.floor((Math.max(0, width) + GAP) / (MIN_CARD + GAP)))
  return Math.min(wanted, widest)
}

// Keep the original row-major order so drag indices match the filtered list.
export function layoutBookmarks(items, columns, estimate, heights = new Map(), gap = 8) {
  const result = Array.from({ length: columns }, () => ({ items: [], height: 0 }))
  items.forEach((bm, origIdx) => {
    const column = result[origIdx % columns]
    const height = heights.get(bm.id) ?? estimate
    column.items.push({ bm, origIdx, top: column.height, height })
    column.height += height + gap
  })
  return result
}

export function windowItems(items, top, bottom, pinnedIndex = null) {
  let low = 0, high = items.length
  while (low < high) {
    const mid = (low + high) >>> 1
    if (items[mid].top + items[mid].height < top) low = mid + 1
    else high = mid
  }
  const result = []
  for (let i = low; i < items.length && items[i].top <= bottom; i++) result.push(items[i])
  if (pinnedIndex !== null && !result.some(item => item.origIdx === pinnedIndex)) {
    const pinned = items.find(item => item.origIdx === pinnedIndex)
    if (pinned) result.push(pinned)
  }
  return result
}

export function viewportBatch(height, columns, cardHeight) {
  return Math.max(columns * 2, Math.ceil(height / (cardHeight + 8)) * columns)
}
