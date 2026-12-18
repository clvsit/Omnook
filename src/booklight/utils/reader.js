export function defaultReaderSettings() {
  return {
    font_size: 20,
    line_height: 1.9,
    page_width: 760,
    font_family: 'serif',
    reading_mode: 'scroll',
    speech_rate: 1,
  }
}

export function isTypingTarget(target) {
  const tag = target?.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || target?.isContentEditable
}

export function highlightExcerpt(excerpt, query) {
  if (!query) return [{ text: excerpt, match: false }]
  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const parts = String(excerpt).split(new RegExp(`(${escaped})`, 'ig'))
  return parts.filter(Boolean).map((text) => ({ text, match: text.toLowerCase() === query.toLowerCase() }))
}

export function resolveReadingStart(chapters, saved, query) {
  const requested = chapters.find((item) => item.id === query.chapter)
  const previous = chapters.find((item) => item.id === saved?.chapter_id)
  const chapterId = requested?.id || previous?.id || chapters[0]?.id
  const position = chapterId === previous?.id ? saved : null
  const explicitParagraph = requested && typeof query.paragraph === 'string' ? query.paragraph : null
  return {
    chapterId,
    paragraphId: explicitParagraph || position?.paragraph_id || null,
    fraction: explicitParagraph ? 0 : position?.locator?.paragraph_fraction || 0,
    pageIndex: position?.locator?.page_index || 0,
    scrollOffset: position?.scroll_offset || 0,
    center: Boolean(explicitParagraph),
    ...(explicitParagraph && typeof query.quote === 'string' ? { quote: query.quote.slice(0, 240), highlight: true } : {}),
  }
}

export function groupSearchResults(items) {
  const groups = new Map()
  for (const item of items) {
    if (!groups.has(item.chapter_id)) {
      groups.set(item.chapter_id, { id: item.chapter_id, title: item.chapter_title, items: [] })
    }
    groups.get(item.chapter_id).items.push(item)
  }
  return [...groups.values()]
}
