<template>
  <main v-if="forcedWatch" class="global-watch-gate" aria-label="全站强制观看任务">
    <p class="global-watch-message" role="status">全站观看任务 · 完整观看，或通过惩罚转盘提前退出</p>
    <VideoPuzzleChallenge />
    <PenaltyExitWheel />
  </main>
  <template v-else>
    <AppShell />
    <AppDialog />
  </template>
  <PuzzleInterferenceAudio />
</template>

<script setup>
import AppDialog from './components/AppDialog.vue'
import AppShell from './layout/AppShell.vue'
import VideoPuzzleChallenge from './components/VideoPuzzleChallenge.vue'
import PenaltyExitWheel from './components/PenaltyExitWheel.vue'
import PuzzleInterferenceAudio from './components/PuzzleInterferenceAudio.vue'
import { onBeforeUnmount, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useVideoPuzzleSession } from './composables/useVideoPuzzleSession.js'
import { useAudioPlayback } from './composables/useAudioPlayback.js'

const { forcedWatch, activeRoute, checkDeadline, onStorage } = useVideoPuzzleSession()
const router = useRouter()
const audio = useAudioPlayback()
let timer
watch(forcedWatch, locked => {
  if (!locked) return
  audio.audioElement.value?.pause()
  if (router.currentRoute.value.name !== activeRoute.value) router.replace({ name: activeRoute.value })
}, { immediate: true })
onMounted(() => {
  checkDeadline()
  timer = window.setInterval(checkDeadline, 250)
  window.addEventListener('storage', onStorage)
  document.addEventListener('visibilitychange', checkDeadline)
})
onBeforeUnmount(() => {
  clearInterval(timer)
  window.removeEventListener('storage', onStorage)
  document.removeEventListener('visibilitychange', checkDeadline)
})
</script>

<style scoped>
.global-watch-gate { min-height: 100vh; padding: 24px clamp(16px, 4vw, 56px) 40px; background: #f7f8fc; }
.global-watch-message { max-width: 1320px; margin: 0 auto 24px; padding-bottom: 16px; border-bottom: 1px solid #e6e7ed; color: #4f46e5; font-size: 14px; font-weight: 700; line-height: 1.8; }
</style>
