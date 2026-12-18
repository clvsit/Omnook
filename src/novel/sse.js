/** Parse Novel Studio SSE. Do not reuse the ASR consumeLine parser. */

export function parseNovelSseLine(line, handlers = {}) {
  const raw = String(line || '').replace(/\r$/, '')
  if (!raw || raw.startsWith(':')) return null
  if (!raw.startsWith('data:')) return null
  const payloadText = raw.slice(5).trim()
  if (!payloadText) return null
  let payload
  try {
    payload = JSON.parse(payloadText)
  } catch {
    return null
  }
  if (!payload || typeof payload !== 'object') return null
  dispatchNovelSse(payload, handlers)
  return payload
}

export function dispatchNovelSse(payload, handlers = {}) {
  switch (payload.type) {
    case 'start':
      handlers.onStart?.(payload)
      break
    case 'delta':
      handlers.onDelta?.(payload.text || '', payload)
      break
    case 'usage':
      handlers.onUsage?.(payload)
      break
    case 'done':
      handlers.onDone?.(payload)
      break
    case 'error':
      handlers.onError?.(payload.message || '生成失败。', payload)
      break
    default:
      break
  }
}

export async function consumeNovelSse(response, handlers = {}) {
  if (!response || !response.body) {
    handlers.onError?.('生成流不可用。', { type: 'error', message: '生成流不可用。' })
    return
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
      let index
      while ((index = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, index)
        buffer = buffer.slice(index + 1)
        parseNovelSseLine(line, handlers)
      }
    }
    if (buffer.trim()) parseNovelSseLine(buffer, handlers)
  } catch (err) {
    if (err && (err.name === 'AbortError' || err.code === 'ABORT_ERR')) {
      handlers.onDone?.({ type: 'done', status: 'draft', reason: 'cancelled', finishReason: 'cancelled' })
      return
    }
    throw err
  }
}
