<template>
  <div class="watch-challenge">
    <div v-if="loading" class="flex min-h-[480px] items-center justify-center rounded-3xl border border-white/70 bg-white/85 shadow-xl shadow-cyan-100/50">
      <div class="text-center">
        <span class="loading loading-spinner loading-lg text-cyan-500"></span>
        <p class="mt-4 text-sm font-semibold text-slate-500">正在读取视频库…</p>
      </div>
    </div>

    <div v-else-if="errorMessage" class="flex min-h-[400px] items-center justify-center rounded-3xl border border-rose-100 bg-white/90 p-8 text-center shadow-xl shadow-rose-100/40">
      <div>
        <span class="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-50 text-2xl">!</span>
        <h2 class="mt-4 text-lg font-bold text-slate-800">暂时无法开始观看挑战</h2>
        <p class="mt-2 text-sm text-slate-500">{{ errorMessage }}</p>
        <button type="button" class="mt-5 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-bold text-white" @click="loadVideos">重新加载</button>
      </div>
    </div>

    <div v-else-if="!started" class="rounded-3xl border border-white/80 bg-white/90 p-6 shadow-xl shadow-cyan-100/50 backdrop-blur md:p-9">
      <div class="grid gap-8 xl:grid-cols-[minmax(0,1fr)_360px] xl:items-center">
        <div>
          <span class="inline-flex items-center gap-2 rounded-full bg-cyan-50 px-3 py-1 text-xs font-bold text-cyan-700">
            <span class="h-2 w-2 rounded-full bg-cyan-500"></span>
            WATCH CHALLENGE
          </span>
          <h2 class="mt-5 text-3xl font-bold tracking-tight text-slate-900">随机抽片，完整看完</h2>
          <p class="mt-3 max-w-2xl text-sm leading-7 text-slate-500">
            从 {{ videos.length }} 个本地视频中无重复随机抽取指定数量，按顺序从头播放。每个视频自然播放结束后自动进入下一条。
          </p>

          <div class="mt-7 grid gap-3 sm:grid-cols-3">
            <div class="rounded-2xl bg-cyan-50 p-4"><strong class="text-xl text-cyan-700">随机</strong><p class="mt-1 text-xs text-cyan-600/70">每轮重新抽取</p></div>
            <div class="rounded-2xl bg-indigo-50 p-4"><strong class="text-xl text-indigo-700">无重复</strong><p class="mt-1 text-xs text-indigo-600/70">同一轮不重复</p></div>
            <div class="rounded-2xl bg-emerald-50 p-4"><strong class="text-xl text-emerald-700">完整观看</strong><p class="mt-1 text-xs text-emerald-600/70">结束后才计完成</p></div>
          </div>
        </div>

        <div class="rounded-3xl border border-cyan-100 bg-gradient-to-br from-cyan-50 to-indigo-50 p-5 shadow-inner">
          <label class="block">
            <span class="flex items-center justify-between text-xs font-bold text-slate-500"><span>本轮抽取数量</span><small class="font-medium text-slate-400">最多 {{ videos.length }} 个</small></span>
            <input v-model.number="selectedCount" type="number" min="1" :max="videos.length" class="mt-2 w-full rounded-2xl border border-white bg-white px-4 py-3.5 text-sm font-bold text-slate-700 shadow-sm outline-none focus:border-cyan-300 focus:ring-4 focus:ring-cyan-100" @change="normalizeSelectedCount" />
          </label>
          <div class="mt-3 grid grid-cols-4 gap-2">
            <button v-for="count in quickCounts" :key="count" type="button" class="rounded-xl border px-2 py-2 text-xs font-bold transition" :class="selectedCount === count ? 'border-cyan-400 bg-cyan-600 text-white' : 'border-white bg-white/75 text-slate-500 hover:border-cyan-200'" @click="selectedCount = count">{{ count }}</button>
          </div>
          <button type="button" class="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-cyan-600 to-indigo-600 px-5 py-3.5 text-sm font-bold text-white shadow-lg shadow-cyan-200 transition hover:-translate-y-0.5" @click="startChallenge">
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5" /></svg>
            随机抽取并开始
          </button>
        </div>
      </div>
    </div>

    <div v-else-if="!finished" class="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
      <section class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-cyan-100/50 backdrop-blur">
        <div class="relative aspect-video overflow-hidden bg-[#070b13]">
          <video
            v-if="currentVideo"
            ref="videoPlayer"
            :key="currentVideo.fileName"
            :src="videoUrl(currentVideo.fileName)"
            class="absolute inset-0 h-full w-full object-contain"
            autoplay
            playsinline
            preload="metadata"
            controlslist="nodownload noplaybackrate noremoteplayback"
            disablepictureinpicture
            @loadedmetadata="onLoadedMetadata"
            @timeupdate="onTimeUpdate"
            @play="playing = true"
            @pause="playing = false"
            @ended="onEnded"
            @contextmenu.prevent
          ></video>
          <div class="pointer-events-none absolute left-4 top-4 rounded-full border border-white/10 bg-slate-950/75 px-3 py-1.5 text-xs font-bold text-white shadow-lg backdrop-blur">
            第 {{ currentIndex + 1 }} / {{ playlist.length }} 个
          </div>
          <div class="pointer-events-none absolute right-4 top-4 flex items-center gap-2 rounded-full border border-emerald-300/20 bg-emerald-600/80 px-3 py-1.5 text-xs font-bold text-white shadow-lg backdrop-blur">
            <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-white"></span>
            完整观看中
          </div>
        </div>

        <div class="border-t border-slate-800 bg-slate-950 px-5 py-4 text-white md:px-6">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="min-w-0">
              <p class="truncate text-sm font-bold">{{ currentVideo.title || currentVideo.fileName }}</p>
              <p class="mt-1 text-xs text-slate-400">{{ currentVideo.author || '未知作者' }}</p>
            </div>
            <span class="shrink-0 text-xs tabular-nums text-slate-400">{{ formatTime(currentTime) }} / {{ formatTime(duration) }}</span>
          </div>
          <div class="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div class="h-full rounded-full bg-gradient-to-r from-cyan-400 to-indigo-400 transition-[width] duration-300" :style="{ width: `${videoProgress}%` }"></div>
          </div>
          <div class="mt-4 flex items-center gap-3">
            <button type="button" class="flex h-10 w-10 items-center justify-center rounded-full bg-white text-slate-900 transition hover:scale-105" @click="togglePlayback">
              <svg v-if="playing" class="h-4 w-4" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>
              <svg v-else class="ml-0.5 h-4 w-4" viewBox="0 0 24 24" fill="currentColor"><path d="m8 5 11 7-11 7V5Z"/></svg>
            </button>
            <label class="flex items-center gap-2 text-xs text-slate-400">
              音量
              <input v-model.number="volume" type="range" min="0" max="100" class="w-24 accent-cyan-400" @input="setVolume" />
            </label>
            <span class="ml-auto text-xs font-semibold text-cyan-300">不可跳过 · 播放结束自动切换</span>
          </div>
        </div>
      </section>

      <aside class="rounded-3xl border border-white/70 bg-white/90 p-5 shadow-xl shadow-cyan-100/50 backdrop-blur xl:sticky xl:top-6">
        <div class="flex items-end justify-between gap-3">
          <div><p class="text-xs font-bold tracking-[0.12em] text-cyan-600">CHALLENGE PROGRESS</p><h3 class="mt-1 text-xl font-bold text-slate-900">观看清单</h3></div>
          <strong class="text-2xl text-slate-900">{{ completedCount }}<span class="text-sm text-slate-400"> / {{ playlist.length }}</span></strong>
        </div>
        <div class="mt-4 h-2 overflow-hidden rounded-full bg-slate-100"><div class="h-full rounded-full bg-gradient-to-r from-cyan-500 to-indigo-500 transition-all" :style="{ width: `${challengeProgress}%` }"></div></div>

        <ol class="mt-5 max-h-[520px] space-y-2 overflow-y-auto pr-1 watch-list-scroll">
          <li v-for="(video, index) in playlist" :key="video.fileName" class="flex items-start gap-3 rounded-2xl border p-3 transition" :class="playlistItemClass(index)">
            <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-black" :class="playlistBadgeClass(index)">
              <svg v-if="index < completedCount" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6"/></svg>
              <span v-else>{{ index + 1 }}</span>
            </span>
            <span class="min-w-0"><strong class="block truncate text-xs">{{ video.title || video.fileName }}</strong><small class="mt-1 block truncate opacity-60">{{ video.author || '未知作者' }}</small></span>
          </li>
        </ol>
      </aside>
    </div>

    <div v-else class="rounded-3xl border border-white/80 bg-white/90 px-6 py-14 text-center shadow-xl shadow-cyan-100/50 backdrop-blur md:px-12">
      <span class="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-gradient-to-br from-cyan-400 to-indigo-500 text-4xl text-white shadow-lg shadow-cyan-200">✓</span>
      <p class="mt-6 text-sm font-bold uppercase tracking-[0.18em] text-cyan-600">WATCH COMPLETE</p>
      <h2 class="mt-2 text-3xl font-bold text-slate-900">随机视频观看挑战完成</h2>
      <p class="mt-3 text-slate-500">已按顺序完整看完本轮随机抽取的 {{ playlist.length }} 个视频。</p>

      <div class="mx-auto mt-7 grid max-w-2xl gap-2 text-left sm:grid-cols-2">
        <div v-for="(video, index) in playlist" :key="video.fileName" class="flex items-center gap-3 rounded-2xl bg-emerald-50 px-4 py-3 text-emerald-800">
          <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-emerald-500 text-xs font-black text-white">{{ index + 1 }}</span>
          <span class="min-w-0"><strong class="block truncate text-xs">{{ video.title || video.fileName }}</strong><small class="mt-0.5 block truncate opacity-60">{{ video.author || '未知作者' }}</small></span>
        </div>
      </div>

      <button type="button" class="mt-8 rounded-2xl bg-slate-900 px-7 py-3 text-sm font-bold text-white transition hover:bg-cyan-700" @click="startChallenge">按当前数量重新抽取</button>
      <button type="button" class="ml-2 mt-3 rounded-2xl bg-slate-100 px-7 py-3 text-sm font-bold text-slate-600 transition hover:bg-slate-200" @click="resetChallenge">修改抽取数量</button>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import { MEDIA_API_BASE } from '../api/client.js'

const API_BASE = MEDIA_API_BASE
const videos = ref([])
const selectedCount = ref(5)
const playlist = ref([])
const currentIndex = ref(0)
const completedCount = ref(0)
const started = ref(false)
const finished = ref(false)
const loading = ref(true)
const errorMessage = ref('')
const videoPlayer = ref(null)
const playing = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const volume = ref(75)
let switchingVideo = false

const currentVideo = computed(() => playlist.value[currentIndex.value] || null)
const quickCounts = computed(() => [...new Set([1, 3, 5, 10].map(count => Math.min(count, videos.value.length)).filter(count => count > 0))])
const videoProgress = computed(() => duration.value > 0 ? Math.min(100, currentTime.value / duration.value * 100) : 0)
const challengeProgress = computed(() => playlist.value.length ? completedCount.value / playlist.value.length * 100 : 0)

function videoUrl(fileName) {
  return `${API_BASE}/api/video/file/${encodeURIComponent(fileName)}`
}

async function loadVideos() {
  loading.value = true
  errorMessage.value = ''
  try {
    let response = await fetch(`${API_BASE}/api/video/info`)
    let data = await response.json()
    if (!response.ok) throw new Error(data.detail || '视频列表读取失败')
    if (!data.videos?.length) {
      response = await fetch(`${API_BASE}/api/video/scan`, { method: 'POST' })
      data = await response.json()
      if (!response.ok) throw new Error(data.detail || '扫描视频目录失败')
    }
    videos.value = data.videos || []
    if (!videos.value.length) throw new Error('视频库中还没有可播放的视频。')
    selectedCount.value = Math.min(5, videos.value.length)
  } catch (error) {
    errorMessage.value = error.message || '后端视频服务暂时不可用'
  } finally {
    loading.value = false
  }
}

function startChallenge() {
  releaseVideo()
  normalizeSelectedCount()
  const count = selectedCount.value
  playlist.value = shuffle(videos.value).slice(0, count)
  currentIndex.value = 0
  completedCount.value = 0
  currentTime.value = 0
  duration.value = 0
  finished.value = false
  started.value = true
  nextTick(playCurrent)
}

function normalizeSelectedCount() {
  selectedCount.value = Math.max(1, Math.min(Math.round(Number(selectedCount.value) || 5), videos.value.length))
}

function resetChallenge() {
  releaseVideo()
  playlist.value = []
  currentIndex.value = 0
  completedCount.value = 0
  finished.value = false
  started.value = false
}

function onLoadedMetadata() {
  const player = videoPlayer.value
  if (!player) return
  duration.value = Number.isFinite(player.duration) ? player.duration : 0
  player.volume = volume.value / 100
  player.currentTime = 0
  playCurrent()
}

function onTimeUpdate() {
  const player = videoPlayer.value
  if (!player) return
  currentTime.value = player.currentTime || 0
  duration.value = Number.isFinite(player.duration) ? player.duration : duration.value
}

async function onEnded() {
  if (switchingVideo) return
  switchingVideo = true
  completedCount.value = Math.max(completedCount.value, currentIndex.value + 1)
  reportCompletedVideo(currentVideo.value, duration.value)

  if (currentIndex.value >= playlist.value.length - 1) {
    releaseVideo()
    finished.value = true
    switchingVideo = false
    return
  }

  releaseVideo()
  currentIndex.value += 1
  currentTime.value = 0
  duration.value = 0
  await nextTick()
  switchingVideo = false
  playCurrent()
}

function playCurrent() {
  const player = videoPlayer.value
  if (!player || finished.value) return
  player.volume = volume.value / 100
  player.play().catch(() => { playing.value = false })
}

function togglePlayback() {
  const player = videoPlayer.value
  if (!player) return
  if (player.paused) player.play().catch(() => {})
  else player.pause()
}

function setVolume() {
  if (videoPlayer.value) videoPlayer.value.volume = volume.value / 100
}

function releaseVideo() {
  const player = videoPlayer.value
  if (!player) return
  try {
    player.pause()
    player.removeAttribute('src')
    player.load()
  } catch {
    // 切换或卸载过程中忽略浏览器媒体清理错误。
  }
  playing.value = false
}

function reportCompletedVideo(video, watchedDuration) {
  if (!video) return
  const nextPlayCount = (video.playCount || 0) + 1
  const nextWatchDuration = (video.watchDuration || 0) + Math.max(0, Math.round(watchedDuration || 0))
  const lastPlayed = new Date().toISOString()
  video.playCount = nextPlayCount
  video.watchDuration = nextWatchDuration
  video.lastPlayed = lastPlayed
  fetch(`${API_BASE}/api/video/play-info`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      fileName: video.fileName,
      playCount: nextPlayCount,
      watchDuration: nextWatchDuration,
      lastPlayed
    })
  }).catch(() => {})
}

function shuffle(items) {
  const shuffled = [...items]
  for (let index = shuffled.length - 1; index > 0; index -= 1) {
    const randomIndex = Math.floor(Math.random() * (index + 1))
    ;[shuffled[index], shuffled[randomIndex]] = [shuffled[randomIndex], shuffled[index]]
  }
  return shuffled
}

function formatTime(seconds) {
  if (!Number.isFinite(seconds)) return '00:00'
  const minutes = Math.floor(seconds / 60)
  const remainder = Math.floor(seconds % 60)
  return `${String(minutes).padStart(2, '0')}:${String(remainder).padStart(2, '0')}`
}

function playlistItemClass(index) {
  if (index < completedCount.value) return 'border-emerald-100 bg-emerald-50 text-emerald-800'
  if (index === currentIndex.value) return 'border-cyan-300 bg-cyan-50 text-cyan-900 ring-4 ring-cyan-100/70'
  return 'border-slate-100 bg-slate-50 text-slate-500'
}

function playlistBadgeClass(index) {
  if (index < completedCount.value) return 'bg-emerald-500 text-white'
  if (index === currentIndex.value) return 'bg-cyan-600 text-white'
  return 'bg-white text-slate-400 shadow-sm'
}

onMounted(loadVideos)
onBeforeUnmount(releaseVideo)
</script>

<style scoped>
.watch-list-scroll { scrollbar-width: thin; scrollbar-color: #cbd5e1 transparent; }
.watch-list-scroll::-webkit-scrollbar { width: 5px; }
.watch-list-scroll::-webkit-scrollbar-track { background: transparent; }
.watch-list-scroll::-webkit-scrollbar-thumb { border-radius: 999px; background: #cbd5e1; }
</style>
