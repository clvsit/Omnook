/** Map a character offset onto a rendered block, independent of scroll height. */

export function locateAnchor(blocks, anchor) {
  if (!blocks.length) return null
  const safe = Math.max(0, Number(anchor) || 0)
  for (let index = 0; index < blocks.length; index += 1) {
    const block = blocks[index]
    const start = block.start
    const length = block.length
    if (safe < start + length || index === blocks.length - 1) {
      const fraction = length > 0 ? Math.min(1, Math.max(0, (safe - start) / length)) : 0
      return { index, fraction }
    }
  }
  return { index: blocks.length - 1, fraction: 1 }
}

export function anchorFromFraction(start, length, fraction) {
  const clamped = Math.min(1, Math.max(0, Number(fraction) || 0))
  return Math.round(start + clamped * Math.max(0, length))
}

export function readingRatio(anchor, total) {
  if (!total) return 0
  return Math.min(100, Math.max(0, (anchor / total) * 100))
}
