<template>
  <section class="puzzle-page">
    <header class="puzzle-heading"><h1>{{ session?.game === 'memory' ? '翻牌记忆' : session?.game === 'water' ? '倒水排序' : session?.game === 'differences' ? '图片找茬' : '画面拼图挑战' }}</h1><p>{{ session?.game === 'memory' ? '记住图片的位置，翻出相同的两张。' : session?.game === 'water' ? '把混在一起的颜色，慢慢归回它们的位置。' : session?.game === 'differences' ? '在两幅画面之间，找出藏起来的变化。' : '留住一个画面，在倒计时结束前把它拼回来。' }}</p></header>
    <p v-if="storageError" class="notice" role="alert">{{ storageError }}</p>

    <div v-if="['differences', 'water', 'memory'].includes(session?.game) && session.phase === 'puzzle'" class="empty-state"><p>有一轮挑战正在进行，倒计时仍在继续。</p><RouterLink :to="{ name: activeRoute }">返回当前挑战</RouterLink></div>
    <template v-else-if="!session">
      <div class="source-tabs" role="group" aria-label="拼图画面来源"><button v-for="item in sourceChoices" :key="item.id" type="button" :class="{ active: sourceMode === item.id }" :aria-pressed="sourceMode === item.id" @click="changeSource(item.id)">{{ item.label }}</button></div>
      <p v-if="loading && sourceMode === 'video'" class="empty-state" role="status">正在读取视频库…</p>
      <div v-else-if="loadError && sourceMode === 'video'" class="empty-state"><p role="alert">{{ loadError }}</p><button @click="loadVideos">重新加载</button></div>
      <div v-else class="setup-layout">
        <div class="preview-panel">
          <template v-if="sourceMode === 'video'">
          <video v-if="selectedFile" ref="preview" :key="selectedFile + previewVersion" :src="fileUrl(selectedFile)" crossorigin="anonymous" controls playsinline preload="metadata" @loadedmetadata="readPreviewAspect" @loadeddata="previewReady = true" @seeking="previewReady = false" @seeked="previewReady = true" @error="previewFailed" />
          <div class="preview-actions"><span>保留视频原始比例，横屏与竖屏自动适配。</span><div class="capture-buttons"><button class="random-video" :disabled="capturing || !videos.length" @click="randomCapture(true)"><Shuffle :size="16" /> 随机视频并截帧</button><button class="random-frame" :disabled="capturing || !selectedFile" @click="randomCapture(false)">当前视频随机截帧</button><button class="manual-capture" :disabled="capturing || !previewReady" @click="captureFrame"><Camera :size="16" /> 截取当前画面</button></div></div>
          <p v-if="capturing" class="muted" role="status">正在随机定位并截取画面…</p>
          <p v-if="captureError" class="notice" role="alert">{{ captureError }} <button @click="retryPreview">重新加载视频</button></p>
          <div v-if="frame" class="captured-frame"><img :src="frame.image" alt="已截取的拼图原图" /><div><strong>高清画面已截取</strong><p>{{ frame.width }} × {{ frame.height }} · {{ formatTime(frame.at) }} · 可重新截取</p></div></div>
          </template>
          <PuzzleImageSource v-else :mode="sourceMode" @ready="setImageFrame" @reset="resetImageFrame" />
        </div>
        <aside class="setup-controls">
          <template v-if="sourceMode === 'video'">
          <label for="puzzle-video">选择视频</label>
          <select id="puzzle-video" v-model="selectedFile" :disabled="capturing" @change="changeVideo"><option v-for="video in videos" :key="video.fileName" :value="video.fileName">{{ video.title || video.fileName }}</option></select>
          <p class="muted">使用本地视频库中的视频，确保画面可截取。</p>
          </template>
          <template v-else><h2 class="image-setup-title">图片拼图设置</h2><p class="muted">从音频管理中选择干扰音，挑战期间循环播放。另随机选取一个本地视频，仅用于超时后的观看任务，或转盘抽取惩罚退出。</p><p v-if="loading" class="muted" role="status">正在准备本地视频库…</p><p v-else-if="loadError || !videos.length" class="notice">{{ loadError || '图片挑战需要至少一个本地视频作为干扰与超时观看任务。' }} <button @click="loadVideos">重新读取视频库</button></p></template>
          <div v-if="sourceMode !== 'video'" class="audio-source-settings"><label for="puzzle-audio">干扰音频（音频管理）</label><select id="puzzle-audio" v-model="selectedAudioFile" :disabled="audioLoading || !audios.length"><option value="__random__">随机选择一首</option><option v-for="audio in audios" :key="audio.fileName" :value="audio.fileName">{{ audio.title || audio.fileName }}{{ audio.author ? ` · ${audio.author}` : '' }}</option></select><p v-if="audioLoading" class="muted" role="status">正在读取音频库…</p><p v-else-if="audioError || !audios.length" class="notice">{{ audioError || '音频库暂无音频，请先在音频管理中添加。' }} <button @click="loadAudios">重新读取音频库</button></p><p v-else class="muted">所选音频将循环播放，刷新后保持同一首。</p></div>
          <fieldset class="difficulty"><legend>选择难度</legend><label v-for="level in PUZZLE_LEVELS" :key="level.id" :class="{ active: levelId === level.id }"><input v-model="levelId" type="radio" name="puzzle-level" :value="level.id" /><span><strong>{{ level.label }}</strong><small>{{ levelGrid(level).columns }} × {{ levelGrid(level).rows }} · {{ levelGrid(level).columns * levelGrid(level).rows }} 块</small></span><span>{{ level.seconds / 60 }} 分钟</span></label></fieldset>
          <div class="rules"><h2>挑战规则</h2><p>点击两块拼图交换位置，还原完整画面即可完成。每次打开原图扣除 10 秒，查看期间倒计时照常进行。挑战期间会循环播放{{ sourceMode === 'video' ? '本轮视频的原声' : '从音频管理中选取的音频' }}作为干扰。开始后倒计时持续进行，离开本页也不会暂停。</p><p>超时后，全站进入强制观看模式。完整看完原视频，或通过转盘抽取并接受一项惩罚后解锁。观看允许暂停，不允许快进或倍速。</p></div>
          <button class="primary start-button" :disabled="capturing || !frame || !previewReady || !videos.length || loading || !audioReady" @click="startPuzzle"><Puzzle :size="17" /> 打乱并开始挑战</button>
        </aside>
      </div>
    </template>

    <template v-else-if="session.phase === 'puzzle'">
      <div class="round-toolbar"><div><strong>{{ session.source?.title || session.video.title }}</strong><p>{{ session.columns }} × {{ session.rows }} · {{ session.tiles.length }} 块 · 已交换 {{ session.moves }} 次</p></div><div class="countdown" :class="{ urgent: secondsLeft <= 15 }" role="timer" :aria-label="`剩余 ${secondsLeft} 秒`"><Clock3 :size="20" /> {{ formatTime(secondsLeft) }}</div></div>
      <div class="board-tools"><span class="correct-count" role="status">已放对 <strong>{{ correctCount }} / {{ session.tiles.length }}</strong> 块</span><button class="view-original" :disabled="originalVisible" @click="showOriginal">查看原图（扣 10 秒）</button><label>拼图块大小 <select v-model.number="tileSize"><option :value="32">标准</option><option :value="48">放大</option><option :value="64">更大</option></select></label></div>
      <div v-if="originalVisible" class="original-panel"><div class="original-heading"><div><h2>原图参考</h2><p>本次已扣除 10 秒，查看期间倒计时继续。</p></div><button class="close-original" @click="originalVisible = false">返回拼图</button></div><img :src="session.image" alt="本轮拼图的完整原图参考" /></div>
      <div v-else class="board-area" tabindex="0" aria-label="拼图盘面，可滚动查看"><div class="puzzle-board" :style="{ gridTemplateColumns: `repeat(${session.columns}, 1fr)`, gridTemplateRows: `repeat(${session.rows}, 1fr)`, aspectRatio: session.aspect, width: `min(100%, ${Math.min(110, 66 * session.aspect)}vh)`, minWidth: `${Math.max(session.columns, session.rows * session.aspect) * tileSize}px` }">
        <button v-for="(tile, position) in session.tiles" :key="position" class="puzzle-tile" :class="{ chosen: selectedTile === position }" :aria-label="`位置 ${position + 1}，图片块 ${tile + 1}${selectedTile === position ? '，已选中' : ''}`" :aria-pressed="selectedTile === position" :style="tileStyle(tile)" @click="chooseTile(position)"></button>
      </div></div>
      <div class="round-footer"><span>{{ originalVisible ? '查看原图不会暂停倒计时或干扰音' : selectedTile === null ? '先选择一块拼图；可在盘面内滚动查看' : '再选另一块，交换它们的位置' }}</span><button @click="giveUp">放弃拼图，完整观看视频</button></div>
    </template>

    <template v-else-if="session.phase === 'watch'">
      <div class="watch-heading"><h2>本轮挑战未完成，请完整观看视频</h2><p>全站功能已锁定。完整观看后自动解锁，也可通过下方惩罚转盘提前退出；刷新或切换页面仍需完成任务。</p></div>
      <video ref="requiredPlayer" class="required-player" :src="fileUrl(session.video.fileName)" playsinline preload="auto" controlslist="nodownload noplaybackrate noremoteplayback" disablepictureinpicture disableremoteplayback @loadedmetadata="initRequiredPlayback" @timeupdate="updateWatch" @seeking="guardSeek" @seeked="resetWatchClock" @ratechange="enforceRate" @play="onWatchPlay" @pause="onWatchPause" @ended="onWatchEnded" @error="watchError = '视频加载失败，请确认文件仍在视频库中，然后重试。'" @contextmenu.prevent />
      <div class="watch-controls"><button class="primary" @click="toggleRequiredPlayback"><Play :size="16" /> {{ watchPlaying ? '暂停' : '播放 / 继续' }}</button><label>音量 <input v-model.number="volume" type="range" min="0" max="100" @input="setVolume" /></label><span>{{ formatTime(session.watched) }} / {{ formatTime(watchDuration) }}</span></div>
      <progress class="watch-progress" :value="session.watched" :max="watchDuration || 1" aria-label="已完成观看进度"></progress>
      <p class="muted">{{ session.video.title }} · 按正常速度完整观看，拖动进度和倍速不会计入完成。</p>
      <p v-if="watchError" class="notice" role="alert">{{ watchError }} <button @click="retryRequiredPlayback">重新加载</button></p>
    </template>

    <div v-else class="complete-panel" role="status"><CheckCircle2 :size="44" /><h2>{{ session.phase === 'solved' ? '拼图完成！' : session.phase === 'exited' ? '已接受惩罚并退出观看' : '完整观看已完成' }}</h2><p>{{ session.phase === 'solved' ? `用 ${session.moves} 次交换还原了画面，本轮无需完整观看视频。` : session.phase === 'exited' ? `${session.exitDraw.penalty.label}：${session.exitDraw.penalty.details}` : '已完成本轮观看任务，可以继续挑战新的画面。' }}</p><RouterLink v-if="session.phase === 'exited'" to="/tools/choice-wheel">前往选择转盘，查看我的惩罚任务</RouterLink><img :src="session.image" alt="本轮挑战的完整画面" /><button class="primary" @click="newRound">选择画面，开始下一轮</button></div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import PuzzleImageSource from './PuzzleImageSource.vue'
import { encodePuzzleFrame } from '../utils/puzzleFrame.js'
import { Camera, CheckCircle2, Clock3, Play, Puzzle, Shuffle } from '@lucide/vue'
import { mediaJson, mediaUrl } from '../api/client.js'
import { PUZZLE_LEVELS, correctPuzzleTileCount, puzzleGrid, randomFrameTime, remainingSeconds, shuffledTiles, swapPuzzleTiles, verifiedWatchTime, viewPuzzleOriginal } from '../utils/videoPuzzle.js'
import { useVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY as STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'

const { session, storageError, persist, activeRoute, checkDeadline: checkGlobalDeadline } = useVideoPuzzleSession()
const sourceMode = ref('video')
const sourceChoices = [{ id: 'video', label: '视频截帧' }, { id: 'library', label: '图片管理' }, { id: 'upload', label: '上传图片' }]
const audios = ref([])
const selectedAudioFile = ref('__random__')
const audioLoading = ref(false)
const audioError = ref('')
const audioReady = computed(() => sourceMode.value === 'video' || (!audioLoading.value && audios.value.length > 0 && (selectedAudioFile.value === '__random__' || audios.value.some(audio => audio.fileName === selectedAudioFile.value))))
const videos = ref([])
const loading = ref(false)
const loadError = ref('')
const selectedFile = ref('')
const preview = ref(null)
const previewReady = ref(false)
const previewVersion = ref(0)
const captureError = ref('')
const frame = ref(null)
const previewAspect = ref(16 / 9)
const capturing = ref(false)
const tileSize = ref(32)
let captureController = null
const levelGrid = level => puzzleGrid(level, frame.value?.aspect || previewAspect.value)
const levelId = ref('easy')
const selectedTile = ref(null)
const originalVisible = ref(false)
const correctCount = computed(() => correctPuzzleTileCount(session.value?.tiles || []))
const now = ref(Date.now())
const secondsLeft = computed(() => session.value ? remainingSeconds(session.value.deadline, now.value) : 0)
const requiredPlayer = ref(null)
const watchDuration = ref(0)
const watchPlaying = ref(false)
const watchError = ref('')
const volume = ref(70)
let clock = null
let disposed = false
let lastWatchClock = performance.now()
let lastWatchPosition = 0
let watchRunning = false
let lastPersistedSecond = -1
const fileUrl = fileName => mediaUrl(`/api/video/file/${encodeURIComponent(fileName)}`)

watch(() => session.value?.phase, () => { persist(); selectedTile.value = null; originalVisible.value = false; watchError.value = '' })

async function loadVideos() {
  loading.value = true
  loadError.value = ''
  try {
    let data = await mediaJson('/api/video/info')
    if (!data.videos?.length) data = await mediaJson('/api/video/scan', { method: 'POST' })
    if (disposed) return
    videos.value = (data.videos || []).filter(video => video.sourceType !== 'network' && video.fileName)
    if (!videos.value.length) throw new Error('还没有本地视频，请先在“视频播放”中添加视频。')
    selectedFile.value = videos.value[0].fileName
  } catch (error) { if (!disposed) loadError.value = error.message || '读取视频失败，请重试。' }
  finally { if (!disposed) loading.value = false }
}
async function loadAudios() {
  if (audioLoading.value) return
  audioLoading.value = true
  audioError.value = ''
  try {
    let data = await mediaJson('/api/audio/info')
    if (!data.audios?.length) data = await mediaJson('/api/audio/scan', { method: 'POST' })
    if (disposed) return
    audios.value = (data.audios || []).filter(audio => audio.fileName)
    if (selectedAudioFile.value !== '__random__' && !audios.value.some(audio => audio.fileName === selectedAudioFile.value)) selectedAudioFile.value = '__random__'
  } catch (reason) { if (!disposed) audioError.value = reason.message || '读取音频库失败，请重试。' }
  finally { if (!disposed) audioLoading.value = false }
}
function resetImageFrame() { frame.value = null; previewReady.value = false }
function setImageFrame(value) { frame.value = value; previewAspect.value = value.aspect; previewReady.value = true }
function changeSource(mode) {
  if (sourceMode.value === mode) return
  captureController?.abort()
  preview.value?.pause()
  sourceMode.value = mode
  if (mode !== 'video' && !audios.value.length) loadAudios()
  resetImageFrame()
  captureError.value = ''
}
function changeVideo() { frame.value = null; previewReady.value = false; captureError.value = '' }
function previewFailed() { previewReady.value = false; captureError.value = '视频无法播放或格式不受支持，请重试或选择其他视频。' }
function retryPreview() { previewReady.value = false; captureError.value = ''; previewVersion.value++ }
function readPreviewAspect() {
  const player = preview.value
  if (player?.videoWidth && player.videoHeight) previewAspect.value = player.videoWidth / player.videoHeight
}
function waitForMedia(player, eventName, ready, signal) {
  return new Promise((resolve, reject) => {
    const cleanup = () => { clearTimeout(timeout); player.removeEventListener(eventName, check); player.removeEventListener('error', fail); signal.removeEventListener('abort', abort) }
    const check = () => { if (ready()) { cleanup(); resolve() } }
    const fail = () => { cleanup(); reject(new Error('视频加载或随机定位失败，请重试或选择其他视频。')) }
    const abort = () => { cleanup(); reject(new Error('截图已取消。')) }
    const timeout = setTimeout(fail, 15000)
    player.addEventListener(eventName, check)
    player.addEventListener('error', fail, { once: true })
    signal.addEventListener('abort', abort, { once: true })
    if (signal.aborted) abort()
    else check()
  })
}
async function randomCapture(pickVideo) {
  if (capturing.value || session.value || !videos.value.length) return
  capturing.value = true
  captureError.value = ''
  frame.value = null
  captureController = new AbortController()
  const signal = captureController.signal
  try {
    if (pickVideo) {
      // Prefer a different video when the library has more than one choice.
      const choices = videos.value.length > 1 ? videos.value.filter(video => video.fileName !== selectedFile.value) : videos.value
      selectedFile.value = choices[Math.floor(Math.random() * choices.length)].fileName
      changeVideo()
    }
    await nextTick()
    const player = preview.value
    if (!player) throw new Error('视频尚未准备好，请稍后重试。')
    player.pause()
    await waitForMedia(player, 'loadedmetadata', () => player.readyState >= 1, signal)
    readPreviewAspect()
    const target = randomFrameTime(player.duration)
    player.currentTime = target
    await waitForMedia(player, 'seeked', () => !player.seeking && player.readyState >= 2 && Math.abs(player.currentTime - target) < 0.1, signal)
    if (!disposed) { previewReady.value = true; captureFrame() }
  } catch (error) { if (!disposed) captureError.value = error.message || '随机截图失败，请重试。' }
  finally { capturing.value = false; captureController = null }
}
function captureFrame() {
  const player = preview.value
  if (!player || player.readyState < 2 || player.seeking) return
  captureError.value = ''
  try {
    player.pause()
    frame.value = { ...encodePuzzleFrame(player, player.videoWidth, player.videoHeight), at: player.currentTime }
  } catch { captureError.value = '当前画面无法截取，请尝试另一个时间点或其他本地视频。' }
}
function startPuzzle() {
  if (capturing.value || !frame.value || !previewReady.value || !audioReady.value || session.value) return
  const video = sourceMode.value === 'video' ? videos.value.find(item => item.fileName === selectedFile.value) : videos.value[Math.floor(Math.random() * videos.value.length)]
  if (!video) return
  const level = PUZZLE_LEVELS.find(item => item.id === levelId.value)
  const grid = puzzleGrid(level, frame.value.aspect)
  preview.value?.pause()
  now.value = Date.now()
  const source = { kind: sourceMode.value, title: sourceMode.value === 'video' ? video.title || video.fileName : frame.value.title, imageId: frame.value.imageId }
  const selectedAudio = sourceMode.value === 'video' ? null : selectedAudioFile.value === '__random__' ? audios.value[Math.floor(Math.random() * audios.value.length)] : audios.value.find(audio => audio.fileName === selectedAudioFile.value)
  const interferenceAudio = selectedAudio ? { fileName: selectedAudio.fileName, title: selectedAudio.title || selectedAudio.fileName } : undefined
  const next = { phase: 'puzzle', source, interferenceAudio, video: { fileName: video.fileName, title: video.title || video.fileName }, image: frame.value.image, aspect: frame.value.aspect, ...grid, seconds: level.seconds, deadline: now.value + level.seconds * 1000, tiles: shuffledTiles(grid.columns, grid.rows), moves: 0, watched: 0 }
  // Do not start a timed obligation unless its initial state can be saved.
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(next)) }
  catch { storageError.value = '无法保存挑战，请释放浏览器本地存储空间后再开始。'; return }
  session.value = next
}
function tileStyle(tile) {
  const { columns, rows } = session.value
  return { backgroundImage: `url(${session.value.image})`, backgroundSize: `${columns * 100}% ${rows * 100}%`, backgroundPosition: `${tile % columns / (columns - 1) * 100}% ${Math.floor(tile / columns) / (rows - 1) * 100}%` }
}
function checkDeadline() {
  now.value = Date.now()
  checkGlobalDeadline()
}
function chooseTile(position) {
  checkDeadline()
  if (session.value?.phase !== 'puzzle') return
  if (selectedTile.value === null) { selectedTile.value = position; return }
  if (selectedTile.value === position) { selectedTile.value = null; return }
  session.value = swapPuzzleTiles(session.value, selectedTile.value, position)
  selectedTile.value = null
  persist()
}
function showOriginal() {
  checkDeadline()
  if (originalVisible.value || session.value?.phase !== 'puzzle') return
  session.value = viewPuzzleOriginal(session.value, now.value)
  selectedTile.value = null
  originalVisible.value = session.value.phase === 'puzzle'
  persist()
}
function giveUp() { if (session.value?.phase === 'puzzle') session.value = { ...session.value, phase: 'watch', watched: 0 } }
function formatTime(seconds) { const value = Math.max(0, Math.ceil(seconds || 0)); return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, '0')}` }
function resetWatchClock() { lastWatchClock = performance.now(); lastWatchPosition = requiredPlayer.value?.currentTime || 0 }
function initRequiredPlayback() {
  const player = requiredPlayer.value
  if (!player || session.value?.phase !== 'watch') return
  watchDuration.value = Number.isFinite(player.duration) ? player.duration : 0
  if (!watchDuration.value) { watchError.value = '无法读取视频时长，请重新加载。'; return }
  // Resume only to the previously verified point. A first-time obligation always starts at zero.
  session.value.watched = Math.min(session.value.watched, Math.max(0, watchDuration.value - 0.5))
  player.currentTime = session.value.watched
  player.volume = volume.value / 100
  player.playbackRate = 1
  resetWatchClock()
  persist()
  player.play().catch(() => { watchError.value = '点击“播放 / 继续”开始观看。' })
}
function onWatchPlay() { watchPlaying.value = true; watchRunning = true; watchError.value = ''; resetWatchClock() }
function onWatchPause() { updateWatch(); watchPlaying.value = false; watchRunning = false; persist() }
function enforceRate() { if (requiredPlayer.value) requiredPlayer.value.playbackRate = 1 }
function guardSeek() {
  const player = requiredPlayer.value
  if (player && session.value?.phase === 'watch' && player.currentTime > session.value.watched + 0.1) player.currentTime = session.value.watched
  resetWatchClock()
}
function updateWatch() {
  const player = requiredPlayer.value
  if (!player || session.value?.phase !== 'watch') return
  const tick = performance.now()
  const elapsed = Math.max(0, (tick - lastWatchClock) / 1000)
  const position = player.currentTime
  const genuineStep = position >= lastWatchPosition && position - lastWatchPosition <= elapsed + 0.35
  if (watchRunning && !player.seeking && player.playbackRate === 1 && genuineStep) session.value.watched = verifiedWatchTime(session.value.watched, position, elapsed)
  else if (position > session.value.watched + 0.35) player.currentTime = session.value.watched
  lastWatchClock = tick
  lastWatchPosition = position
  if (Math.floor(session.value.watched) !== lastPersistedSecond) { lastPersistedSecond = Math.floor(session.value.watched); persist() }
}
function onWatchEnded() {
  updateWatch()
  if (session.value?.phase !== 'watch') return
  const player = requiredPlayer.value
  if (watchDuration.value > 0 && session.value.watched >= watchDuration.value - 0.5) {
    session.value = { ...session.value, phase: 'watched', watched: watchDuration.value }
    watchPlaying.value = false
    watchRunning = false
  } else if (player) { player.currentTime = session.value.watched; watchError.value = '还有未完成的观看内容，请继续播放。' }
}
function toggleRequiredPlayback() {
  const player = requiredPlayer.value
  if (!player) return
  if (player.paused) player.play().catch(() => { watchError.value = '播放失败，请重新加载视频。' })
  else player.pause()
}
function setVolume() { if (requiredPlayer.value) requiredPlayer.value.volume = volume.value / 100 }
function retryRequiredPlayback() { watchError.value = ''; requiredPlayer.value?.load() }
function newRound() {
  if (!['solved', 'watched', 'exited'].includes(session.value?.phase)) return
  session.value = null
  frame.value = null
  previewReady.value = false
  loadVideos()
}
function onVisibility() { checkDeadline(); resetWatchClock() }
onMounted(() => {
  checkDeadline()
  if (session.value) persist()
  else loadVideos()
  clock = window.setInterval(checkDeadline, 250)
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pagehide', persist)
})
onBeforeUnmount(() => {
  disposed = true
  captureController?.abort()
  clearInterval(clock)
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('pagehide', persist)
  preview.value?.pause()
  requiredPlayer.value?.pause()
  if (session.value) persist()
})
</script>

<style scoped>
.puzzle-page { color: #202330; max-width: 1320px; margin: auto; }
.puzzle-heading { margin-bottom: 24px; }
.puzzle-heading h1 { font-size: clamp(24px, 3vw, 34px); font-weight: 750; letter-spacing: -.025em; }
.puzzle-heading p { margin-top: 8px; color: #686d7c; line-height: 1.7; }
.source-tabs { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 24px; }
.source-tabs .active { background: #4f46e5; border-color: #4f46e5; color: white; }
.audio-source-settings { margin-top: 20px; }
.audio-source-settings > label { font-size: 14px; font-weight: 700; }
.image-setup-title { font-size: 18px; font-weight: 700; margin-bottom: 10px; }
.setup-layout { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(290px, 1fr); gap: 28px; align-items: start; }
.preview-panel { min-width: 0; }
.preview-panel video { display: block; width: 100%; max-height: 60vh; min-height: 220px; background: #0c0d12; border-radius: 14px; }
.preview-actions { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin: 14px 0; flex-wrap: wrap; }
.preview-actions > span, .muted { font-size: 12px; line-height: 1.8; color: #686d7c; }
.capture-buttons { display: flex; gap: 8px; flex-wrap: wrap; }
button { display: inline-flex; align-items: center; justify-content: center; gap: 8px; padding: 10px 14px; border: 1px solid #e6e7ed; border-radius: 10px; background: white; font-size: 13px; font-weight: 600; cursor: pointer; }
button:hover:not(:disabled) { border-color: #8178ed; color: #4f46e5; }
button:disabled { opacity: .45; cursor: not-allowed; }
button.primary { background: #4f46e5; border-color: #4f46e5; color: white; }
button.primary:hover:not(:disabled) { background: #4338ca; color: white; }
:is(button, select, input):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
.captured-frame { display: flex; align-items: center; gap: 16px; margin-top: 24px; }
.captured-frame img { width: 130px; height: 90px; object-fit: contain; background: #13151c; border-radius: 8px; }
.captured-frame strong { font-size: 14px; }
.captured-frame p { margin-top: 6px; font-size: 12px; color: #686d7c; }
.setup-controls { padding: 24px; border: 1px solid #e6e7ed; border-radius: 14px; background: white; }
.setup-controls > label, .difficulty legend { font-size: 14px; font-weight: 700; }
.setup-controls select { width: 100%; margin: 10px 0 8px; padding: 12px; border: 1px solid #e6e7ed; border-radius: 8px; background: #f7f8fa; font-size: 13px; }
.difficulty { border: 0; padding: 0; margin: 24px 0; }
.difficulty legend { margin-bottom: 12px; }
.difficulty label { display: flex; align-items: center; gap: 10px; padding: 12px 0; border-bottom: 1px solid #e6e7ed; cursor: pointer; font-size: 13px; }
.difficulty label > span:first-of-type { flex: 1; display: flex; gap: 12px; align-items: center; }
.difficulty small { color: #686d7c; }
.difficulty input { accent-color: #4f46e5; }
.difficulty .active { color: #4f46e5; }
.rules h2 { font-weight: 700; font-size: 14px; }
.rules p { margin-top: 8px; font-size: 13px; line-height: 1.9; color: #686d7c; }
.start-button { margin-top: 24px; width: 100%; min-height: 44px; }
.notice { background: #fff7ed; padding: 14px; color: #9a3412; font-size: 13px; line-height: 1.8; border-radius: 10px; margin: 14px 0; }
.empty-state { padding: 70px 20px; text-align: center; line-height: 2; background: white; border-radius: 14px; }
.empty-state button { margin-top: 16px; }
.round-toolbar { display: flex; justify-content: space-between; gap: 16px; align-items: center; margin-bottom: 20px; }
.round-toolbar strong { display: block; overflow-wrap: anywhere; }
.round-toolbar p { font-size: 12px; color: #686d7c; margin-top: 6px; }
.countdown { display: flex; gap: 8px; align-items: center; color: #4f46e5; font-size: 26px; font-weight: 750; font-variant-numeric: tabular-nums; flex-shrink: 0; }
.countdown.urgent { color: #dc2626; }
.board-tools { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; color: #686d7c; font-size: 12px; }
.board-tools label { display: flex; align-items: center; gap: 8px; }
.correct-count strong { color: #4f46e5; font-size: 15px; font-variant-numeric: tabular-nums; }
.original-panel { padding: 16px; border: 1px solid #e6e7ed; border-radius: 14px; background: white; }
.original-heading { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; }
.original-heading h2 { font-weight: 700; font-size: 16px; }
.original-heading p { margin-top: 5px; color: #686d7c; font-size: 12px; line-height: 1.8; }
.original-panel img { display: block; width: 100%; max-height: 70vh; object-fit: contain; background: #0c0d12; }
.board-tools select { padding: 7px; border: 1px solid #e6e7ed; border-radius: 8px; background: white; }
.board-area { max-height: 75vh; overflow: auto; padding: 12px; background: #e6e7ed; border-radius: 14px; }
.puzzle-board { display: grid; gap: 1px; overflow: hidden; background: #13151c; margin: auto; }
button.puzzle-tile { display: block; min-width: 0; min-height: 0; border: 0; border-radius: 0; padding: 0; background-color: transparent; background-repeat: no-repeat; }
.puzzle-tile.chosen { outline: 4px solid #fbbf24; outline-offset: -4px; z-index: 1; }
.puzzle-tile:focus-visible { outline: 3px solid white; outline-offset: -3px; z-index: 2; }
.round-footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 18px; font-size: 13px; color: #686d7c; }
.watch-heading h2 { font-size: 20px; font-weight: 700; }
.watch-heading p { font-size: 13px; color: #686d7c; line-height: 1.8; margin: 8px 0 20px; }
.required-player { width: 100%; max-height: 65vh; background: #0c0d12; border-radius: 14px; }
.watch-controls { display: flex; flex-wrap: wrap; gap: 20px; align-items: center; margin: 16px 0; font-size: 13px; }
.watch-controls label { display: flex; align-items: center; gap: 8px; }
.watch-controls input { width: 100px; accent-color: #4f46e5; }
.watch-controls > span { margin-left: auto; font-variant-numeric: tabular-nums; }
.watch-progress { display: block; width: 100%; height: 8px; accent-color: #4f46e5; margin-bottom: 12px; }
.complete-panel { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 36px 20px; background: white; border-radius: 14px; gap: 18px; }
.complete-panel > svg { color: #059669; }
.complete-panel h2 { font-size: 26px; font-weight: 750; }
.complete-panel p { color: #686d7c; font-size: 14px; line-height: 1.8; }
.complete-panel img { max-width: 100%; width: 460px; max-height: 45vh; object-fit: contain; }
@media (max-width: 900px) { .setup-layout { grid-template-columns: minmax(0, 1fr); } .setup-controls { padding: 20px; } }
@media (max-width: 480px) { .round-toolbar { align-items: start; } .countdown { font-size: 22px; } .board-area { padding: 6px; } .preview-panel video { min-height: 160px; } .watch-controls { gap: 12px; } }
</style>
