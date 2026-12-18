export function collectReaderPages(paragraphs, pageCount) {
  const pages = Array.from({ length: pageCount }, () => [])
  const byParagraph = new Map()
  for (const { paragraphId, fragments } of paragraphs) {
    const totalHeight = fragments.reduce((sum, fragment) => sum + fragment.height, 0)
    let height = 0
    const anchors = []
    for (const fragment of fragments) {
      const anchor = {
        paragraphId,
        page: fragment.page,
        fraction: height / totalHeight,
      }
      height += fragment.height
      pages[fragment.page].push(anchor)
      anchors.push(anchor)
    }
    byParagraph.set(paragraphId, anchors)
  }
  return { pages, byParagraph }
}

export function columnAt(viewport, left) {
  const bounds = viewport.getBoundingClientRect()
  return Math.max(0, Math.floor((left - bounds.left + viewport.scrollLeft + 0.5) / bounds.width))
}

export function measureReaderPages(viewport) {
  const width = viewport.getBoundingClientRect().width
  if (!width) return collectReaderPages([], 1)
  const left = viewport.getBoundingClientRect().left - viewport.scrollLeft
  let pageCount = Math.max(1, Math.round(viewport.scrollWidth / width))
  const paragraphs = Array.from(viewport.querySelectorAll('[data-paragraph-id]'), (element) => {
    const fragments = []
    for (const rect of element.getClientRects()) {
      if (!rect.height) continue
      const page = Math.max(0, Math.floor((rect.left - left + 0.5) / width))
      pageCount = Math.max(pageCount, page + 1)
      fragments.push({ page, height: rect.height })
    }
    return { paragraphId: element.dataset.paragraphId, fragments }
  })
  return collectReaderPages(paragraphs, pageCount)
}

export function pageForReadingPosition(layout, { paragraphId, fraction = 0, pageIndex = 0 }) {
  const anchors = layout.byParagraph.get(paragraphId)
  if (anchors?.length) {
    // The saved fraction is the start of the visible fragment when reading in pages.
    return anchors.findLast((item) => item.fraction <= fraction + Number.EPSILON)?.page ?? anchors[0].page
  }
  return Math.min(Math.max(0, pageIndex), layout.pages.length - 1)
}
