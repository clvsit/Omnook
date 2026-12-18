import { validDifferenceRound } from './spotDifferences.js'
import { validWaterRound } from './waterSort.js'
import { settleMemoryRound, validMemoryRound } from './memoryMatch.js'

export const PUZZLE_LEVELS = [
  { id: 'easy', label: '简单', pieces: 24, columns: 6, rows: 4, seconds: 120 },
  { id: 'normal', label: '中等', pieces: 48, columns: 8, rows: 6, seconds: 240 },
  { id: 'hard', label: '困难', pieces: 80, columns: 10, rows: 8, seconds: 420 },
]

export function puzzleGrid(pieces, aspect) {
  const ratio = Number.isFinite(aspect) && aspect > 0 ? aspect : 1
  if (typeof pieces === 'object') {
    if (pieces.columns && pieces.rows) return ratio >= 1
      ? { columns: pieces.columns, rows: pieces.rows }
      : { columns: pieces.rows, rows: pieces.columns }
    pieces = pieces.pieces
  }
  const shortSide = Math.max(2, Math.round(Math.sqrt(pieces / Math.max(ratio, 1 / ratio))))
  const longSide = Math.ceil(pieces / shortSide)
  return ratio >= 1 ? { columns: longSide, rows: shortSide } : { columns: shortSide, rows: longSide }
}

export function randomFrameTime(duration, random = Math.random) {
  if (!Number.isFinite(duration) || duration <= 0) throw new Error('无法读取视频时长')
  // Avoid the opening and ending, where blank title cards are more common.
  return duration * (0.05 + Math.max(0, Math.min(1, random())) * 0.9)
}

export const puzzleSolved = tiles => tiles.every((tile, index) => tile === index)
export const correctPuzzleTileCount = tiles => tiles.reduce((count, tile, index) => count + Number(tile === index), 0)
export const remainingSeconds = (deadline, now = Date.now()) => Math.max(0, Math.ceil((deadline - now) / 1000))

export function viewPuzzleOriginal(session, now = Date.now()) {
  if (session.phase !== 'puzzle') return session
  if (now >= session.deadline) return { ...session, phase: 'watch', watched: 0 }
  const deadline = session.deadline - 10000
  return { ...session, deadline, phase: deadline <= now ? 'watch' : 'puzzle', watched: 0 }
}

export function shuffledTiles(columns, rows = columns, random = Math.random) {
  const tiles = Array.from({ length: columns * rows }, (_, index) => index)
  for (let i = tiles.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1))
    ;[tiles[i], tiles[j]] = [tiles[j], tiles[i]]
  }
  if (puzzleSolved(tiles)) [tiles[0], tiles[1]] = [tiles[1], tiles[0]]
  return tiles
}

export function swapPuzzleTiles(session, first, second, now = Date.now()) {
  if (session.phase !== 'puzzle') return session
  // Check the deadline before accepting the last move, including after a background-tab delay.
  if (now >= session.deadline) return { ...session, phase: 'watch', watched: 0 }
  if (first === second || !Number.isInteger(first) || !Number.isInteger(second) || first < 0 || second < 0 || first >= session.tiles.length || second >= session.tiles.length) return session
  const tiles = [...session.tiles]
  ;[tiles[first], tiles[second]] = [tiles[second], tiles[first]]
  return { ...session, tiles, moves: session.moves + 1, phase: puzzleSolved(tiles) ? 'solved' : 'puzzle' }
}

export function restorePuzzleSession(raw, now = Date.now()) {
  if (!raw) return null
  const session = JSON.parse(raw)
  // Keep unfinished rounds from the original square-grid version playable.
  if (session && !session.columns && [3, 4, 5].includes(session.size) && [120, 180, 240][session.size - 3] === session.seconds) {
    session.columns = session.size
    session.rows = session.size
  }
  const legacy = session && [3, 4, 5].includes(session.size) && [120, 180, 240][session.size - 3] === session.seconds && session.columns === session.size && session.rows === session.size
  if (!session || !['puzzle', 'watch', 'solved', 'watched', 'exited'].includes(session.phase) ||
    (session.game && !['puzzle', 'differences', 'water', 'memory'].includes(session.game)) ||
    (session.source && (!['video', 'library', 'upload'].includes(session.source.kind) || typeof session.source.title !== 'string' || !session.source.title.trim())) ||
    (session.interferenceAudio && (typeof session.interferenceAudio.fileName !== 'string' || !session.interferenceAudio.fileName || typeof session.interferenceAudio.title !== 'string')) ||
    (session.exitDraw && !validExitDraw(session.exitDraw)) || (session.phase === 'exited' && (!validExitDraw(session.exitDraw) || !Number.isFinite(session.exitDraw.acceptedAt))) ||
    (!legacy && !(session.game === 'memory' ? validMemoryRound(session) : session.game === 'water' ? validWaterRound(session) : session.game === 'differences' ? validDifferenceRound(session) : [...PUZZLE_LEVELS, { id: 'easy', pieces: 24, seconds: 120 }, { pieces: 60, columns: 10, rows: 6, seconds: 300 }, { pieces: 112, columns: 14, rows: 8, seconds: 600 }, { pieces: 80, seconds: 600 }, { pieces: 240, seconds: 1800 }].some(level => {
      const grid = puzzleGrid(level, session.aspect)
      const validDuration = level.seconds === session.seconds || (level.id === 'easy' && session.seconds === 180)
      return grid.columns === session.columns && grid.rows === session.rows && validDuration
    }))) ||
    !session.video || typeof session.video.fileName !== 'string' || !session.video.fileName || typeof session.video.title !== 'string' ||
    (!['water', 'memory'].includes(session.game) && (typeof session.image !== 'string' || !session.image.startsWith('data:image/jpeg;base64,') ||
    !Number.isFinite(session.aspect) || session.aspect <= 0 || session.aspect > 20)) ||
    !Number.isFinite(session.deadline) || !Number.isInteger(session.moves) || session.moves < 0 ||
    !Number.isFinite(session.watched) || session.watched < 0 || (!['differences', 'water', 'memory'].includes(session.game) && (!Array.isArray(session.tiles) || session.tiles.length !== session.columns * session.rows ||
    new Set(session.tiles).size !== session.tiles.length || session.tiles.some(tile => !Number.isInteger(tile) || tile < 0 || tile >= session.tiles.length)))) return null
  if (session.game === 'memory') return settleMemoryRound(session, now)
  if (session.phase === 'puzzle' && now >= session.deadline) return { ...session, phase: 'watch', watched: 0 }
  return session
}

// Only contiguous, real-time playback can extend the verified viewing frontier.
export function verifiedWatchTime(frontier, currentTime, elapsedSeconds, seeking = false) {
  if (seeking || !Number.isFinite(currentTime) || currentTime < 0) return frontier
  const allowed = Math.max(0, elapsedSeconds) + 0.35
  return currentTime > frontier && currentTime - frontier <= allowed ? currentTime : frontier
}
import { validExitDraw } from './exitPenalties.js'

