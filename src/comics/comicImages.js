import { mediaUrl } from '../api/client.js'

export function comicImageUrl(image, kind = 'preview') {
  const version = image.imageVersion ? `?v=${encodeURIComponent(image.imageVersion)}` : ''
  return mediaUrl(`/api/image/${encodeURIComponent(image.id)}/${kind}${version}`)
}

export const textKinds = {
  dialogue: '对话',
  narration: '旁白',
  effect: '拟声',
  other: '其他',
}

export function moveItem(items, from, to) {
  if (from < 0 || to < 0 || from >= items.length || to >= items.length || from === to) return
  items.splice(to, 0, items.splice(from, 1)[0])
}
