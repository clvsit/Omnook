<template>
  <section class="difference-page">
    <header class="difference-heading"><h1>图片找茬</h1><p>同一幅画面，藏着不同的细节。找出所有变化，完成这一轮挑战。</p></header>
    <p v-if="storageError || error" class="difference-error" role="alert">{{ error || storageError }} <button v-if="round?.phase === 'puzzle' && !modifiedImage" @click="restoreImage">重试生成画面</button></p>
    <div v-if="otherActive" class="other-game"><p>有一轮挑战尚未完成，倒计时仍在继续。</p><RouterLink :to="{ name: activeRoute }">返回当前挑战</RouterLink></div>
    <template v-else-if="!round">
      <div class="difference-source-tabs" role="group" aria-label="找茬图片来源"><button :class="{ active: sourceMode === 'library' }" :aria-pressed="sourceMode === 'library'" :disabled="preparing" @click="changeSource('library')">图片管理</button><button :class="{ active: sourceMode === 'upload' }" :aria-pressed="sourceMode === 'upload'" :disabled="preparing" @click="changeSource('upload')">上传图片</button></div>
      <div class="difference-setup"><div :inert="preparing || undefined"><PuzzleImageSource :mode="sourceMode" activity="找茬" @ready="frame = $event" @reset="frame = null" /></div><aside class="difference-settings"><h2>设置本轮挑战</h2><fieldset><legend>难度</legend><label v-for="level in DIFFERENCE_LEVELS" :key="level.id"><input v-model="levelId" type="radio" name="difference-level" :value="level.id" :disabled="preparing" /><strong>{{ level.label }}</strong><span>{{ level.count }} 处 · {{ level.seconds / 60 }} 分钟</span></label></fieldset><ChallengeMediaSettings ref="mediaSettings" /><div class="difference-rules"><h3>怎么玩</h3><p>原图与差异图都有相同的点击判定，找到后会在两侧同步圈出。差异包括局部颜色、明暗与镜像变化。</p><p>重复点击已找到的位置不扣时；点错扣 3 秒。离开页面或刷新不会暂停倒计时，超时进入全站观看任务。</p></div><button class="difference-start primary" :disabled="!frame || !mediaSettings?.ready || preparing" @click="startRound">{{ preparing ? '正在生成差异图…' : '生成差异，开始挑战' }}</button></aside></div>
    </template>
    <template v-else-if="round.phase === 'puzzle'">
      <div class="difference-round-bar"><div><strong>{{ round.source.title }}</strong><p class="difference-progress" role="status">已找到 {{ round.found.length }} / {{ round.differences.length }} 处 · 点错 {{ round.mistakes }} 次</p></div><div class="difference-timer" :class="{ urgent: secondsLeft <= 15 }" role="timer" :aria-label="`剩余 ${secondsLeft} 秒`"><Clock3 :size="20" />{{ formatTime(secondsLeft) }}</div></div>
      <div class="difference-tools"><p aria-live="polite">{{ feedback || '点击任意一侧的差异位置。键盘：方向键移动定位框，Enter 确认。' }}</p><label>对照方式<select v-model="comparisonMode"><option value="split">并排对照</option><option value="flip">切换对照</option></select></label></div>
      <p v-if="rendering" class="difference-loading" role="status">正在恢复差异图，倒计时继续…</p>
      <div v-if="modifiedImage" class="difference-comparison" :class="{ 'flip-mode': comparisonMode === 'flip' }">
        <div v-if="comparisonMode === 'flip'" class="flip-switch" role="group" aria-label="切换图片"><button :class="{ active: activeSide === 'original' }" @click="activeSide = 'original'">原图</button><button :class="{ active: activeSide === 'modified' }" @click="activeSide = 'modified'">差异图</button></div>
        <figure v-for="side in visibleSides" :key="side"><figcaption>{{ side === 'original' ? '原图' : '差异图' }}</figcaption><div class="difference-image" role="button" tabindex="0" :aria-label="`${side === 'original' ? '原图' : '差异图'}，点击差异；方向键移动，回车确认`" @click="onImageClick" @keydown="onImageKey"><img :src="side === 'original' ? round.image : modifiedImage" alt="本轮找茬画面" draggable="false" /><span v-for="region in foundRegions" :key="region.id" class="difference-mark" :style="markStyle(region)" aria-hidden="true"></span><span v-if="keyboardVisible" class="difference-cursor" :style="{ left: `${keyboardPoint.x * 100}%`, top: `${keyboardPoint.y * 100}%` }" aria-hidden="true"></span></div></figure>
      </div>
      <div class="difference-footer"><span>所有差异已在开局时固定，刷新会恢复同一组位置。</span><button @click="giveUp">放弃本轮，进入观看任务</button></div>
    </template>
    <div v-else-if="round.phase === 'watch'" class="other-game" role="status">正在进入全站观看任务…</div>
    <div v-else class="difference-complete" role="status"><CheckCircle2 :size="42" /><h2>{{ round.phase === 'solved' ? '全部找到了！' : round.phase === 'exited' ? '已接受惩罚，退出本轮' : '观看任务已完成' }}</h2><p v-if="round.phase === 'solved'">找到 {{ round.found.length }} 处差异，点错 {{ round.mistakes }} 次，本轮无需观看任务。</p><p v-else-if="round.phase === 'exited'">{{ round.exitDraw.penalty.label }}：{{ round.exitDraw.penalty.details }}</p><RouterLink v-if="round.phase === 'exited'" to="/tools/choice-wheel">查看我的惩罚任务</RouterLink><img :src="round.image" alt="本轮找茬原图" /><button class="primary" @click="newRound">选择图片，开始下一轮</button></div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { CheckCircle2, Clock3 } from '@lucide/vue'
import PuzzleImageSource from './PuzzleImageSource.vue'
import ChallengeMediaSettings from './ChallengeMediaSettings.vue'
import { useVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { DIFFERENCE_LEVELS, differenceAt, markDifference } from '../utils/spotDifferences.js'
import { renderDifferenceImage } from '../utils/differenceImage.js'
import { remainingSeconds } from '../utils/videoPuzzle.js'

const { session, storageError, activeRoute, persist, checkDeadline } = useVideoPuzzleSession()
const round = computed(() => session.value?.game === 'differences' ? session.value : null)
const otherActive = computed(() => session.value?.phase === 'puzzle' && !round.value)
const sourceMode = ref('library')
const frame = ref(null)
const mediaSettings = ref(null)
const levelId = ref('easy')
const preparing = ref(false)
const rendering = ref(false)
const modifiedImage = ref('')
const error = ref('')
const now = ref(Date.now())
const secondsLeft = computed(() => round.value ? remainingSeconds(round.value.deadline, now.value) : 0)
const feedback = ref('')
const comparisonMode = ref(window.matchMedia('(max-width: 600px)').matches ? 'flip' : 'split')
const activeSide = ref('modified')
const keyboardVisible = ref(false)
const keyboardPoint = ref({ x: 0.5, y: 0.5 })
const visibleSides = computed(() => comparisonMode.value === 'split' ? ['original', 'modified'] : [activeSide.value])
const foundRegions = computed(() => round.value?.differences.filter(region => round.value.found.includes(region.id)) || [])
let clock, feedbackTimer
let disposed = false
let renderVersion = 0
let renderedSource = '', renderedRegions = ''
function formatTime(value) { const seconds = Math.max(0, value || 0); return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}` }
function changeSource(mode) { if (preparing.value || sourceMode.value === mode) return; sourceMode.value = mode; frame.value = null; error.value = '' }
function tick() { now.value = Date.now(); checkDeadline() }
async function startRound() {
  if (!frame.value || preparing.value || session.value?.phase === 'puzzle' || session.value?.phase === 'watch') return
  const media = mediaSettings.value?.getSelection()
  if (!media) return
  preparing.value = true
  error.value = ''
  const selected = frame.value
  if (Math.min(selected.width, selected.height) < 240) { error.value = '请使用短边至少 240 像素的图片，确保差异清晰可辨。'; preparing.value = false; return }
  const level = DIFFERENCE_LEVELS.find(item => item.id === levelId.value)
  try {
    const generated = await renderDifferenceImage(selected.image, null, level.count)
    if (disposed) return
    // Another tab may have started a challenge while image generation was running.
    if (session.value?.phase === 'puzzle' || session.value?.phase === 'watch') { error.value = '已有另一轮挑战正在进行，请先完成它。'; return }
    const next = { game: 'differences', phase: 'puzzle', source: { kind: selected.kind, title: selected.title, imageId: selected.imageId }, ...media, image: selected.image, aspect: selected.aspect, levelId: level.id, seconds: level.seconds, deadline: Date.now() + level.seconds * 1000, moves: 0, mistakes: 0, found: [], differences: generated.regions, watched: 0 }
    localStorage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next))
    modifiedImage.value = generated.image
    renderedSource = next.image
    renderedRegions = JSON.stringify(next.differences)
    now.value = Date.now()
    session.value = next
  } catch (reason) { if (!disposed) error.value = reason.message || '生成或保存挑战失败，请重试。' }
  finally { if (!disposed) preparing.value = false }
}
async function restoreImage() {
  if (round.value?.phase !== 'puzzle') return
  const original = round.value.image, regions = round.value.differences
  if (modifiedImage.value && renderedSource === original && renderedRegions === JSON.stringify(regions)) return
  const version = ++renderVersion
  modifiedImage.value = ''
  rendering.value = true
  error.value = ''
  try {
    const result = await renderDifferenceImage(original, regions)
    if (disposed || version !== renderVersion) return
    modifiedImage.value = result.image
    renderedSource = original
    renderedRegions = JSON.stringify(regions)
  } catch (reason) { if (!disposed && version === renderVersion) error.value = reason.message || '恢复差异图失败，请重试。' }
  finally { if (!disposed && version === renderVersion) rendering.value = false }
}
watch([() => round.value?.image, () => round.value?.differences], restoreImage, { immediate: true })
function markStyle(region) { return { left: `${(region.x - region.rx) * 100}%`, top: `${(region.y - region.ry) * 100}%`, width: `${region.rx * 200}%`, height: `${region.ry * 200}%` } }
function choosePoint(x, y) {
  tick()
  if (round.value?.phase !== 'puzzle' || !modifiedImage.value) return
  const region = differenceAt(round.value.differences, x, y)
  const alreadyFound = region && round.value.found.includes(region.id)
  session.value = markDifference(round.value, x, y, now.value)
  feedback.value = alreadyFound ? '这一处已经找到了。' : region ? '找到了！两侧已同步标记。' : '这里没有差异，扣除 3 秒。'
  clearTimeout(feedbackTimer)
  feedbackTimer = setTimeout(() => { feedback.value = '' }, 2200)
  persist()
}
function onImageClick(event) {
  if (event.detail === 0) return
  keyboardVisible.value = false
  const box = event.currentTarget.getBoundingClientRect()
  choosePoint((event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height)
}
function onImageKey(event) {
  const direction = { ArrowLeft: [-0.01, 0], ArrowRight: [0.01, 0], ArrowUp: [0, -0.01], ArrowDown: [0, 0.01] }[event.key]
  if (!direction && !['Enter', ' '].includes(event.key)) return
  event.preventDefault()
  keyboardVisible.value = true
  if (direction) keyboardPoint.value = { x: Math.max(0, Math.min(1, keyboardPoint.value.x + direction[0])), y: Math.max(0, Math.min(1, keyboardPoint.value.y + direction[1])) }
  else choosePoint(keyboardPoint.value.x, keyboardPoint.value.y)
}
function giveUp() { if (round.value?.phase === 'puzzle') { session.value = { ...round.value, phase: 'watch', watched: 0 }; persist() } }
function newRound() {
  if (!round.value || !['solved', 'watched', 'exited'].includes(round.value.phase)) return
  renderVersion++
  session.value = null
  frame.value = null
  modifiedImage.value = ''
  feedback.value = ''
  persist()
}
function pageHide() { if (round.value) persist() }
onMounted(() => { tick(); clock = setInterval(tick, 250); window.addEventListener('pagehide', pageHide) })
onBeforeUnmount(() => { disposed = true; renderVersion++; clearInterval(clock); clearTimeout(feedbackTimer); window.removeEventListener('pagehide', pageHide); if (round.value) persist() })
</script>

<style scoped>
.difference-page { max-width: 1440px; margin: auto; color: #202330; }
.difference-heading { margin-bottom: 24px; }
.difference-heading h1 { font-size: clamp(26px, 3vw, 34px); font-weight: 750; letter-spacing: -.025em; }
.difference-heading p { margin-top: 8px; color: #686d7c; line-height: 1.8; font-size: 14px; }
button { padding: 10px 14px; border: 1px solid #e6e7ed; border-radius: 10px; background: white; color: #334155; font-size: 13px; font-weight: 600; cursor: pointer; }
button:disabled { opacity: .45; cursor: not-allowed; }
.primary { background: #4f46e5; color: white; border-color: #4f46e5; }
button.active { color: #4f46e5; background: #efedfc; border-color: #a5a2dc; }
:is(button, select, input, [tabindex]):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
.difference-source-tabs { display: flex; gap: 10px; margin-bottom: 24px; }
.difference-setup { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(300px, 1fr); gap: 28px; align-items: start; }
.difference-setup > div { min-width: 0; }
.difference-settings { border: 1px solid #e6e7ed; border-radius: 14px; background: white; padding: 24px; }
.difference-settings h2 { font-size: 18px; font-weight: 700; }
.difference-settings fieldset { margin: 22px 0; padding: 0; border: 0; }
.difference-settings legend, .difference-rules h3 { font-size: 14px; font-weight: 700; }
.difference-settings fieldset label { display: flex; align-items: center; gap: 10px; padding: 13px 0; border-bottom: 1px solid #e6e7ed; font-size: 13px; cursor: pointer; }
.difference-settings fieldset span { margin-left: auto; color: #686d7c; }
.difference-settings input { accent-color: #4f46e5; }
.difference-rules { margin-top: 24px; }
.difference-rules p { margin-top: 8px; font-size: 12px; line-height: 1.9; color: #686d7c; }
.difference-start { margin-top: 24px; width: 100%; min-height: 44px; }
.difference-round-bar { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 20px; }
.difference-round-bar strong { display: block; overflow-wrap: anywhere; }
.difference-progress { margin-top: 7px; color: #059669; font-size: 14px; font-variant-numeric: tabular-nums; }
.difference-timer { display: flex; align-items: center; gap: 8px; color: #4f46e5; font-size: 27px; font-weight: 750; font-variant-numeric: tabular-nums; flex-shrink: 0; }
.difference-timer.urgent { color: #dc2626; }
.difference-tools { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.difference-tools p { color: #686d7c; font-size: 12px; line-height: 1.8; }
.difference-tools label { display: flex; align-items: center; gap: 8px; color: #686d7c; font-size: 12px; }
.difference-tools select { padding: 8px; border: 1px solid #e6e7ed; border-radius: 8px; background: white; }
.difference-comparison { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; gap: 20px; }
.difference-comparison figure { min-width: 0; margin: 0; }
.difference-comparison figcaption { padding: 10px 0; font-size: 13px; font-weight: 700; }
.difference-image { position: relative; cursor: crosshair; border-radius: 8px; overflow: hidden; user-select: none; touch-action: manipulation; }
.difference-image img { display: block; width: 100%; height: auto; pointer-events: none; }
.difference-mark { position: absolute; border: 3px solid #10b981; border-radius: 50%; pointer-events: none; box-shadow: 0 0 0 1px white; }
.difference-cursor { position: absolute; width: 20px; height: 20px; border: 2px solid #fbbf24; border-radius: 50%; transform: translate(-50%, -50%); pointer-events: none; box-shadow: 0 0 0 1px #202330; }
.difference-comparison.flip-mode { display: block; max-width: 960px; margin: auto; }
.flip-switch { display: flex; gap: 8px; margin-bottom: 10px; }
.difference-footer { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 20px; }
.difference-footer > span, .difference-loading { font-size: 12px; color: #686d7c; line-height: 1.8; }
.difference-error { padding: 14px; margin-bottom: 16px; background: #fff7ed; border-radius: 10px; color: #9a3412; font-size: 13px; line-height: 1.8; }
.other-game { padding: 48px 20px; text-align: center; line-height: 2.4; background: white; border-radius: 14px; }
.other-game a, .difference-complete a { color: #4f46e5; text-decoration: underline; }
.difference-complete { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 36px 20px; background: white; border-radius: 14px; text-align: center; }
.difference-complete > svg { color: #059669; }
.difference-complete h2 { font-size: 26px; font-weight: 750; }
.difference-complete p { color: #686d7c; font-size: 14px; line-height: 1.8; }
.difference-complete img { max-width: 100%; width: 460px; max-height: 45vh; object-fit: contain; }
@media (max-width: 900px) { .difference-setup { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 600px) { .difference-comparison { grid-template-columns: minmax(0, 1fr); gap: 16px; } .difference-settings { padding: 20px; } .difference-timer { font-size: 23px; } }
</style>
