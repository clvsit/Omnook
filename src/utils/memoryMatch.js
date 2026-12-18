export const MEMORY_LEVELS = [
  { id: 'easy', label: '简单', pairs: 6, seconds: 120, previewSeconds: 6, columns: 4 },
  { id: 'normal', label: '中等', pairs: 10, seconds: 180, previewSeconds: 5, columns: 5 },
  { id: 'hard', label: '困难', pairs: 15, seconds: 240, previewSeconds: 4, columns: 6 },
]

export function sampleMemoryOffsets(total, count, random = Math.random) {
  if (!Number.isInteger(total) || !Number.isInteger(count) || count < 1 || total < count) throw new Error(`所选目录至少需要 ${count} 张图片，当前只有 ${Math.max(0, total || 0)} 张。`)
  const selected = new Set()
  for (let index = total - count; index < total; index++) {
    const value = Math.min(index, Math.floor(Math.max(0, random()) * (index + 1)))
    selected.add(selected.has(value) ? index : value)
  }
  return [...selected]
}

export async function sampleMemoryImages(fetchPage, folderId, count, random = Math.random) {
  if (!folderId) throw new Error('请先选择图片目录。')
  const first = await fetchPage({ folderId, offset: 0, limit: 1 })
  const offsets = sampleMemoryOffsets(first.total || 0, count, random)
  const pages = await Promise.all(offsets.map(offset => offset === 0 ? first : fetchPage({ folderId, offset, limit: 1 })))
  const images = pages.map(page => page.images?.[0])
  if (images.some(image => !image || !image.id || image.folderId !== folderId) || new Set(images.map(image => image.id)).size !== count) throw new Error('目录内容发生变化，请重新抽取。')
  return images
}

export function memoryDeck(pairs, random = Math.random) {
  const deck = Array.from({ length: pairs * 2 }, (_, index) => Math.floor(index / 2))
  for (let index = deck.length - 1; index > 0; index--) {
    const target = Math.min(index, Math.floor(Math.max(0, random()) * (index + 1)))
    ;[deck[index], deck[target]] = [deck[target], deck[index]]
  }
  return deck
}

export function settleMemoryRound(round, now = Date.now()) {
  if (round.game !== 'memory' || round.phase !== 'puzzle') return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  if (round.openCards.length === 2 && now >= round.hideAt) return { ...round, openCards: [], hideAt: null }
  return round
}

export function flipMemoryCard(round, index, now = Date.now()) {
  const current = settleMemoryRound(round, now)
  if (current.game !== 'memory' || current.phase !== 'puzzle' || now < current.previewUntil || current.openCards.length === 2 ||
    !Number.isInteger(index) || index < 0 || index >= current.deck.length || current.matched.includes(index) || current.openCards.includes(index)) return current
  if (!current.openCards.length) return { ...current, openCards: [index], hideAt: null }
  const first = current.openCards[0]
  if (current.deck[first] === current.deck[index]) {
    const matched = [...current.matched, first, index]
    return { ...current, matched, openCards: [], hideAt: null, moves: current.moves + 1, phase: matched.length === current.deck.length ? 'solved' : 'puzzle' }
  }
  return { ...current, openCards: [first, index], moves: current.moves + 1, mistakes: current.mistakes + 1, hideAt: now + 900 }
}

export function validMemoryRound(round) {
  const level = MEMORY_LEVELS.find(item => item.id === round.levelId && item.seconds === round.seconds)
  if (!level || !round.folder || typeof round.folder.id !== 'string' || !round.folder.id || typeof round.folder.name !== 'string' ||
    !Array.isArray(round.images) || round.images.length !== level.pairs || new Set(round.images.map(item => item?.id)).size !== level.pairs ||
    round.images.some(item => !item || typeof item.id !== 'string' || !item.id || typeof item.title !== 'string' || typeof item.image !== 'string' || !item.image.startsWith('data:image/jpeg;base64,')) ||
    !Array.isArray(round.deck) || round.deck.length !== level.pairs * 2 || round.deck.some(face => !Number.isInteger(face) || face < 0 || face >= level.pairs) ||
    !Array.isArray(round.matched) || round.matched.length % 2 || new Set(round.matched).size !== round.matched.length ||
    round.matched.some(index => !Number.isInteger(index) || index < 0 || index >= round.deck.length) ||
    !Array.isArray(round.openCards) || round.openCards.length > 2 || new Set(round.openCards).size !== round.openCards.length ||
    round.openCards.some(index => !Number.isInteger(index) || index < 0 || index >= round.deck.length || round.matched.includes(index)) ||
    !Number.isFinite(round.previewUntil) || !Number.isInteger(round.mistakes) || round.mistakes < 0) return false
  for (let face = 0; face < level.pairs; face++) {
    if (round.deck.filter(value => value === face).length !== 2) return false
    const matched = round.matched.filter(index => round.deck[index] === face).length
    if (matched !== 0 && matched !== 2) return false
  }
  return (round.openCards.length === 2 ? Number.isFinite(round.hideAt) && round.deck[round.openCards[0]] !== round.deck[round.openCards[1]] : round.hideAt === null) &&
    (round.phase !== 'solved' || round.matched.length === round.deck.length)
}
