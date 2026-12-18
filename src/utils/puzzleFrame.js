export function encodePuzzleFrame(source, width, height) {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) throw new Error('无法读取画面尺寸。')
  if (width / height > 20 || height / width > 20) throw new Error('图片比例过于狭长，请裁剪后再使用。')
  const canvas = document.createElement('canvas')
  const scale = Math.min(1, 2560 / Math.max(width, height))
  canvas.width = Math.max(1, Math.round(width * scale))
  canvas.height = Math.max(1, Math.round(height * scale))
  const context = canvas.getContext('2d', { alpha: false })
  if (!context) throw new Error('浏览器暂时无法处理图片，请重新加载。')
  function render() {
    context.imageSmoothingEnabled = true
    context.imageSmoothingQuality = 'high'
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.drawImage(source, 0, 0, canvas.width, canvas.height)
    return canvas.toDataURL('image/jpeg', 0.96)
  }
  let image = render()
  while (image.length > 1_500_000 && Math.max(canvas.width, canvas.height) > 1280) {
    const nextScale = Math.max(1280 / Math.max(canvas.width, canvas.height), 0.85)
    canvas.width = Math.max(1, Math.round(canvas.width * nextScale))
    canvas.height = Math.max(1, Math.round(canvas.height * nextScale))
    image = render()
  }
  return { image, width: canvas.width, height: canvas.height, aspect: canvas.width / canvas.height }
}
