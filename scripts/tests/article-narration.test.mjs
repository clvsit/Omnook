import assert from 'node:assert/strict'
import test from 'node:test'
import { chunkNarrationText, narrationLanguage, prepareNarrationText } from '../../src/composables/articleNarration.js'
import { createArticleVoice, requestNarrationClip } from '../../src/composables/articleVoice.js'

test('narration text drops code, images, and bare links', () => {
  const text = prepareNarrationText([
    '# 标题',
    '',
    '正文见 [说明](https://example.com/a)。',
    '',
    '![封面](cover.png)',
    'https://example.com/only',
    '',
    '```',
    'code()',
    '```',
    '',
    '    indented()',
    '',
    '> 引用保留',
  ].join('\n'))
  assert.match(text, /^标题/)
  assert.match(text, /正文见 说明。/)
  assert.match(text, /引用保留/)
  assert.doesNotMatch(text, /code\(|indented|cover\.png|example\.com/)
})

test('chunks break on sentence boundaries and stay within the limit', () => {
  const chunks = chunkNarrationText('甲。乙。丙。', 2)
  assert.deepEqual(chunks, ['甲。', '乙。', '丙。'])
  const long = chunkNarrationText('甲乙丙丁', 2)
  assert.deepEqual(long, ['甲乙', '丙丁'])
})

test('language follows the text being read', () => {
  assert.equal(narrationLanguage('这是一段中文文章，用来朗读。'), 'Chinese')
  assert.equal(narrationLanguage('This is an English paragraph for narration.'), 'English')
  assert.equal(narrationLanguage('これは日本語の文章です。続きもあります。'), 'Japanese')
})

function deferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

function fakeAudio() {
  const listeners = {}
  return {
    src: '',
    paused: true,
    play() {
      this.paused = false
      return Promise.resolve()
    },
    pause() {
      this.paused = true
    },
    load() {},
    removeAttribute(name) {
      if (name === 'src') this.src = ''
    },
    addEventListener(name, fn) {
      listeners[name] = fn
    },
    removeEventListener(name) {
      delete listeners[name]
    },
    emit(name) {
      listeners[name]?.()
    },
  }
}

async function settle() {
  await new Promise(resolve => setTimeout(resolve, 0))
  await new Promise(resolve => setTimeout(resolve, 0))
}

test('a narration clip asks the local voice service not to store the file', async () => {
  const calls = []
  const clip = await requestNarrationClip({
    text: '你好，这是正文。',
    speaker: 'Vivian',
    instruct: '平稳地朗读',
    fetchImpl: async (url, options) => {
      calls.push({ url, body: JSON.parse(options.body) })
      return { ok: true, json: async () => ({ success: true, data: { audioData: 'data:audio/wav;base64,qq' } }) }
    },
  })
  assert.equal(clip, 'data:audio/wav;base64,qq')
  assert.equal(calls[0].body.persist, false)
  assert.equal(calls[0].body.language, 'Chinese')
  assert.equal(calls[0].body.speaker, 'Vivian')
  assert.match(calls[0].url, /\/api\/tts\/generate$/)
})

test('playback starts on the first clip and prefetches the next without saving files', async () => {
  const audio = fakeAudio()
  const gates = []
  const requests = []
  let modelLoads = 0
  const voice = createArticleVoice({
    ensureModel: async () => {
      modelLoads += 1
    },
    generate: ({ text, speaker, instruct, signal }) => {
      requests.push({ text, speaker, instruct, persistSeen: signal })
      const gate = deferred()
      gates.push(gate)
      return gate.promise
    },
    createAudio: () => audio,
    chunkLimit: 8,
  })
  voice.speakerId.value = 'Ryan'
  voice.instruct.value = '平稳地朗读'
  const running = voice.start('Hello. World.')
  await settle()
  assert.equal(voice.status.value, 'generating')
  assert.equal(modelLoads, 1)
  assert.equal(requests.length, 1)
  assert.equal(requests[0].speaker, 'Ryan')
  assert.equal(requests[0].instruct, '平稳地朗读')
  gates[0].resolve('data:audio/wav;base64,one')
  await settle()
  assert.equal(voice.status.value, 'playing')
  assert.equal(audio.src, 'data:audio/wav;base64,one')
  assert.equal(requests.length, 2)
  assert.equal(voice.message.value, '正在播放 1/2')
  voice.pause()
  assert.equal(voice.status.value, 'paused')
  assert.equal(audio.paused, true)
  voice.resume()
  assert.equal(audio.paused, false)
  audio.emit('ended')
  await settle()
  assert.equal(voice.status.value, 'generating')
  gates[1].resolve('data:audio/wav;base64,two')
  await settle()
  assert.equal(audio.src, 'data:audio/wav;base64,two')
  audio.emit('ended')
  await running
  assert.equal(voice.status.value, 'idle')
  assert.equal(voice.message.value, '')
})

test('a missing voice service is reported and does not throw', async () => {
  const voice = createArticleVoice({
    ensureModel: async () => {
      throw new Error('语音服务没有启动')
    },
    createAudio: fakeAudio,
  })
  await voice.start('可以朗读的正文。')
  assert.equal(voice.status.value, 'error')
  assert.equal(voice.message.value, '语音服务没有启动')
})

test('stopping cancels the clip that is still generating', async () => {
  let signal
  const gate = deferred()
  const voice = createArticleVoice({
    ensureModel: async () => {},
    generate: ({ signal: current }) => {
      signal = current
      return gate.promise
    },
    createAudio: fakeAudio,
  })
  const running = voice.start('可以朗读的正文。')
  await settle()
  assert.equal(voice.status.value, 'generating')
  voice.stop()
  gate.reject(Object.assign(new Error('aborted'), { name: 'AbortError' }))
  await running
  assert.equal(signal.aborted, true)
  assert.equal(voice.status.value, 'idle')
})
