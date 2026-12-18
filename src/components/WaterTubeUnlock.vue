<template>
  <dialog ref="dialog" class="water-unlock-dialog" aria-labelledby="water-unlock-title" @cancel.prevent="close">
    <header><div><h2 id="water-unlock-title">{{ purpose === 'undo' ? '看视频，获得一次撤销' : '看视频，解锁额外空管' }}</h2><p>本地随机视频 · 累计正常播放 30 秒；游戏倒计时继续。</p></div><button class="close-water-ad" type="button" aria-label="关闭视频，保留观看进度" @click="close"><X :size="20" /></button></header>
    <p v-if="loading" class="water-ad-status" role="status">正在随机选择本地视频…</p>
    <template v-if="ad">
      <video ref="player" class="water-ad-video" :src="videoUrl" playsinline preload="auto" disablepictureinpicture disableremoteplayback controlslist="nodownload noplaybackrate noremoteplayback" @loadedmetadata="initPlayback" @timeupdate="updateProgress" @play="onPlay" @pause="onPause" @seeking="resetClock" @seeked="resetClock" @ratechange="enforceRate" @ended="onEnded" @error="error = '视频加载失败，请确认文件仍存在后重试。'" @contextmenu.prevent />
      <div class="water-ad-controls"><button class="play-water-ad" @click="togglePlayback">{{ playing ? '暂停' : '播放 / 继续' }}</button><span role="status">已看 {{ Math.floor(ad.watched) }} / 30 秒 · 还需 {{ Math.ceil(30 - ad.watched) }} 秒</span></div>
      <progress :value="ad.watched" :max="30" :aria-label="purpose === 'undo' ? '撤销机会获取进度' : '额外试管解锁进度'"></progress>
      <p class="water-ad-title">{{ ad.video.title }}</p>
      <p class="water-ad-note">暂停、快进、倍速和切到后台不累计时间；短视频自动循环，满 30 秒后{{ purpose === 'undo' ? '获得 1 次撤销机会，返回游戏后点击撤销使用' : '自动解锁空管' }}。</p>
    </template>
    <p v-if="error" class="water-ad-error" role="alert">{{ error }} <button @click="retry">重试</button></p>
    <footer><button @click="close">暂不观看，返回游戏</button><span>观看进度会保留。</span></footer>
  </dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { X } from '@lucide/vue'
import { mediaJson, mediaUrl } from '../api/client.js'
import { useVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { creditedWaterAdTime, recordWaterAdProgress, recordWaterUndoAdProgress } from '../utils/waterSort.js'
const props = defineProps({ purpose: { type: String, default: 'tube' } })
const emit = defineEmits(['close', 'complete'])
const adField = computed(() => props.purpose === 'undo' ? 'adUndo' : 'adUnlock')
const activeAdId = ref('')
const { session, persist, interferenceSuspended } = useVideoPuzzleSession()
const rawAd = computed(() => session.value?.[adField.value])
const ad = computed(() => props.purpose === 'undo' && rawAd.value?.rewarded ? null : rawAd.value)
const videoUrl = computed(() => ad.value ? mediaUrl(`/api/video/file/${encodeURIComponent(ad.value.video.fileName)}`) : '')
const dialog = ref(null)
const player = ref(null)
const loading = ref(false)
const playing = ref(false)
const error = ref('')
let disposed = false
let running = false
let watchedHere = 0
let previousPosition = 0
let previousTick = performance.now()
let lastPersistedSecond = -1
const controller = new AbortController()

async function chooseVideo() {
  if (ad.value || loading.value || disposed) return
  loading.value = true
  error.value = ''
  try {
    let data = await mediaJson('/api/video/info', { signal: controller.signal })
    if (!data.videos?.length) data = await mediaJson('/api/video/scan', { method: 'POST', signal: controller.signal })
    if (disposed || session.value?.game !== 'water' || session.value.phase !== 'puzzle' || (props.purpose === 'tube' && session.value.extraTubeUnlocked !== false)) return
    if (ad.value) return
    let choices = (data.videos || []).filter(video => video.fileName && video.sourceType !== 'network')
    if (!choices.length) throw new Error('视频库中暂无本地视频，请返回后稍后重试。')
    if (props.purpose === 'undo' && rawAd.value?.rewarded && choices.length > 1) choices = choices.filter(video => video.fileName !== rawAd.value.video.fileName)
    const video = choices[Math.floor(Math.random() * choices.length)]
    const reward = { id: crypto.randomUUID(), video: { fileName: video.fileName, title: video.title || video.fileName }, watched: 0, position: 0, ...(props.purpose === 'undo' ? { rewarded: false } : {}) }
    const next = { ...session.value, [adField.value]: reward }
    activeAdId.value = reward.id
    localStorage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next))
    session.value = next
  } catch (reason) { if (!disposed) error.value = reason.message || '视频读取失败，请重试。' }
  finally { if (!disposed) loading.value = false }
}
function resetClock() { previousTick = performance.now(); previousPosition = player.value?.currentTime || 0 }
function initPlayback() {
  const element = player.value
  if (!element || !ad.value) return
  activeAdId.value = ad.value.id || ad.value.video.fileName
  watchedHere = ad.value.watched
  element.playbackRate = 1
  element.volume = 0.7
  element.currentTime = Number.isFinite(element.duration) ? Math.min(ad.value.position, Math.max(0, element.duration - 0.1)) : 0
  resetClock()
  play()
}
function onPlay() { running = true; playing.value = true; error.value = ''; resetClock() }
function onPause() { updateProgress(); running = false; playing.value = false; persist() }
function enforceRate() { if (player.value) player.value.playbackRate = 1; resetClock() }
function updateProgress() {
  const element = player.value
  if (disposed || !element || session.value?.game !== 'water' || session.value.phase !== 'puzzle' || !ad.value) return
  const tick = performance.now(), position = element.currentTime
  watchedHere = creditedWaterAdTime(watchedHere, previousPosition, position, Math.max(0, (tick - previousTick) / 1000), { playing: running, seeking: element.seeking, visible: document.visibilityState === 'visible', rate: element.playbackRate })
  previousTick = tick
  previousPosition = position
  const record = props.purpose === 'undo' ? recordWaterUndoAdProgress : recordWaterAdProgress
  const next = record(session.value, watchedHere, position)
  if (next !== session.value) session.value = next
  const currentAd = session.value[adField.value]
  const complete = props.purpose === 'undo' ? currentAd.rewarded : session.value.extraTubeUnlocked
  if (Math.floor(currentAd.watched) !== lastPersistedSecond || complete) { lastPersistedSecond = Math.floor(currentAd.watched); persist() }
}
function play() { player.value?.play().catch(() => { if (!disposed) error.value = '点击“播放 / 继续”开始累计观看。' }) }
function togglePlayback() { if (player.value?.paused) play(); else player.value?.pause() }
function onEnded() { updateProgress(); if (session.value?.phase === 'puzzle' && (props.purpose === 'undo' ? !rawAd.value?.rewarded : session.value.extraTubeUnlocked === false) && player.value) { player.value.currentTime = 0; resetClock(); play() } }
function retry() { error.value = ''; if (ad.value) player.value?.load(); else chooseVideo() }
function close() { updateProgress(); persist(); emit('close') }
function onVisibility() { if (document.hidden) player.value?.pause(); resetClock() }
watch(() => props.purpose === 'undo' ? rawAd.value?.rewarded : session.value?.extraTubeUnlocked, complete => {
  const current = rawAd.value
  if (complete && current && activeAdId.value && activeAdId.value === (current.id || current.video.fileName)) emit('complete')
})
onMounted(() => { interferenceSuspended.value = true; dialog.value?.showModal(); document.addEventListener('visibilitychange', onVisibility); if (!ad.value) chooseVideo() })
onBeforeUnmount(() => {
  updateProgress()
  disposed = true
  controller.abort()
  document.removeEventListener('visibilitychange', onVisibility)
  player.value?.pause()
  if (player.value) { player.value.removeAttribute('src'); player.value.load() }
  dialog.value?.close()
  interferenceSuspended.value = false
  persist()
})
</script>

<style scoped>
.water-unlock-dialog { width: min(780px, calc(100vw - 28px)); max-height: calc(100dvh - 32px); margin: auto; padding: 24px; border: 0; border-radius: 16px; background: #fff; color: #202330; overflow: auto; }
.water-unlock-dialog::backdrop { background: #0c0d12b8; }
header { display: flex; align-items: start; justify-content: space-between; gap: 14px; margin-bottom: 18px; }
h2 { font-size: 20px; font-weight: 750; }
header p, .water-ad-note, .water-ad-title, footer span { margin-top: 8px; font-size: 12px; color: #686d7c; line-height: 1.8; }
button { padding: 10px 13px; border: 1px solid #e6e7ed; border-radius: 8px; background: white; color: #4f46e5; font-size: 13px; cursor: pointer; }
.close-water-ad { display: flex; padding: 5px; flex-shrink: 0; }
.water-ad-video { display: block; width: 100%; max-height: 52dvh; background: #0c0d12; border-radius: 10px; }
.water-ad-controls { display: flex; align-items: center; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin: 14px 0; font-size: 13px; }
.play-water-ad { background: #4f46e5; border-color: #4f46e5; color: white; }
progress { display: block; width: 100%; height: 8px; accent-color: #4f46e5; }
.water-ad-title { font-weight: 600; }
.water-ad-error { margin-top: 14px; color: #9a3412; font-size: 13px; line-height: 1.8; }
.water-ad-status { padding: 40px 0; text-align: center; font-size: 14px; }
footer { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 20px; }
button:focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
@media (max-width: 480px) { .water-unlock-dialog { padding: 18px; } h2 { font-size: 18px; } }
</style>
