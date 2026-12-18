import test from 'node:test'
import assert from 'node:assert/strict'
import { createVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from './useVideoPuzzleSession.js'
import { DEFAULT_EXIT_PENALTIES, PENALTY_TASKS_KEY, validPenaltyList } from '../utils/exitPenalties.js'
import { selectedSegment, makeSegments } from '../utils/choiceWheel.js'
import { restorePuzzleSession } from '../utils/videoPuzzle.js'

const round = () => ({ phase: 'puzzle', video: { fileName: 'clip.mp4', title: 'Clip' }, image: 'data:image/jpeg;base64,abc', aspect: 16 / 9, size: 3, columns: 3, rows: 3, seconds: 120, deadline: 10000, tiles: [1, 0, 2, 3, 4, 5, 6, 7, 8], moves: 0, watched: 0 })
function fixture(saved = round()) {
  const values = new Map([[VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(saved)]])
  let now = 5000
  const storage = { getItem: key => values.get(key) || null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) }
  return { storage, setNow: value => { now = value }, create: () => createVideoPuzzleSession(storage, () => now), read: () => JSON.parse(values.get(VIDEO_PUZZLE_STORAGE_KEY)) }
}

test('a global deadline activates and persists the lock without a mounted puzzle page', () => {
  const f = fixture()
  const state = f.create()
  assert.equal(state.forcedWatch.value, false)
  f.setNow(10000)
  state.checkDeadline()
  assert.equal(state.forcedWatch.value, true)
  assert.equal(f.read().phase, 'watch')
  assert.equal(f.create().forcedWatch.value, true)
})
test('startup on any route restores an expired puzzle as a locked viewing task', () => {
  const f = fixture()
  f.setNow(20000)
  const state = f.create()
  assert.equal(state.forcedWatch.value, true)
  assert.equal(state.session.value.video.fileName, 'clip.mp4')
})
test('watch progress persists and only completion releases the lock', () => {
  const f = fixture({ ...round(), phase: 'watch', watched: 12 })
  const state = f.create()
  assert.equal(state.forcedWatch.value, true)
  state.session.value.watched = 24
  state.persist()
  assert.equal(f.create().session.value.watched, 24)
  state.session.value.phase = 'watched'
  state.persist()
  assert.equal(f.create().forcedWatch.value, false)
})
test('storage events synchronize locking and completion across tabs', () => {
  const state = fixture().create()
  const watching = { ...round(), phase: 'watch', watched: 5 }
  state.onStorage({ key: 'unrelated', newValue: JSON.stringify(watching) })
  assert.equal(state.forcedWatch.value, false)
  state.onStorage({ key: VIDEO_PUZZLE_STORAGE_KEY, newValue: JSON.stringify(watching) })
  assert.equal(state.forcedWatch.value, true)
  state.onStorage({ key: VIDEO_PUZZLE_STORAGE_KEY, newValue: JSON.stringify({ ...watching, phase: 'watched' }) })
  assert.equal(state.forcedWatch.value, false)
})

test('exit draw follows the weighted wheel and cannot be rerolled after refresh', () => {
  const f = fixture({ ...round(), phase: 'watch' })
  const state = f.create()
  const draw = state.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => 0.67)
  assert.equal(draw.penalty.id, selectedSegment(makeSegments(DEFAULT_EXIT_PENALTIES), draw.rotation).id)
  assert.equal(state.forcedWatch.value, true)
  assert.deepEqual(state.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => 0), draw)
  const restored = f.create()
  assert.deepEqual(restored.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => 0.2), draw)
  assert.equal(restored.forcedWatch.value, true)
  assert.equal(restored.acceptPenaltyExit(), true)
  assert.equal(restored.forcedWatch.value, false)
  assert.equal(f.create().session.value.phase, 'exited')
  assert.equal(restorePuzzleSession(JSON.stringify(f.read()), 6000).phase, 'exited')
  const tasks = JSON.parse(f.storage.getItem(PENALTY_TASKS_KEY))
  assert.equal(tasks.length, 1)
  assert.equal(tasks[0].details, draw.penalty.details)
  assert.equal(tasks[0].completed, false)
  assert.equal(restored.acceptPenaltyExit(), false)
})

test('cannot exit without a draw, from an invalid list, or when saving fails', () => {
  const f = fixture({ ...round(), phase: 'watch' })
  const state = f.create()
  assert.equal(state.acceptPenaltyExit(), false)
  assert.equal(validPenaltyList([{ ...DEFAULT_EXIT_PENALTIES[0], weight: 0 }]), false)
  assert.equal(state.drawExitPenalty([]), null)
  const draw = state.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => 0.4)
  f.storage.setItem = () => { throw new Error('full') }
  assert.equal(state.acceptPenaltyExit(), false)
  assert.equal(state.forcedWatch.value, true)
  assert.equal(state.session.value.exitDraw.id, draw.id)
  assert.match(state.storageError.value, /保存失败/)
})
