import { consumeNovelSse, parseNovelSseLine } from './sse.js'

function assert(condition, message) {
  if (!condition) throw new Error(message)
}

function fakeResponse(text) {
  const encoder = new TextEncoder()
  const chunks = [encoder.encode(text)]
  let index = 0
  return {
    ok: true,
    status: 200,
    body: {
      getReader() {
        return {
          async read() {
            if (index >= chunks.length) return { done: true, value: undefined }
            return { done: false, value: chunks[index++] }
          },
        }
      },
    },
  }
}

function collect(text) {
  const events = { start: [], delta: [], usage: [], done: [], error: [] }
  return consumeNovelSse(fakeResponse(text), {
    onStart: (payload) => events.start.push(payload),
    onDelta: (textValue, payload) => events.delta.push({ text: textValue, payload }),
    onUsage: (payload) => events.usage.push(payload),
    onDone: (payload) => events.done.push(payload),
    onError: (message, payload) => events.error.push({ message, payload }),
  }).then(() => events)
}

const crlf = await collect(
  'data: {"type":"start","jobId":"j1","chapterId":"c1","model":"grok-4.7"}\r\n\r\n: keep-alive\r\n\r\ndata: {"type":"delta","text":"雾先"}\r\n\r\ndata: {"type":"delta","text":"从河面上站起来。"}\r\n\r\ndata: {"type":"usage","promptTokens":8,"completionTokens":4}\r\n\r\ndata: {"type":"done","jobId":"j1","charCount":9,"status":"draft","finishReason":"stop"}\r\n\r\n',
)
assert(crlf.start.length === 1, 'start event missing')
assert(crlf.delta.map((item) => item.text).join('') === '雾先从河面上站起来。', 'deltas not joined')
assert(crlf.usage[0].promptTokens === 8, 'usage missing')
assert(crlf.done[0].finishReason === 'stop', 'done missing')
assert(crlf.error.length === 0, 'keep-alive should not error')

const errored = await collect(
  'data: {"type":"delta","text":"已写出"}\n\ndata: {"type":"error","message":"xAI 超时，已保存已生成部分。","status":"draft"}\n\n',
)
assert(errored.delta[0].text === '已写出', 'error must keep draft deltas')
assert(errored.error[0].message.includes('已保存'), 'error message missing')
assert(errored.done.length === 0, 'error is not done')

assert(parseNovelSseLine(': keep-alive') === null, 'keep-alive must be skipped')
assert(parseNovelSseLine('data: {"type":"delta","text":"雨"}').text === '雨', 'single data line')

console.log('sse.selftest ok')
