export function buildRows(items, keyOf, columns, estimate, heights, gap = 0) {
  const rows = []
  let top = 0
  for (let index = 0; index < items.length; index += columns) {
    const cells = items.slice(index, index + columns).map((item, offset) => ({ item, index: index + offset, key: keyOf(item) }))
    const height = Math.max(...cells.map(cell => heights.get(cell.key) ?? estimate))
    rows.push({ top, height, cells })
    top += height + gap
  }
  return { rows, height: Math.max(0, top - gap) }
}

export function visibleRows(rows, top, bottom) {
  let lo = 0, hi = rows.length
  while (lo < hi) {
    const mid = (lo + hi) >>> 1
    if (rows[mid].top + rows[mid].height < top) lo = mid + 1
    else hi = mid
  }
  let end = lo
  while (end < rows.length && rows[end].top <= bottom) end++
  return rows.slice(lo, end)
}
