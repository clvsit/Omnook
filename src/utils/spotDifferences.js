export const DIFFERENCE_LEVELS = [
  { id: 'easy', label: '简单', count: 5, seconds: 120 },
  { id: 'normal', label: '中等', count: 8, seconds: 180 },
  { id: 'hard', label: '困难', count: 12, seconds: 240 },
]

export function differenceCandidates(count, aspect, random = Math.random) {
  const columns = Math.max(2, Math.ceil(Math.sqrt(count * 3 * aspect)))
  const rows = Math.max(2, Math.ceil(count * 3 / columns))
  return Array.from({ length: columns * rows }, (_, index) => ({
    id: index,
    x: (index % columns + 0.4 + random() * 0.2) / columns,
    y: (Math.floor(index / columns) + 0.4 + random() * 0.2) / rows,
    rx: (0.25 + random() * 0.035) / columns,
    ry: (0.25 + random() * 0.035) / rows,
    kind: ['tone', 'color', 'mirror'][Math.min(2, Math.floor(random() * 3))],
  }))
}

export function differenceAt(regions, x, y) {
  if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || x > 1 || y < 0 || y > 1) return null
  return regions.find(region => ((x - region.x) / (region.rx + 0.008)) ** 2 + ((y - region.y) / (region.ry + 0.008)) ** 2 <= 1) || null
}

export function markDifference(round, x, y, now = Date.now()) {
  if (round.game !== 'differences' || round.phase !== 'puzzle') return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  const target = differenceAt(round.differences, x, y)
  if (target && round.found.includes(target.id)) return round
  if (target) {
    const found = [...round.found, target.id]
    return { ...round, found, moves: round.moves + 1, phase: found.length === round.differences.length ? 'solved' : 'puzzle' }
  }
  const deadline = round.deadline - 3000
  return { ...round, deadline, mistakes: round.mistakes + 1, moves: round.moves + 1, phase: now >= deadline ? 'watch' : 'puzzle' }
}

export function validDifferenceRound(round) {
  const level = DIFFERENCE_LEVELS.find(item => item.id === round.levelId && item.seconds === round.seconds)
  return !!level && Array.isArray(round.differences) && round.differences.length === level.count &&
    new Set(round.differences.map(item => item?.id)).size === level.count &&
    round.differences.every(item => item && Number.isInteger(item.id) && Number.isFinite(item.x) && Number.isFinite(item.y) &&
      Number.isFinite(item.rx) && item.rx >= 0.001 && item.rx < 0.3 && Number.isFinite(item.ry) && item.ry >= 0.001 && item.ry < 0.3 &&
      item.x - item.rx >= 0 && item.x + item.rx <= 1 && item.y - item.ry >= 0 && item.y + item.ry <= 1 && ['tone', 'color', 'mirror'].includes(item.kind)) &&
    Array.isArray(round.found) && new Set(round.found).size === round.found.length && round.found.every(id => round.differences.some(item => item.id === id)) &&
    Number.isInteger(round.mistakes) && round.mistakes >= 0 && (round.phase !== 'solved' || round.found.length === level.count)
}
