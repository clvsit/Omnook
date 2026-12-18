import { ref } from 'vue'
import { ttsUrl } from '../api/client.js'
import { chunkNarrationText, narrationLanguage, prepareNarrationText, VOICE_INSTRUCTS, VOICE_SPEAKERS } from './articleNarration.js'

const SILENT_WAV = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA='

async function readJson(response) {
  return response.json().catch(() => ({}))
}

export async function ensureNarrationModel(signal, fetchImpl = fetch) {
  let response
  try {
    response = await fetchImpl(ttsUrl('/api/tts/model/status'), { signal })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new Error('语音服务没有启动')
  }
  if (!response.ok) throw new Error('语音服务没有启动')
  const status = await readJson(response)
  if (status?.data?.model_loaded) return
  let load
  try {
    load = await fetchImpl(ttsUrl('/api/tts/model/load'), { method: 'POST', signal })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new Error('语音服务没有启动')
  }
  const body = await readJson(load)
  if (!load.ok || body.success === false) throw new Error(body.error || '语音模型加载失败')
}

export async function requestNarrationClip({ text, speaker, instruct, signal, fetchImpl = fetch }) {
  let response
  try {
    response = await fetchImpl(ttsUrl('/api/tts/generate'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        language: narrationLanguage(text),
        speaker,
        instruct,
        persist: false,
      }),
      signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new Error('语音服务没有启动')
  }
  const body = await readJson(response)
  if (!response.ok || body.success === false) throw new Error(body.error || '语音生成失败')
  if (!body.data?.audioData) throw new Error('语音生成没有返回音频')
  return body.data.audioData
}

export function createArticleVoice({
  ensureModel = ensureNarrationModel,
  generate = requestNarrationClip,
  createAudio = () => new Audio(),
  chunkLimit = 700,
} = {}) {
  const status = ref('idle')
  const message = ref('')
  const index = ref(0)
  const total = ref(0)
  const speakerId = ref('Vivian')
  const instruct = ref(VOICE_INSTRUCTS[0])
  const speakers = ref(VOICE_SPEAKERS.slice())

  let token = 0
  let stopped = true
  let abortController = null
  let audio = null
  let wake = null
  let sessionSpeaker = speakerId.value
  let sessionInstruct = instruct.value

  function ensureAudio() {
    if (!audio) audio = createAudio()
    return audio
  }

  function releaseAudio() {
    if (!audio) return
    audio.pause?.()
    audio.removeAttribute?.('src')
    audio.src = ''
    audio.load?.()
  }

  function invalidate() {
    token += 1
    stopped = true
    abortController?.abort()
    abortController = null
    const finish = wake
    wake = null
    releaseAudio()
    finish?.()
  }

  function stop() {
    invalidate()
    status.value = 'idle'
    message.value = ''
    index.value = 0
    total.value = 0
  }

  function reportError(text) {
    invalidate()
    status.value = 'error'
    message.value = text
    index.value = 0
    total.value = 0
  }

  function fail(text) {
    stopped = true
    abortController?.abort()
    abortController = null
    releaseAudio()
    status.value = 'error'
    message.value = text || '语音生成失败'
  }

  function unlock(player) {
    player.src = SILENT_WAV
    const pending = player.play?.()
    pending?.then?.(() => {
      if (player.src === SILENT_WAV) player.pause?.()
    })?.catch?.(() => {})
  }

  function waitUntilDone(player, myToken) {
    return new Promise((resolve) => {
      const finish = () => {
        player.removeEventListener?.('ended', onEnded)
        player.removeEventListener?.('error', onError)
        if (wake === finish) wake = null
        resolve()
      }
      const onEnded = () => finish()
      const onError = () => {
        if (token !== myToken || stopped) {
          finish()
          return
        }
        fail('无法播放这段语音')
        finish()
      }
      wake = finish
      player.addEventListener?.('ended', onEnded)
      player.addEventListener?.('error', onError)
      if (stopped || token !== myToken) finish()
    })
  }

  async function pump(chunks, myToken) {
    try {
      await ensureModel(abortController.signal)
    } catch (error) {
      if (stopped || token !== myToken || error?.name === 'AbortError') return
      fail(error.message || '语音模型加载失败')
      return
    }
    if (stopped || token !== myToken) return

    let prefetch = null
    let prefetchError = null
    const requestClip = (text) => generate({
      text,
      speaker: sessionSpeaker,
      instruct: sessionInstruct,
      signal: abortController.signal,
    }).catch((error) => {
      if (error?.name === 'AbortError' || abortController?.signal?.aborted) return null
      prefetchError = error
      return null
    })

    for (let cursor = 0; cursor < chunks.length; cursor += 1) {
      if (stopped || token !== myToken) return
      index.value = cursor + 1
      status.value = 'generating'
      message.value = `正在生成 ${index.value}/${total.value}`
      const pending = prefetch || requestClip(chunks[cursor])
      prefetch = null
      const clip = await pending
      if (prefetchError) {
        const error = prefetchError
        prefetchError = null
        if (stopped || token !== myToken) return
        fail(error.message || '语音生成失败')
        return
      }
      if (!clip || stopped || token !== myToken) return
      if (cursor + 1 < chunks.length) prefetch = requestClip(chunks[cursor + 1])

      const player = ensureAudio()
      player.src = clip
      status.value = 'playing'
      message.value = `正在播放 ${index.value}/${total.value}`
      const done = waitUntilDone(player, myToken)
      try {
        await player.play()
      } catch (error) {
        if (!(stopped || token !== myToken || error?.name === 'AbortError')) fail('无法播放这段语音')
        wake?.()
        return
      }
      await done
      if (status.value === 'error' || stopped || token !== myToken) return
    }

    if (!stopped && token === myToken) {
      status.value = 'idle'
      message.value = ''
      index.value = 0
      total.value = 0
    }
  }

  function start(raw) {
    invalidate()
    const chunks = chunkNarrationText(prepareNarrationText(raw), chunkLimit)
    if (!chunks.length) {
      status.value = 'error'
      message.value = '这篇没有可以朗读的正文'
      index.value = 0
      total.value = 0
      return Promise.resolve()
    }
    sessionSpeaker = speakerId.value
    sessionInstruct = instruct.value
    stopped = false
    const myToken = ++token
    abortController = new AbortController()
    total.value = chunks.length
    index.value = 1
    status.value = 'loading'
    message.value = '正在准备语音模型'
    unlock(ensureAudio())
    return pump(chunks, myToken)
  }

  function pause() {
    if (status.value !== 'playing' || !audio) return
    audio.pause?.()
    status.value = 'paused'
    message.value = `已暂停 ${index.value}/${total.value}`
  }

  function resume() {
    if (status.value !== 'paused' || !audio) return
    status.value = 'playing'
    message.value = `正在播放 ${index.value}/${total.value}`
    audio.play?.()?.catch?.(() => {
      if (status.value === 'playing') fail('无法播放这段语音')
    })
  }

  async function loadSpeakers(fetchImpl = fetch) {
    try {
      const response = await fetchImpl(ttsUrl('/api/tts/speakers'))
      const body = await readJson(response)
      if (response.ok && body.success && Array.isArray(body.data) && body.data.length) speakers.value = body.data
    } catch {
      // Keep the built-in roster when the voice service is offline.
    }
  }

  return {
    status,
    message,
    index,
    total,
    speakerId,
    instruct,
    speakers,
    instructs: VOICE_INSTRUCTS,
    start,
    pause,
    resume,
    stop,
    reportError,
    loadSpeakers,
  }
}
