<template>
  <audio
    ref="audioElement"
    preload="metadata"
    @loadedmetadata="onLoadedMetadata"
    @durationchange="onDurationChange"
    @timeupdate="onTimeUpdate"
    @play="onPlay"
    @pause="onPause"
    @ended="onEnded"
    @error="onMediaError"
  ></audio>
  <section v-if="visible" class="audio-bar" aria-label="音频播放控制">
    <RouterLink to="/audio" class="track" title="打开音频播放页面">
      <span class="disc"><Music2 :size="22" /></span>
      <span class="track-copy"><strong>{{ currentAudio.title }}</strong><small>{{ currentAudio.author || '未知作者' }}</small></span>
    </RouterLink>
    <div class="transport">
      <button type="button" title="上一首" aria-label="上一首" @click="playPrevious"><SkipBack :size="18" /></button>
      <button type="button" class="play" :title="isPlaying ? '暂停' : '播放'" :aria-label="isPlaying ? '暂停' : '播放'" @click="togglePlay">
        <Pause v-if="isPlaying" :size="20" /><Play v-else :size="20" />
      </button>
      <button type="button" title="下一首" aria-label="下一首" @click="playNext"><SkipForward :size="18" /></button>
    </div>
    <div class="seek">
      <input type="range" min="0" :max="duration || 0" step="0.1" :value="currentTime" :disabled="!duration" aria-label="播放进度" @input="seekTo" />
      <small>{{ formatDuration(currentTime) }} / {{ formatDuration(duration) }}</small>
    </div>
    <div class="volume">
      <button type="button" :title="muted ? '取消静音' : '静音'" :aria-label="muted ? '取消静音' : '静音'" @click="toggleMute"><VolumeX v-if="muted || volume === 0" :size="18" /><Volume2 v-else :size="18" /></button>
      <input type="range" min="0" max="1" step="0.01" :value="muted ? 0 : volume" aria-label="音量" @input="changeVolume" />
    </div>
    <select v-model.number="playbackRate" aria-label="播放速度" @change="applyPlaybackRate"><option v-for="rate in playbackRates" :key="rate" :value="rate">{{ rate }}×</option></select>
    <button type="button" title="停止播放并关闭" aria-label="停止播放并关闭" @click="stopPlayback"><X :size="18" /></button>
    <p v-if="errorMessage" role="alert" class="error">{{ errorMessage }}</p>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Music2, Pause, Play, SkipBack, SkipForward, Volume2, VolumeX, X } from '@lucide/vue'
import { useAudioPlayback } from '../composables/useAudioPlayback.js'

const route = useRoute()
const {
  audioElement, currentAudio, currentTime, duration, isPlaying, volume, muted,
  playbackRate, playbackRates, errorMessage, togglePlay, playPrevious, playNext,
  seekTo, changeVolume, toggleMute, applyPlaybackRate, stopPlayback, formatDuration,
  onLoadedMetadata, onDurationChange, onTimeUpdate, onPlay, onPause, onEnded,
  onMediaError, initializePlayback, disposePlayback,
} = useAudioPlayback()
const visible = computed(() => !!currentAudio.value && route.name !== 'audio')
onMounted(initializePlayback)
onBeforeUnmount(disposePlayback)
</script>

<style scoped>
.audio-bar { position: fixed; bottom: 0; left: var(--audio-bar-left, 0px); right: 0; z-index: 45; display: flex; align-items: center; gap: 16px; min-height: 82px; padding: 12px 24px calc(12px + env(safe-area-inset-bottom)); color: #334155; background: rgba(255,255,255,.97); border-top: 1px solid #e2e8f0; box-shadow: 0 -8px 30px #33415512; backdrop-filter: blur(16px); }
.track { display: flex; align-items: center; gap: 12px; width: 220px; min-width: 0; color: inherit; text-decoration: none; }
.disc { display: grid; place-items: center; flex: none; width: 44px; height: 44px; color: #7c3aed; background: #f3e8ff; border-radius: 50%; }
.track-copy { min-width: 0; }
.track strong, .track small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track strong { font-size: 13px; }.track small { margin-top: 4px; color: #94a3b8; font-size: 11px; }
.transport, .volume { display: flex; align-items: center; gap: 6px; }
button { display: grid; place-items: center; flex: none; width: 34px; height: 34px; border: 0; border-radius: 50%; color: #64748b; background: transparent; cursor: pointer; }
button:hover { color: #7c3aed; background: #f3e8ff; }button.play { color: white; background: #7c3aed; width: 40px; height: 40px; }
.seek { flex: 1; min-width: 70px; }.seek small { display: block; margin-top: 4px; text-align: center; color: #94a3b8; font-size: 10px; font-variant-numeric: tabular-nums; }
input { display: block; width: 100%; height: 4px; accent-color: #7c3aed; cursor: pointer; }.volume input { width: 72px; }
select { border: 1px solid #e2e8f0; border-radius: 8px; padding: 5px; color: #64748b; background: white; font-size: 12px; }
.error { position: absolute; bottom: 100%; left: 12px; right: 12px; padding: 10px; border-radius: 8px; background: #fff1f2; color: #be123c; font-size: 12px; }
@media (max-width: 1100px) { .audio-bar { gap: 10px; padding-inline: 16px; }.track { width: 160px; }.volume input { width: 50px; } }
@media (max-width: 600px) { .audio-bar { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 8px; padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); }.track { width: auto; }.seek { grid-row: 2; grid-column: 1 / -1; }.volume { grid-column: 1; grid-row: 3; }.volume input { width: 90px; }select { grid-column: 2; grid-row: 3; }.disc { width: 34px; height: 34px; } }
</style>
