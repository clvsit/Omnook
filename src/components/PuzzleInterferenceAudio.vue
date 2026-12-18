<template>
  <audio v-if="source" ref="player" class="puzzle-interference-audio" :src="source" autoplay loop preload="auto" @loadeddata="play" @play="playing = true; blocked = false" @pause="playing = false" @error="error = true" />
  <div v-if="source" class="interference-status" :class="{ 'difference-audio-ready': ['spotDifferences', 'waterSort', 'memoryMatch'].includes(route.name) && playing && !blocked && !error }" role="status">
    <Volume2 :size="16" aria-hidden="true" />
    <span v-if="error">干扰音频加载失败</span>
    <template v-else>
      <span>{{ playing ? session.interferenceAudio ? '音频库循环干扰中' : '视频原声循环干扰中' : blocked ? '点击启用干扰音' : '正在准备干扰音…' }}</span>
      <button v-if="blocked" type="button" @click="play">启用声音</button>
    </template>
    <button v-if="error" type="button" @click="retry">重试</button>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Volume2 } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { mediaUrl } from '../api/client.js'
import { useVideoPuzzleSession } from '../composables/useVideoPuzzleSession.js'
import { useAudioPlayback } from '../composables/useAudioPlayback.js'

const { session, interferenceSuspended } = useVideoPuzzleSession()
const route = useRoute()
const backgroundAudio = useAudioPlayback()
const player = ref(null)
const playing = ref(false)
const blocked = ref(false)
const error = ref(false)
const source = computed(() => {
  if (session.value?.phase !== 'puzzle' || interferenceSuspended.value) return ''
  return session.value.interferenceAudio
    ? mediaUrl(`/api/audio/file/${encodeURIComponent(session.value.interferenceAudio.fileName)}`)
    : mediaUrl(`/api/video/file/${encodeURIComponent(session.value.video.fileName)}`)
})
let version = 0

async function play() {
  const element = player.value
  if (!source.value || !element) return
  const attemptVersion = version
  element.volume = 0.65
  element.muted = false
  try {
    await element.play()
    if (attemptVersion === version) { blocked.value = false; error.value = false }
  } catch (reason) {
    if (attemptVersion !== version || !source.value) return
    if (reason.name === 'NotAllowedError') blocked.value = true
    else if (reason.name !== 'AbortError') error.value = true
  }
}
function release(element) {
  if (!element) return
  element.pause()
  element.removeAttribute('src')
  element.load()
}
function retry() { error.value = false; player.value?.load(); play() }
watch(source, async (next, previous) => {
  version++
  const currentVersion = version
  playing.value = false
  blocked.value = false
  error.value = false
  if (previous) release(player.value)
  if (!next) return
  backgroundAudio.audioElement.value?.pause()
  await nextTick()
  if (currentVersion === version) play()
}, { immediate: true, flush: 'pre' })
onBeforeUnmount(() => { version++; release(player.value) })
</script>

<style scoped>
.puzzle-interference-audio { display: none; }
.interference-status.difference-audio-ready { display: none; }
.interference-status { position: fixed; bottom: max(16px, env(safe-area-inset-bottom)); right: 16px; z-index: 30; display: flex; align-items: center; gap: 8px; max-width: calc(100vw - 32px); padding: 10px 14px; border: 1px solid #ddd6fe; border-radius: 10px; background: #fff; color: #4f46e5; font-size: 12px; line-height: 1.7; }
.interference-status button { border: 1px solid #c4b5fd; border-radius: 6px; padding: 3px 8px; color: #4f46e5; background: #f5f3ff; cursor: pointer; white-space: nowrap; }
.interference-status button:focus-visible { outline: 3px solid #8178ed; outline-offset: 2px; }
@media (max-width: 480px) { .interference-status { right: 12px; bottom: max(12px, env(safe-area-inset-bottom)); max-width: calc(100vw - 24px); font-size: 11px; } }
</style>
