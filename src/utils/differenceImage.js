import { differenceCandidates } from './spotDifferences.js'

const clamp = value => Math.max(0, Math.min(255, value))
function bounds(region, width, height) {
  return { left: Math.max(0, Math.floor((region.x - region.rx) * width)), right: Math.min(width - 1, Math.ceil((region.x + region.rx) * width)), top: Math.max(0, Math.floor((region.y - region.ry) * height)), bottom: Math.min(height - 1, Math.ceil((region.y + region.ry) * height)) }
}
function textureScore(pixels, width, height, region) {
  const box = bounds(region, width, height)
  let sum = 0, square = 0, count = 0
  for (let y = box.top; y <= box.bottom; y += 3) for (let x = box.left; x <= box.right; x += 3) {
    const i = (y * width + x) * 4
    const value = (pixels[i] + pixels[i + 1] + pixels[i + 2]) / 3
    sum += value; square += value * value; count++
  }
  return count ? Math.sqrt(Math.max(0, square / count - (sum / count) ** 2)) : 0
}

// Localized, feathered image edits. Unchanged pixels remain identical to the decoded original.
export function applyDifferencePixels(original, width, height, regions) {
  const output = new Uint8ClampedArray(original)
  for (const region of regions) {
    const box = bounds(region, width, height)
    const cx = region.x * width, cy = region.y * height
    const rx = region.rx * width, ry = region.ry * height
    let sum = 0, samples = 0
    for (let y = box.top; y <= box.bottom; y += 3) for (let x = box.left; x <= box.right; x += 3) {
      const i = (y * width + x) * 4
      sum += (original[i] + original[i + 1] + original[i + 2]) / 3; samples++
    }
    const shift = sum / Math.max(1, samples) > 135 ? -78 : 78
    for (let y = box.top; y <= box.bottom; y++) for (let x = box.left; x <= box.right; x++) {
      const distance = Math.hypot((x - cx) / rx, (y - cy) / ry)
      if (distance >= 1) continue
      const blend = Math.min(1, (1 - distance) / 0.22)
      const i = (y * width + x) * 4
      let target
      if (region.kind === 'mirror') {
        const reflected = Math.max(0, Math.min(width - 1, Math.round(2 * cx - x)))
        const j = (y * width + reflected) * 4
        target = [original[j], original[j + 1], original[j + 2]]
      } else if (region.kind === 'color') target = [original[i + 2], original[i], original[i + 1]]
      else target = [clamp(original[i] + shift), clamp(original[i + 1] + shift), clamp(original[i + 2] + shift)]
      // Flat, grayscale or symmetric areas must still produce a visible difference.
      const change = target.reduce((total, value, channel) => total + Math.abs(value - original[i + channel]), 0) / 3
      if (change < 35) target = [clamp(original[i] + shift), clamp(original[i + 1] + shift), clamp(original[i + 2] + shift)]
      for (let channel = 0; channel < 3; channel++) output[i + channel] = original[i + channel] * (1 - blend) + target[channel] * blend
    }
  }
  return output
}

export async function renderDifferenceImage(imageUrl, regions = null, count = 5, random = Math.random) {
  const image = new Image()
  image.src = imageUrl
  await image.decode()
  const canvas = document.createElement('canvas')
  canvas.width = image.naturalWidth
  canvas.height = image.naturalHeight
  const context = canvas.getContext('2d', { willReadFrequently: true })
  if (!context) throw new Error('浏览器无法生成差异图，请重试。')
  context.drawImage(image, 0, 0)
  const data = context.getImageData(0, 0, canvas.width, canvas.height)
  const chosen = regions || differenceCandidates(count, canvas.width / canvas.height, random)
    .map(region => ({ region, score: (textureScore(data.data, canvas.width, canvas.height, region) + 8) * (0.4 + random()) }))
    .sort((a, b) => b.score - a.score).slice(0, count).map(item => item.region)
  const changed = applyDifferencePixels(data.data, canvas.width, canvas.height, chosen)
  context.putImageData(new ImageData(changed, canvas.width, canvas.height), 0, 0)
  return { image: canvas.toDataURL('image/png'), regions: chosen }
}
