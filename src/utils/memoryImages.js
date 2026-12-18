import { mediaUrl } from '../api/client.js'

export async function memoryImageSnapshots(images, signal, onProgress = () => {}) {
  const snapshots = Array(images.length)
  let cursor = 0, finished = 0
  const budget = Math.floor(1_100_000 / images.length)
  async function worker() {
    while (cursor < images.length) {
      const index = cursor++, item = images[index]
      if (signal.aborted) throw new Error('图片读取已取消。')
      const image = new Image()
      image.crossOrigin = 'anonymous'
      image.src = mediaUrl(`/api/image/${encodeURIComponent(item.id)}/preview?v=${encodeURIComponent(item.imageVersion || '')}`)
      await image.decode()
      if (signal.aborted) throw new Error('图片读取已取消。')
      const canvas = document.createElement('canvas')
      const scale = Math.min(1, 480 / Math.max(image.naturalWidth, image.naturalHeight))
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale))
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale))
      const context = canvas.getContext('2d', { alpha: false })
      if (!context) throw new Error('浏览器无法处理图片，请重新加载。')
      function render() {
        context.imageSmoothingEnabled = true
        context.imageSmoothingQuality = 'high'
        context.fillStyle = 'white'
        context.fillRect(0, 0, canvas.width, canvas.height)
        context.drawImage(image, 0, 0, canvas.width, canvas.height)
        return canvas.toDataURL('image/jpeg', 0.9)
      }
      let encoded = render()
      while (encoded.length > budget && Math.max(canvas.width, canvas.height) > 160) {
        canvas.width = Math.max(1, Math.round(canvas.width * 0.82))
        canvas.height = Math.max(1, Math.round(canvas.height * 0.82))
        encoded = render()
      }
      snapshots[index] = { id: item.id, title: item.title || item.originalName || '未命名图片', image: encoded }
      image.src = ''
      onProgress(++finished, images.length)
    }
  }
  await Promise.all(Array.from({ length: Math.min(3, images.length) }, worker))
  if (new Set(snapshots.map(item => item.image)).size !== images.length) throw new Error('抽到的图片中存在内容相同的图片，请整理目录或重新抽取，避免无法区分卡牌。')
  return snapshots
}
