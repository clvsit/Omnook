import test from 'node:test'
import assert from 'node:assert/strict'
import { WATER_LEVELS, completedWaterTubes, creditedWaterAdTime, generateWaterBoard, isWaterTubeLocked, pourWaterRound, recordWaterAdProgress, recordWaterUndoAdProgress, restartWaterRound, undoWaterRound, validWaterRound, waterPour, waterSolved, waterTubeLock } from './waterSort.js'
import { restorePuzzleSession } from './videoPuzzle.js'
import { createVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { DEFAULT_EXIT_PENALTIES } from './exitPenalties.js'

function randomFor(seed) { let value = seed; return () => ((value = (value * 1664525 + 1013904223) >>> 0) / 4294967296) }
function fixture() {
  const tubes = generateWaterBoard(4, () => 0.42).tubes
  return { game: 'water', phase: 'puzzle', levelId: 'easy', colors: 4, seconds: 180, deadline: 20000, tubes, initialTubes: tubes.map(tube => [...tube]), history: [], moves: 0, undos: 0, restarts: 0, watched: 0, video: { fileName: 'clip.mp4', title: 'Clip' }, interferenceAudio: { fileName: 'sound.m4a', title: 'Sound' } }
}

test('every generated level has two empty tubes, conserved colors and a legal full solution', () => {
  for (const level of WATER_LEVELS) for (let seed = 1; seed <= 100; seed++) {
    const generated = generateWaterBoard(level.colors, randomFor(seed))
    assert.equal(generated.tubes.length, level.colors + 2)
    assert.equal(generated.tubes.filter(tube => !tube.length).length, 2)
    assert.equal(waterSolved(generated.tubes), false)
    for (let color = 0; color < level.colors; color++) assert.equal(generated.tubes.flat().filter(value => value === color).length, 4)
    let state = generated.tubes
    for (const move of generated.solution) { const poured = waterPour(state, move.from, move.to); assert.ok(poured); state = poured.tubes }
    assert.equal(waterSolved(state), true)
    assert.equal(completedWaterTubes(state), level.colors)
  }
})
test('pouring moves the maximal consecutive top run while respecting capacity', () => {
  const tubes = [[0, 1, 1, 1], [2, 1], [], [0, 0, 0, 0]]
  const poured = waterPour(tubes, 0, 1)
  assert.equal(poured.amount, 2)
  assert.deepEqual(poured.tubes[0], [0, 1])
  assert.deepEqual(poured.tubes[1], [2, 1, 1, 1])
  assert.deepEqual(waterPour(tubes, 0, 2).tubes[2], [1, 1, 1])
  assert.equal(waterPour(tubes, 0, 3), null)
  assert.equal(waterPour(tubes, 3, 1), null)
  assert.equal(waterPour(tubes, 2, 1), null)
  assert.equal(waterPour(tubes, 0, 0), null)
  assert.equal(waterPour(tubes, -1, 0), null)
  assert.deepEqual(tubes[0], [0, 1, 1, 1])
})
test('undo and restart retain the deadline and cannot evade timeout', () => {
  const original = fixture()
  const first = generateWaterBoard(4, () => 0.42).solution[0]
  const moved = pourWaterRound(original, first.from, first.to, 1000)
  assert.equal(moved.moves, 1)
  assert.equal(moved.history.length, 1)
  const undone = undoWaterRound({ ...moved, undoCredits: 1 }, 1100)
  assert.deepEqual(undone.tubes, original.tubes)
  assert.equal(undone.deadline, original.deadline)
  assert.equal(undone.undos, 1)
  const restarted = restartWaterRound(moved, 1100)
  assert.deepEqual(restarted.tubes, original.initialTubes)
  assert.equal(restarted.deadline, original.deadline)
  assert.equal(restarted.history.length, 0)
  assert.equal(restarted.restarts, 1)
  assert.equal(undoWaterRound(moved, 20000).phase, 'watch')
  assert.equal(restartWaterRound(moved, 20000).phase, 'watch')
})
test('winning requires full single-color tubes and is adjudicated before the deadline', () => {
  assert.equal(waterSolved([[0, 0], [1, 1], []]), false)
  let round = fixture()
  const solution = generateWaterBoard(4, () => 0.42).solution
  for (const move of solution) round = pourWaterRound(round, move.from, move.to, 1000)
  assert.equal(round.phase, 'solved')
  assert.equal(round.moves, solution.length)
  assert.equal(validWaterRound(round), true)
  let late = fixture()
  for (const move of solution.slice(0, -1)) late = pourWaterRound(late, move.from, move.to, 1000)
  const last = solution[solution.length - 1]
  assert.equal(pourWaterRound(late, last.from, last.to, 20000).phase, 'watch')
})
test('saved water rounds restore without image fields and reject damaged color counts', () => {
  const round = fixture()
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 1000), round)
  assert.equal(restorePuzzleSession(JSON.stringify(round), 21000).phase, 'watch')
  const damaged = structuredClone(round)
  damaged.tubes[0][0] = 9
  assert.equal(restorePuzzleSession(JSON.stringify(damaged), 1000), null)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, phase: 'solved' }), 1000), null)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, history: Array(61).fill(round.tubes) }), 1000), null)
})
test('global water timeout uses its own route and allows the existing penalty exit', () => {
  const values = new Map([[VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(fixture())]])
  const state = createVideoPuzzleSession({ getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) }, () => 30000)
  assert.equal(state.activeRoute.value, 'waterSort')
  assert.equal(state.forcedWatch.value, true)
  assert.ok(state.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => 0.5))
  assert.equal(state.acceptPenaltyExit(), true)
  assert.equal(state.forcedWatch.value, false)
  assert.equal(restorePuzzleSession(values.get(VIDEO_PUZZLE_STORAGE_KEY), 31000).phase, 'exited')
})
test('new rounds expose only one empty tube and the locked tube cannot receive water', () => {
  const original = fixture()
  const round = { ...original, ...waterTubeLock(original.tubes) }
  assert.equal(round.tubes.filter((tube, index) => !tube.length && !isWaterTubeLocked(round, index)).length, 1)
  const from = round.tubes.findIndex(tube => tube.length)
  assert.equal(pourWaterRound(round, from, round.lockedTube, 1000), round)
  assert.equal(validWaterRound(round), true)
})
test('ad credit excludes pauses, seeking, background playback, fast rates and time jumps', () => {
  const active = { playing: true, seeking: false, visible: true, rate: 1 }
  assert.equal(creditedWaterAdTime(5, 1, 1.25, 0.25, active), 5.25)
  for (const override of [{ playing: false }, { seeking: true }, { visible: false }, { rate: 2 }]) assert.equal(creditedWaterAdTime(5, 1, 1.25, 0.25, { ...active, ...override }), 5)
  assert.equal(creditedWaterAdTime(5, 1, 50, 0.25, active), 5)
  assert.equal(creditedWaterAdTime(5, 10, 0, 0.25, active), 5)
  assert.equal(creditedWaterAdTime(29.9, 1, 1.25, 0.25, active), 30)
})
test('30 seconds unlocks the tube, persists through restart and undo, and never refunds game time', () => {
  let round = fixture()
  round = { ...round, ...waterTubeLock(round.tubes), adUnlock: { video: { fileName: 'ad.mp4', title: 'Ad' }, watched: 0, position: 0 } }
  const partial = recordWaterAdProgress(round, 29.9, 6, 1000)
  assert.equal(partial.extraTubeUnlocked, false)
  assert.equal(restorePuzzleSession(JSON.stringify(partial), 2000).adUnlock.watched, 29.9)
  assert.equal(recordWaterAdProgress(partial, 10, 1, 2000), partial)
  const unlocked = recordWaterAdProgress(partial, 30, 6.1, 2000)
  assert.equal(unlocked.extraTubeUnlocked, true)
  assert.equal(unlocked.deadline, round.deadline)
  assert.equal(restorePuzzleSession(JSON.stringify(unlocked), 3000).extraTubeUnlocked, true)
  const from = unlocked.tubes.findIndex(tube => tube.length)
  const moved = pourWaterRound(unlocked, from, unlocked.lockedTube, 3000)
  assert.equal(moved.moves, 1)
  assert.equal(undoWaterRound({ ...moved, undoCredits: 1 }, 4000).extraTubeUnlocked, true)
  assert.equal(restartWaterRound(moved, 4000).extraTubeUnlocked, true)
  assert.equal(recordWaterAdProgress(partial, 30, 6.1, round.deadline).phase, 'watch')
})
test('undo is blocked without credit, and a completed video grants exactly one single-use credit', () => {
  let round = fixture()
  const first = generateWaterBoard(4, () => 0.42).solution[0]
  round = pourWaterRound(round, first.from, first.to, 1000)
  assert.equal(undoWaterRound(round, 1100), round)
  round = { ...round, undoCredits: 0, adUndo: { id: 'undo-1', video: { fileName: 'undo.mp4', title: 'Undo video' }, watched: 0, position: 0, rewarded: false } }
  const partial = recordWaterUndoAdProgress(round, 29.9, 10, 1200)
  assert.equal(partial.undoCredits, 0)
  assert.equal(restorePuzzleSession(JSON.stringify(partial), 1300).adUndo.watched, 29.9)
  const earned = recordWaterUndoAdProgress(partial, 30, 10.1, 1400)
  assert.equal(earned.undoCredits, 1)
  assert.equal(earned.adUndo.rewarded, true)
  assert.equal(recordWaterUndoAdProgress(earned, 30, 11, 1500), earned)
  const restored = restorePuzzleSession(JSON.stringify(earned), 1500)
  assert.equal(restored.undoCredits, 1)
  const undone = undoWaterRound(restored, 1600)
  assert.equal(undone.undoCredits, 0)
  assert.equal(undone.undos, 1)
  assert.deepEqual(undone.tubes, round.initialTubes)
  assert.equal(undone.deadline, round.deadline)
  assert.equal(undoWaterRound(undone, 1700), undone)
  assert.equal(restartWaterRound(undone, 1800).undoCredits, 0)
})
test('separate undo videos each grant one credit and timeout cancels late rewards', () => {
  const ad = id => ({ id, video: { fileName: `${id}.mp4`, title: id }, watched: 0, position: 0, rewarded: false })
  const first = recordWaterUndoAdProgress({ ...fixture(), undoCredits: 0, adUndo: ad('first') }, 30, 6, 1000)
  const second = recordWaterUndoAdProgress({ ...first, adUndo: ad('second') }, 30, 8, 2000)
  assert.equal(second.undoCredits, 2)
  assert.equal(restartWaterRound(second, 3000).undoCredits, 2)
  assert.equal(undoWaterRound(second, 3000), second, 'empty history does not consume credit')
  const late = recordWaterUndoAdProgress({ ...fixture(), undoCredits: 0, adUndo: ad('late') }, 30, 9, 20000)
  assert.equal(late.phase, 'watch')
  assert.equal(late.undoCredits, 0)
})
