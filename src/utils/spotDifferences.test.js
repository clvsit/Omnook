import test from 'node:test'
import assert from 'node:assert/strict'
import { DIFFERENCE_LEVELS, differenceCandidates, differenceAt, markDifference, validDifferenceRound } from './spotDifferences.js'
import { applyDifferencePixels } from './differenceImage.js'
import { restorePuzzleSession } from './videoPuzzle.js'
import { createVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'

const fixture = () => ({ game: 'differences', phase: 'puzzle', levelId: 'easy', seconds: 120, differences: differenceCandidates(5, 16 / 9, () => 0.5).slice(0, 5), found: [], mistakes: 0, moves: 0, watched: 0, deadline: 30000, image: 'data:image/jpeg;base64,abc', aspect: 16 / 9, source: { kind: 'library', title: 'Picture' }, video: { fileName: 'clip.mp4', title: 'Clip' }, interferenceAudio: { fileName: 'sound.m4a', title: 'Sound' } })

test('difference regions stay inside portrait and landscape images without overlapping', () => {
  for (const aspect of [16 / 9, 9 / 16, 1, 4 / 3]) for (const level of DIFFERENCE_LEVELS) {
    const regions = differenceCandidates(level.count, aspect, () => 0.5)
    assert.ok(regions.length >= level.count)
    for (const region of regions) {
      assert.ok(region.x > region.rx && region.x + region.rx < 1)
      assert.ok(region.y > region.ry && region.y + region.ry < 1)
      assert.equal(differenceAt(regions, region.x, region.y).id, region.id)
      for (const other of regions) if (other.id !== region.id) assert.ok(Math.abs(region.x - other.x) > region.rx + other.rx || Math.abs(region.y - other.y) > region.ry + other.ry)
    }
  }
})
test('flat and grayscale images get visible differences; untouched pixels stay identical', () => {
  const width = 240, height = 160
  const regions = fixture().differences
  for (const value of [0, 128, 255]) {
    const pixels = new Uint8ClampedArray(width * height * 4)
    for (let i = 0; i < pixels.length; i += 4) { pixels[i] = pixels[i + 1] = pixels[i + 2] = value; pixels[i + 3] = 255 }
    for (const kind of ['tone', 'color', 'mirror']) {
      const edits = regions.map(region => ({ ...region, kind }))
      const changed = applyDifferencePixels(pixels, width, height, edits)
      assert.deepEqual(changed.slice(0, 4), pixels.slice(0, 4))
      assert.deepEqual(applyDifferencePixels(pixels, width, height, edits), changed)
      for (const region of regions) {
        const i = (Math.round(region.y * height) * width + Math.round(region.x * width)) * 4
        assert.ok(Math.abs(changed[i] - pixels[i]) > 40)
        assert.equal(changed[i + 3], 255)
      }
    }
  }
})
test('hits count once, mistakes cost time, and the last correct hit completes the round', () => {
  let round = fixture()
  const first = round.differences[0]
  round = markDifference(round, first.x, first.y, 1000)
  assert.equal(round.found.length, 1)
  assert.equal(markDifference(round, first.x, first.y, 1000), round)
  round = markDifference(round, 0, 0, 1000)
  assert.equal(round.deadline, 27000)
  assert.equal(round.mistakes, 1)
  for (const region of round.differences.slice(1)) round = markDifference(round, region.x, region.y, 1000)
  assert.equal(round.phase, 'solved')
  assert.equal(round.found.length, 5)
  assert.equal(validDifferenceRound(round), true)
})
test('deadline takes priority over hits and a final mistake can trigger watching', () => {
  const round = fixture(), region = round.differences[0]
  assert.equal(markDifference(round, region.x, region.y, 30000).phase, 'watch')
  assert.equal(markDifference({ ...round, deadline: 3000 }, 0, 0, 0).phase, 'watch')
})
test('restore retains exact differences and found positions; invalid progress is rejected', () => {
  const round = fixture()
  round.found = [round.differences[0].id]
  assert.deepEqual(restorePuzzleSession(JSON.stringify(round), 1000), round)
  assert.equal(restorePuzzleSession(JSON.stringify(round), 40000).phase, 'watch')
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, found: [999] }), 1000), null)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, found: [round.found[0], round.found[0]] }), 1000), null)
  assert.equal(restorePuzzleSession(JSON.stringify({ ...round, phase: 'solved' }), 1000), null)
})
test('global timeout and route selection apply to finding differences', () => {
  const values = new Map([[VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(fixture())]])
  let now = 1000
  const state = createVideoPuzzleSession({ getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) }, () => now)
  assert.equal(state.activeRoute.value, 'spotDifferences')
  now = 40000
  state.checkDeadline()
  assert.equal(state.forcedWatch.value, true)
  assert.equal(JSON.parse(values.get(VIDEO_PUZZLE_STORAGE_KEY)).phase, 'watch')
})
