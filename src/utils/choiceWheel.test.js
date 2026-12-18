import test from 'node:test'
import assert from 'node:assert/strict'
import { advanceSpin, angleDelta, makeSegments, releaseVelocity, selectedSegment } from './choiceWheel.js'

test('weights determine sector sizes and disabled options are excluded', () => {
  const segments = makeSegments([{ label: 'A', weight: 1 }, { label: 'B', weight: 3 }, { label: 'C', weight: 0 }, { label: ' ', weight: 4 }])
  assert.deepEqual(segments.map(s => [s.start, s.end]), [[0, 90], [90, 360]])
  assert.equal(selectedSegment(segments, -45).label, 'A')
  assert.equal(selectedSegment(segments, -90).label, 'B')
  assert.equal(selectedSegment(segments, 360).label, 'A')
  assert.equal(selectedSegment(segments, 45).label, 'B')
  assert.equal(selectedSegment([], 0), null)
})

test('drag crosses the angle seam in either direction without jumping', () => {
  assert.equal(angleDelta(179, -179), 2)
  assert.equal(angleDelta(-179, 179), -2)
})

test('release uses recent motion, ignores stale gestures, and caps speed', () => {
  assert.equal(releaseVelocity([{ time: 0, angle: 0 }, { time: 100, angle: 60 }], 100), 600)
  assert.equal(releaseVelocity([{ time: 0, angle: 0 }, { time: 100, angle: 60 }], 300), 0)
  assert.equal(releaseVelocity([{ time: 0, angle: 0 }, { time: 100, angle: -1000 }], 100), -1440)
})

test('friction produces the same result at different frame rates in both directions', () => {
  for (const speed of [900, -900]) {
    const once = advanceSpin(15, speed, 1)
    let frames = { rotation: 15, velocity: speed }
    for (let i = 0; i < 120; i++) frames = advanceSpin(frames.rotation, frames.velocity, 1 / 120)
    assert.ok(Math.abs(once.rotation - frames.rotation) < 1e-9)
    assert.ok(Math.abs(once.velocity - frames.velocity) < 1e-9)
    assert.ok(Math.abs(once.velocity) < Math.abs(speed))
  }
})
