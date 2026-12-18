export const highlightColors = [
  { value: 'yellow', label: '明黄' },
  { value: 'green', label: '叶绿' },
  { value: 'blue', label: '海蓝' },
  { value: 'pink', label: '樱粉' },
]

export function paragraphSegments(paragraph) {
  const content = paragraph.content || ''
  const highlights = [...(paragraph.highlights || [])].sort((a, b) => a.start_offset - b.start_offset)
  const segments = []
  let cursor = 0
  for (const highlight of highlights) {
    const start = Math.max(cursor, Math.min(content.length, highlight.start_offset))
    const end = Math.max(start, Math.min(content.length, highlight.end_offset))
    if (start > cursor) segments.push({ text: content.slice(cursor, start), highlight: null })
    if (end > start) segments.push({ text: content.slice(start, end), highlight })
    cursor = Math.max(cursor, end)
  }
  if (cursor < content.length) segments.push({ text: content.slice(cursor), highlight: null })
  return segments.length ? segments : [{ text: content, highlight: null }]
}

export function selectionWithinParagraph(selection, container) {
  if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return null
  const range = selection.getRangeAt(0)
  const paragraphFor = (node) => (node.nodeType === 1 ? node : node.parentElement)?.closest('[data-paragraph-id]')
  const startNode = paragraphFor(range.startContainer)
  const endNode = paragraphFor(range.endContainer)
  if (!startNode || startNode !== endNode || !container?.contains(startNode)) return null
  const paragraphId = startNode.dataset.paragraphId
  const text = startNode.textContent || ''
  const pre = startNode.ownerDocument.createRange()
  pre.selectNodeContents(startNode)
  pre.setEnd(range.startContainer, range.startOffset)
  const startOffset = pre.toString().length
  const selectedText = range.toString()
  return {
    paragraphId,
    startOffset,
    endOffset: startOffset + selectedText.length,
    selectedText,
    paragraphText: text,
  }
}

export function textRangeAtOffset(element, offset) {
  const document = element.ownerDocument
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (offset < node.length) {
      const range = document.createRange()
      range.setStart(node, offset)
      range.setEnd(node, offset + 1)
      return range
    }
    offset -= node.length
  }
  return null
}

export function selectionToolbarPosition(rect, viewport, toolbar) {
  const gap = 8
  const left = (rect.left + rect.right - toolbar.width) / 2
  const above = rect.top - gap - toolbar.height
  const below = rect.bottom + gap
  const top = above >= viewport.top + gap ? above : below
  return {
    left: Math.max(viewport.left + gap, Math.min(left, viewport.right - toolbar.width - gap)),
    top: Math.max(viewport.top + gap, Math.min(top, viewport.bottom - toolbar.height - gap)),
  }
}
