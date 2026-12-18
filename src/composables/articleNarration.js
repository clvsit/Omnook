/** Turn article markdown into speakable chunks for the local TTS service. */

export const NARRATION_CHUNK_LIMIT = 700

export const VOICE_SPEAKERS = [
  { id: 'Serena', name: '苏瑶 Serena', gender: 'female', language: 'Chinese' },
  { id: 'Uncle_Fu', name: '福伯 Uncle Fu', gender: 'male', language: 'Chinese' },
  { id: 'Vivian', name: '十三 Vivian', gender: 'female', language: 'Chinese' },
  { id: 'Aiden', name: '艾登 Aiden', gender: 'male', language: 'English' },
  { id: 'Ryan', name: '甜茶 Ryan', gender: 'male', language: 'English' },
  { id: 'Ono_Anna', name: '小野杏 Ono Anna', gender: 'female', language: 'Japanese' },
  { id: 'Sohee', name: '素熙 Sohee', gender: 'female', language: 'Korean' },
  { id: 'Dylan', name: '晓东 Dylan', gender: 'male', language: 'Chinese' },
  { id: 'Eric', name: '程川 Eric', gender: 'male', language: 'Chinese' },
]

export const VOICE_INSTRUCTS = ['平稳地朗读', '温柔自然地表达', '专业沉稳地播报', '富有感情地朗读']

export function prepareNarrationText(source) {
  let text = String(source || '').replace(/\r\n/g, '\n')
  text = text.replace(/```[\s\S]*?```/g, '\n')
  const kept = []
  for (const line of text.split('\n')) {
    const trimmed = line.trim()
    if (!trimmed) {
      kept.push('')
      continue
    }
    if (/^(?: {4}|\t)/.test(line)) continue
    if (/^!\[[^\]]*]\([^)]+\)$/.test(trimmed)) continue
    if (/^https?:\/\/\S+$/i.test(trimmed)) continue
    if (/^[-*_]{3,}$/.test(trimmed)) continue
    kept.push(line)
  }
  text = kept.join('\n')
  text = text.replace(/!\[[^\]]*]\([^)]+\)/g, '')
  text = text.replace(/\[([^\]]+)]\([^)]+\)/g, '$1')
  text = text.replace(/`([^`]+)`/g, '$1')
  text = text.replace(/^#{1,6}\s+/gm, '')
  text = text.replace(/^>\s?/gm, '')
  text = text.replace(/[*_~]{1,3}([^*_~]+)[*_~]{1,3}/g, '$1')
  text = text.replace(/<[^>]+>/g, '')
  text = text.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n')
  return text.trim()
}

export function chunkNarrationText(text, limit = NARRATION_CHUNK_LIMIT) {
  const parts = String(text || '').split(/(?<=[。！？.!?])|\n+/).map(part => part.trim()).filter(Boolean)
  const chunks = []
  let buffer = ''
  const push = (value) => {
    const trimmed = value.trim()
    if (trimmed) chunks.push(trimmed)
  }
  for (const part of parts) {
    if (buffer && buffer.length + part.length > limit) {
      push(buffer)
      buffer = ''
    }
    let rest = part
    while (rest.length > limit) {
      push(rest.slice(0, limit))
      rest = rest.slice(limit)
    }
    buffer += rest
  }
  push(buffer)
  return chunks
}

export function narrationLanguage(text) {
  const sample = String(text || '')
  const cjk = (sample.match(/[\u3400-\u9fff]/g) || []).length
  const kana = (sample.match(/[\u3040-\u30ff]/g) || []).length
  const hangul = (sample.match(/[\uac00-\ud7af]/g) || []).length
  if (kana >= 8 && kana > cjk && kana >= hangul) return 'Japanese'
  if (hangul >= 8 && hangul > cjk && hangul > kana) return 'Korean'
  if (cjk >= 8 || (cjk > 0 && cjk / Math.max(sample.length, 1) >= 0.15)) return 'Chinese'
  return 'English'
}
