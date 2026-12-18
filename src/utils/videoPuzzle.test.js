import test from 'node:test'
import assert from 'node:assert/strict'
import { PUZZLE_LEVELS, correctPuzzleTileCount, puzzleGrid, randomFrameTime, puzzleSolved, remainingSeconds, restorePuzzleSession, shuffledTiles, swapPuzzleTiles, verifiedWatchTime, viewPuzzleOriginal } from './videoPuzzle.js'

const fixture = () => ({ phase: 'puzzle', video: { fileName: 'clip.mp4', title: 'Clip' }, image: 'data:image/jpeg;base64,abc', aspect: 16 / 9, size: 3, columns: 3, rows: 3, seconds: 120, deadline: 10000, tiles: [1, 0, 2, 3, 4, 5, 6, 7, 8], moves: 0, watched: 0 })
test('every difficulty shuffles into a complete, unsolved, swappable board', () => {
  for (const size of [3, 4, 5]) {
    const tiles = shuffledTiles(size, size, () => 0.999)
    assert.equal(puzzleSolved(tiles), false)
    assert.deepEqual([...tiles].sort((a, b) => a - b), Array.from({ length: size * size }, (_, i) => i))
  }
})
test('rectangular grids follow portrait and landscape proportions with substantially different difficulties', () => {
  for (const aspect of [16 / 9, 4 / 3, 1, 9 / 16, 3 / 4, 20, 1 / 20]) {
    let previousCount = 0
    for (const level of PUZZLE_LEVELS) {
      const { columns, rows } = puzzleGrid(level, aspect)
      const count = columns * rows
      assert.ok(count >= level.pieces)
      assert.ok(count > previousCount)
      assert.ok(aspect >= 1 ? columns >= rows : rows > columns)
      const tiles = shuffledTiles(columns, rows)
      assert.equal(tiles.length, count)
      assert.equal(new Set(tiles).size, count)
      const round = { ...fixture(), ...{ columns, rows }, size: undefined, aspect, seconds: level.seconds, tiles }
      assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 100), JSON.parse(JSON.stringify(round)))
      previousCount = count
    }
  }
  assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[1], 16 / 9), { columns: 8, rows: 6 })
  for (const aspect of [1, 4 / 3, 16 / 9, 2]) assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[0], aspect), { columns: 6, rows: 4 })
  for (const aspect of [0.99, 3 / 4, 9 / 16, 0.5]) assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[0], aspect), { columns: 4, rows: 6 })
  assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[1], 9 / 16), { columns: 6, rows: 8 })
  assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[2], 16 / 9), { columns: 10, rows: 8 })
  assert.deepEqual(puzzleGrid(PUZZLE_LEVELS[2], 9 / 16), { columns: 8, rows: 10 })
})
test('existing automatically sized easy rounds keep their grid and progress', () => {
  for (const aspect of [1, 0.9, 0.75, 2]) {
    const grid = puzzleGrid(24, aspect)
    const round = { ...fixture(), size: undefined, aspect, ...grid, seconds: 120, tiles: shuffledTiles(grid.columns, grid.rows), moves: 3 }
    assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 100), JSON.parse(JSON.stringify(round)))
    assert.deepEqual(restorePuzzleSession(JSON.stringify({ ...round, seconds: 180 }), 100), JSON.parse(JSON.stringify({ ...round, seconds: 180 })))
  }
})
test('random frames stay away from the opening and end, including very short videos', () => {
  for (const duration of [0.01, 4, 300]) {
    for (const value of [0, 0.5, 1]) {
      const time = randomFrameTime(duration, () => value)
      assert.ok(time > 0 && time < duration)
    }
  }
  assert.throws(() => randomFrameTime(Infinity))
  assert.throws(() => randomFrameTime(0))
})
test('old square-grid rounds migrate without discarding pending viewing obligations', () => {
  const old = fixture()
  delete old.columns
  delete old.rows
  assert.deepEqual(restorePuzzleSession(JSON.stringify(old), 100), fixture())
  assert.equal(restorePuzzleSession(JSON.stringify(old), 11000).phase, 'watch')
})
test('existing three-minute easy rounds retain their saved deadline and obligation', () => {
  const grid = puzzleGrid(24, 16 / 9)
  const previous = { ...fixture(), ...grid, size: undefined, seconds: 180, tiles: shuffledTiles(grid.columns, grid.rows) }
  assert.equal(restorePuzzleSession(JSON.stringify(previous), 5000).deadline, previous.deadline)
  assert.equal(restorePuzzleSession(JSON.stringify(previous), 11000).phase, 'watch')
})
test('previous rectangular difficulties preserve active rounds and viewing obligations', () => {
  for (const [pieces, seconds] of [[80, 600], [240, 1800]]) {
    for (const aspect of [16 / 9, 9 / 16]) {
      const grid = puzzleGrid(pieces, aspect)
      const previous = { ...fixture(), ...grid, aspect, size: undefined, seconds, tiles: shuffledTiles(grid.columns, grid.rows) }
      assert.equal(restorePuzzleSession(JSON.stringify(previous), 5000).tiles.length, grid.columns * grid.rows)
      assert.equal(restorePuzzleSession(JSON.stringify(previous), 11000).phase, 'watch')
    }
  }
})
test('a correct last swap wins only before the deadline', () => {
  const session = fixture()
  assert.equal(swapPuzzleTiles(session, 0, 1, 9999).phase, 'solved')
  assert.equal(swapPuzzleTiles(session, 0, 1, 10000).phase, 'watch')
  assert.equal(swapPuzzleTiles(session, 0, 1, 12000).phase, 'watch')
  assert.equal(session.moves, 0)
  assert.equal(swapPuzzleTiles({ ...session, phase: 'watch' }, 0, 1, 1).phase, 'watch')
})
test('reload preserves the board and viewing obligation; elapsed puzzles become watching', () => {
  assert.deepEqual(restorePuzzleSession(JSON.stringify(fixture()), 5000), fixture())
  assert.equal(restorePuzzleSession(JSON.stringify(fixture()), 11000).phase, 'watch')
  const pending = { ...fixture(), phase: 'watch', watched: 32 }
  assert.deepEqual(restorePuzzleSession(JSON.stringify(pending), 50000), pending)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...fixture(), tiles: Array(9).fill(0) })), null)
  assert.equal(remainingSeconds(10000, 9999), 1)
  assert.equal(remainingSeconds(10000, 11000), 0)
})
test('viewing cannot be completed by seeking or a large time jump', () => {
  assert.equal(verifiedWatchTime(0, 90, 0.25), 0)
  assert.equal(verifiedWatchTime(5, 20, 0.25, true), 5)
  assert.equal(verifiedWatchTime(5, 5.25, 0.25), 5.25)
  assert.equal(verifiedWatchTime(5, 2, 1), 5)
  assert.equal(verifiedWatchTime(5, NaN, 1), 5)
})
test('correct tile count reflects both placing and removing correctly positioned pieces', () => {
  const session = fixture()
  assert.equal(correctPuzzleTileCount(session.tiles), 7)
  const solved = swapPuzzleTiles(session, 0, 1, 100)
  assert.equal(correctPuzzleTileCount(solved.tiles), 9)
  assert.equal(correctPuzzleTileCount(swapPuzzleTiles(session, 2, 3, 100).tiles), 5)
})
test('each original view costs ten seconds and leaves the wall-clock countdown running', () => {
  const initial = { ...fixture(), deadline: 60000 }
  const viewed = viewPuzzleOriginal(initial, 10000)
  assert.equal(viewed.deadline, 50000)
  assert.equal(remainingSeconds(viewed.deadline, 13000), 37)
  const viewedAgain = viewPuzzleOriginal(viewed, 13000)
  assert.equal(viewedAgain.deadline, 40000)
  assert.equal(restorePuzzleSession(JSON.stringify(viewedAgain), 15000).deadline, 40000)
  assert.equal(initial.deadline, 60000)
})
test('original view immediately triggers required watching when its cost uses up remaining time', () => {
  assert.equal(viewPuzzleOriginal(fixture(), 0).phase, 'watch')
  assert.equal(viewPuzzleOriginal(fixture(), 5000).phase, 'watch')
  assert.equal(viewPuzzleOriginal(fixture(), 11000).phase, 'watch')
  const alreadyWatching = { ...fixture(), phase: 'watch' }
  assert.equal(viewPuzzleOriginal(alreadyWatching, 0), alreadyWatching)
})
test('image-source rounds restore their image and bound random video through timeout', () => {
  for (const kind of ['library', 'upload']) {
    const round = { ...fixture(), source: { kind, title: 'Chosen picture', imageId: kind === 'library' ? 'gallery-1' : undefined } }
    const restored = restorePuzzleSession(JSON.stringify(round), 5000)
    assert.equal(restored.source.kind, kind)
    assert.equal(restored.source.title, 'Chosen picture')
    assert.equal(restored.image, round.image)
    const timedOut = restorePuzzleSession(JSON.stringify(round), 11000)
    assert.equal(timedOut.phase, 'watch')
    assert.deepEqual(timedOut.video, round.video)
    assert.equal(viewPuzzleOriginal(round, 5000).phase, 'watch')
  }
  assert.equal(restorePuzzleSession(JSON.stringify({ ...fixture(), source: { kind: 'unknown', title: 'Bad source' } }), 100), null)
})
test('image interference audio stays bound independently of the timeout video', () => {
  const audio = { fileName: 'music/ambient.m4a', title: 'Ambient' }
  const round = { ...fixture(), source: { kind: 'library', title: 'Picture' }, interferenceAudio: audio }
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 5000).interferenceAudio, audio)
  const timedOut = restorePuzzleSession(JSON.stringify(round), 11000)
  assert.deepEqual(timedOut.video, round.video)
  assert.deepEqual(timedOut.interferenceAudio, audio)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, interferenceAudio: { fileName: '', title: 'Invalid' } }), 5000), null)
})
