import test from 'node:test'
import assert from 'node:assert/strict'
import { MEMORY_LEVELS, sampleMemoryOffsets, sampleMemoryImages, memoryDeck, flipMemoryCard, settleMemoryRound, validMemoryRound } from './memoryMatch.js'
import { restorePuzzleSession } from './videoPuzzle.js'
import { createVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { DEFAULT_EXIT_PENALTIES } from './exitPenalties.js'
const fixture = () => ({ game: 'memory', phase: 'puzzle', levelId: 'easy', seconds: 120, video: { fileName: 'clip.mp4', title: 'Clip' }, folder: { id: 'f', name: 'Folder' }, images: Array.from({ length: 6 }, (_, i) => ({ id: `i${i}`, title: `Image ${i}`, image: `data:image/jpeg;base64,${i}` })), deck: [0, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5], matched: [], openCards: [], hideAt: null, previewUntil: 6000, deadline: 126000, moves: 0, mistakes: 0, watched: 0 })
test('sampling covers an entire directory without replacement and rejects insufficient images', async () => {
  for (const value of [0, .5, .999]) { const offsets = sampleMemoryOffsets(500, 15, () => value); assert.equal(new Set(offsets).size, 15); assert.ok(offsets.every(i => i >= 0 && i < 500)) }
  assert.ok(sampleMemoryOffsets(500, 6, () => .999).every(i => i > 24))
  assert.throws(() => sampleMemoryOffsets(5, 6), /至少需要/)
  const requests = []
  const page = async params => { requests.push(params); return { total: 500, images: [{ id: `i${params.offset}`, folderId: params.folderId }] } }
  const images = await sampleMemoryImages(page, 'chosen', 6, () => .999)
  assert.equal(new Set(images.map(i => i.id)).size, 6)
  assert.ok(requests.every(r => r.folderId === 'chosen' && r.limit === 1))
  await assert.rejects(sampleMemoryImages(page, '', 6), /选择/)
  await assert.rejects(sampleMemoryImages(async () => ({ total: 20, images: [{ id: 'duplicate', folderId: 'chosen' }] }), 'chosen', 6), /变化/)
  await assert.rejects(sampleMemoryImages(async () => ({ total: 20, images: [{ id: 'other', folderId: 'wrong' }] }), 'chosen', 6), /变化/)
})
test('each difficulty produces exactly two copies of each face', () => {
  for (const level of MEMORY_LEVELS) { const deck = memoryDeck(level.pairs); assert.equal(deck.length, level.pairs * 2); for (let i = 0; i < level.pairs; i++) assert.equal(deck.filter(v => v === i).length, 2) }
})
test('preview, repeated clicks and mismatches cannot expose extra cards', () => {
  let round = fixture()
  assert.equal(flipMemoryCard(round, 0, 5999), round)
  round = flipMemoryCard(round, 0, 6000)
  assert.equal(flipMemoryCard(round, 0, 6100), round)
  assert.equal(flipMemoryCard(round, -1, 6100), round)
  round = flipMemoryCard(round, 1, 6200)
  assert.deepEqual(round.openCards, [0, 1]); assert.equal(round.moves, 1); assert.equal(round.mistakes, 1)
  assert.equal(flipMemoryCard(round, 2, 6300), round)
  assert.equal(settleMemoryRound(round, 7099), round)
  assert.deepEqual(settleMemoryRound(round, 7100).openCards, [])
})
test('matching pairs persist and final match wins exactly once', () => {
  let round = fixture()
  for (let i = 0; i < 6; i++) { round = flipMemoryCard(round, i, 7000); round = flipMemoryCard(round, i + 6, 7100); assert.equal(flipMemoryCard(round, i, 7200), round) }
  assert.equal(round.phase, 'solved'); assert.equal(round.moves, 6); assert.equal(round.mistakes, 0); assert.equal(round.matched.length, 12)
  assert.ok(validMemoryRound(round))
})
test('deadline takes precedence over flipping and mismatch resolution', () => {
  let round = fixture(); round = flipMemoryCard(round, 0, 7000)
  assert.equal(flipMemoryCard(round, 6, round.deadline).phase, 'watch')
  assert.equal(settleMemoryRound(round, round.deadline).watched, 0)
})
test('saved rounds preserve deck, preview, one open card and pending mismatch', () => {
  let round = fixture()
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 3000), round)
  round = flipMemoryCard(round, 0, 7000)
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 7100), round)
  round = flipMemoryCard(round, 1, 7200)
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 7300), round)
  const restored = restorePuzzleSession(JSON.stringify(round), 9000)
  assert.deepEqual(restored.openCards, []); assert.equal(restored.deadline, round.deadline)
  assert.equal(restorePuzzleSession(JSON.stringify(round), round.deadline).phase, 'watch')
})
test('corrupt deck, matching state, images and metadata cannot restore', () => {
  const mutations = [r => r.deck[0] = 1, r => r.matched = [0, 1], r => r.matched = [0, 0], r => r.openCards = [0, 0], r => r.openCards = [0, 6], r => r.images[0].image = 'https://external', r => r.images[0].id = r.images[1].id, r => r.folder.id = '', r => r.phase = 'solved', r => r.moves = -1, r => r.deadline = null]
  for (const mutate of mutations) { const round = fixture(); mutate(round); assert.equal(restorePuzzleSession(JSON.stringify(round), 7000), null) }
})
test('global timeout retains memory route and penalty exit survives restoration', () => {
  const values = new Map([[VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(fixture())]])
  const storage = { getItem: key => values.get(key) || null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) }
  const state = createVideoPuzzleSession(storage, () => 130000)
  assert.equal(state.activeRoute.value, 'memoryMatch'); assert.equal(state.forcedWatch.value, true)
  state.drawExitPenalty(DEFAULT_EXIT_PENALTIES, () => .5)
  assert.equal(state.acceptPenaltyExit(), true)
  const restored = createVideoPuzzleSession(storage, () => 140000)
  assert.equal(restored.session.value.phase, 'exited'); assert.equal(restored.forcedWatch.value, false)
  assert.deepEqual(restored.session.value.deck, fixture().deck)
})
