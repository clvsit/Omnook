export const normalizeAngle = angle => ((angle % 360) + 360) % 360
export const angleDelta = (from, to) => normalizeAngle(to - from + 180) - 180

export function makeSegments(options) {
  const available = options.filter(item => item.label.trim() && Number.isFinite(Number(item.weight)) && Number(item.weight) > 0)
  const total = available.reduce((sum, item) => sum + Number(item.weight), 0)
  let start = 0
  return available.map((item, index) => {
    const end = index === available.length - 1 ? 360 : start + Number(item.weight) / total * 360
    const segment = { ...item, start, end, share: Number(item.weight) / total }
    start = end
    return segment
  })
}

export function selectedSegment(segments, rotation) {
  const angle = normalizeAngle(-rotation)
  return segments.find(item => angle >= item.start && angle < item.end) || null
}

// Exponential friction integrated over time keeps the motion independent of frame rate.
export function advanceSpin(rotation, velocity, seconds, friction = 0.65) {
  const decay = Math.exp(-friction * seconds)
  return { rotation: rotation + velocity * (1 - decay) / friction, velocity: velocity * decay }
}

export function releaseVelocity(samples, now) {
  const recent = samples.filter(sample => now - sample.time <= 120)
  if (recent.length < 2) return 0
  const first = recent[0]
  const last = recent[recent.length - 1]
  const elapsed = last.time - first.time
  return elapsed > 10 ? Math.max(-1440, Math.min(1440, (last.angle - first.angle) / elapsed * 1000)) : 0
}
