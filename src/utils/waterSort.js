export const WATER_CAPACITY = 4
export const WATER_LEVELS = [
  { id: 'easy', label: '简单', colors: 4, seconds: 180 },
  { id: 'normal', label: '中等', colors: 6, seconds: 300 },
  { id: 'hard', label: '困难', colors: 8, seconds: 480 },
]
export const WATER_COLORS = [
  { name: '红色', hex: '#f87171' }, { name: '蓝色', hex: '#60a5fa' },
  { name: '青色', hex: '#2dd4bf' }, { name: '黄色', hex: '#fbbf24' },
  { name: '紫色', hex: '#c084fc' }, { name: '粉色', hex: '#f472b6' },
  { name: '橙色', hex: '#fb923c' }, { name: '绿色', hex: '#a3e635' },
]
const clone = tubes => tubes.map(tube => [...tube])
export const WATER_AD_SECONDS = 30
export const isWaterTubeLocked = (round, index) => round.extraTubeUnlocked === false && round.lockedTube === index
export function waterTubeLock(tubes) { return { lockedTube: tubes.findLastIndex(tube => tube.length === 0), extraTubeUnlocked: false, adUnlock: null } }
export const waterSolved = tubes => tubes.every(tube => tube.length === 0 || (tube.length === WATER_CAPACITY && tube.every(color => color === tube[0])))
export const completedWaterTubes = tubes => tubes.filter(tube => tube.length === WATER_CAPACITY && tube.every(color => color === tube[0])).length

export function waterPour(tubes, from, to) {
  if (!Number.isInteger(from) || !Number.isInteger(to) || from === to || !tubes[from] || !tubes[to]) return null
  const source = tubes[from], target = tubes[to]
  if (!source.length || target.length >= WATER_CAPACITY) return null
  const color = source[source.length - 1]
  if (target.length && target[target.length - 1] !== color) return null
  let run = 1
  while (run < source.length && source[source.length - 1 - run] === color) run++
  const amount = Math.min(run, WATER_CAPACITY - target.length)
  const next = clone(tubes)
  next[from].splice(source.length - amount)
  next[to].push(...Array(amount).fill(color))
  return { tubes: next, amount, color }
}

// Scramble backwards from a solved board. Every recorded reverse step has an
// exact legal forward pour, so the generated board always has a known solution.
export function generateWaterBoard(colors, random = Math.random) {
  if (![4, 6, 8].includes(colors)) throw new Error('不支持的倒水难度。')
  const order = Array.from({ length: colors }, (_, i) => i)
  for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]] }
  let tubes = [...order.map(color => Array(WATER_CAPACITY).fill(color)), [], []]
  const reverseMoves = []
  function reverse(from, to, amount) {
    const color = tubes[from][tubes[from].length - 1]
    tubes[from].splice(tubes[from].length - amount)
    tubes[to].push(...Array(amount).fill(color))
    reverseMoves.push({ from: to, to: from })
  }
  // A certified mixed seed, retaining two empty tubes even if later random
  // reverse exploration reaches a dead end.
  for (let pair = 0; pair < colors; pair += 2) {
    const [emptyA, emptyB] = tubes.map((tube, i) => tube.length ? -1 : i).filter(i => i >= 0)
    reverse(pair, emptyA, 1); reverse(pair, emptyB, 1)
    reverse(pair + 1, pair, 2); reverse(pair + 1, emptyA, 2); reverse(emptyB, emptyA, 1)
  }
  let best = { tubes: clone(tubes), length: reverseMoves.length }
  let bestScore = tubes.reduce((sum, tube) => sum + new Set(tube).size, 0)
  for (let step = 0; step < colors * 30; step++) {
    const choices = []
    const empties = tubes.filter(tube => !tube.length).length
    for (let from = 0; from < tubes.length; from++) {
      const source = tubes[from]
      if (!source.length) continue
      const color = source[source.length - 1]
      let run = 1
      while (run < source.length && source[source.length - run - 1] === color) run++
      for (let to = 0; to < tubes.length; to++) {
        const target = tubes[to]
        if (from === to || target.length === WATER_CAPACITY || target[target.length - 1] === color) continue
        for (let amount = 1; amount <= Math.min(run, WATER_CAPACITY - target.length); amount++) {
          if (amount === run && source.length !== amount) continue
          if (!target.length && amount === source.length) continue
          if (empties - Number(!target.length) + Number(amount === source.length) < 1) continue
          choices.push({ from, to, amount, score: random() + Number(target.length + amount === WATER_CAPACITY) * 0.5 })
        }
      }
    }
    if (!choices.length) break
    choices.sort((a, b) => b.score - a.score)
    const choice = choices[0]
    reverse(choice.from, choice.to, choice.amount)
    if (tubes.every(tube => !tube.length || tube.length === WATER_CAPACITY)) {
      const score = tubes.reduce((sum, tube) => sum + new Set(tube).size, 0)
      if (score >= bestScore) { best = { tubes: clone(tubes), length: reverseMoves.length }; bestScore = score }
    }
  }
  return { tubes: best.tubes, solution: reverseMoves.slice(0, best.length).reverse() }
}

export function pourWaterRound(round, from, to, now = Date.now()) {
  if (round.game !== 'water' || round.phase !== 'puzzle') return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  if (isWaterTubeLocked(round, from) || isWaterTubeLocked(round, to)) return round
  const result = waterPour(round.tubes, from, to)
  if (!result) return round
  return { ...round, tubes: result.tubes, moves: round.moves + 1, history: [...round.history, clone(round.tubes)].slice(-60), phase: waterSolved(result.tubes) ? 'solved' : 'puzzle' }
}
export function undoWaterRound(round, now = Date.now()) {
  if (round.game !== 'water' || round.phase !== 'puzzle') return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  if (!round.history.length || !(round.undoCredits > 0)) return round
  return { ...round, tubes: clone(round.history[round.history.length - 1]), history: round.history.slice(0, -1), moves: Math.max(0, round.moves - 1), undos: round.undos + 1, undoCredits: round.undoCredits - 1 }
}
export function restartWaterRound(round, now = Date.now()) {
  if (round.game !== 'water' || round.phase !== 'puzzle') return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  return { ...round, tubes: clone(round.initialTubes), history: [], moves: 0, restarts: round.restarts + 1 }
}
export function creditedWaterAdTime(watched, previousPosition, position, elapsed, { playing, seeking, visible, rate }) {
  const delta = position - previousPosition
  if (!playing || seeking || !visible || rate !== 1 || !Number.isFinite(delta) || !Number.isFinite(elapsed) || elapsed < 0 || delta < 0 || delta > elapsed + 0.15) return watched
  return Math.min(WATER_AD_SECONDS, watched + Math.min(delta, elapsed))
}
export function recordWaterAdProgress(round, watched, position, now = Date.now()) {
  if (round.game !== 'water' || round.phase !== 'puzzle' || !round.adUnlock || round.extraTubeUnlocked !== false) return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  if (!Number.isFinite(watched) || watched < round.adUnlock.watched || !Number.isFinite(position) || position < 0) return round
  const credited = Math.min(WATER_AD_SECONDS, watched)
  return { ...round, adUnlock: { ...round.adUnlock, watched: credited, position }, extraTubeUnlocked: credited >= WATER_AD_SECONDS }
}
export function recordWaterUndoAdProgress(round, watched, position, now = Date.now()) {
  if (round.game !== 'water' || round.phase !== 'puzzle' || !round.adUndo || round.adUndo.rewarded) return round
  if (now >= round.deadline) return { ...round, phase: 'watch', watched: 0 }
  if (!Number.isFinite(watched) || watched < round.adUndo.watched || !Number.isFinite(position) || position < 0) return round
  const credited = Math.min(WATER_AD_SECONDS, watched)
  const rewarded = credited >= WATER_AD_SECONDS
  return { ...round, adUndo: { ...round.adUndo, watched: credited, position, rewarded }, undoCredits: (round.undoCredits || 0) + Number(rewarded) }
}
function validTubes(tubes, colors) {
  if (!Array.isArray(tubes) || tubes.length !== colors + 2) return false
  const counts = Array(colors).fill(0)
  for (const tube of tubes) {
    if (!Array.isArray(tube) || tube.length > WATER_CAPACITY) return false
    for (const color of tube) { if (!Number.isInteger(color) || color < 0 || color >= colors) return false; counts[color]++ }
  }
  return counts.every(count => count === WATER_CAPACITY)
}
export function validWaterRound(round) {
  const level = WATER_LEVELS.find(item => item.id === round.levelId && item.colors === round.colors && item.seconds === round.seconds)
  return !!level && validTubes(round.tubes, level.colors) && validTubes(round.initialTubes, level.colors) && !waterSolved(round.initialTubes) &&
    (round.undoCredits === undefined || (Number.isInteger(round.undoCredits) && round.undoCredits >= 0)) &&
    (!round.adUndo || (typeof round.adUndo.id === 'string' && round.adUndo.id && round.adUndo.video && typeof round.adUndo.video.fileName === 'string' && round.adUndo.video.fileName && typeof round.adUndo.video.title === 'string' &&
      Number.isFinite(round.adUndo.watched) && round.adUndo.watched >= 0 && round.adUndo.watched <= WATER_AD_SECONDS && Number.isFinite(round.adUndo.position) && round.adUndo.position >= 0 &&
      typeof round.adUndo.rewarded === 'boolean' && (round.adUndo.rewarded ? round.adUndo.watched === WATER_AD_SECONDS : round.adUndo.watched < WATER_AD_SECONDS))) &&
    (round.extraTubeUnlocked === undefined || (typeof round.extraTubeUnlocked === 'boolean' && Number.isInteger(round.lockedTube) && round.lockedTube >= 0 && round.lockedTube < round.tubes.length &&
      round.initialTubes[round.lockedTube].length === 0 && (round.extraTubeUnlocked || round.tubes[round.lockedTube].length === 0) &&
      (!round.adUnlock || (round.adUnlock.video && typeof round.adUnlock.video.fileName === 'string' && round.adUnlock.video.fileName && typeof round.adUnlock.video.title === 'string' &&
        Number.isFinite(round.adUnlock.watched) && round.adUnlock.watched >= 0 && round.adUnlock.watched <= WATER_AD_SECONDS && Number.isFinite(round.adUnlock.position) && round.adUnlock.position >= 0)) &&
      (!round.extraTubeUnlocked || round.adUnlock?.watched === WATER_AD_SECONDS))) &&
    Array.isArray(round.history) && round.history.length <= 60 && round.history.every(tubes => validTubes(tubes, level.colors)) &&
    Number.isInteger(round.undos) && round.undos >= 0 && Number.isInteger(round.restarts) && round.restarts >= 0 &&
    (round.phase !== 'solved' || waterSolved(round.tubes))
}
