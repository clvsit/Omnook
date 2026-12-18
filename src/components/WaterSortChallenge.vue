<template>
  <section class="water-page">
    <header class="water-heading"><h1>倒水排序</h1><p>把混在一起的颜色，慢慢归回它们的位置。</p></header>
    <p v-if="storageError || error" class="water-error" role="alert">{{ error || storageError }}</p>
    <div v-if="otherActive" class="water-other"><p>有一轮挑战尚未完成，倒计时仍在继续。</p><RouterLink :to="{ name: activeRoute }">返回当前挑战</RouterLink></div>
    <div v-else-if="!round" class="water-setup">
      <div class="water-preview-panel"><div class="water-preview-heading"><h2>先认识这组颜色</h2><span>示意关卡 · 开始后随机生成</span></div><WaterSortBoard :tubes="previewBoard" :colors="level.colors" :locked-tube="previewBoard.findLastIndex(tube => !tube.length)" disabled preview /><p>每管可装 4 格水，开局仅 1 只空管可用；另一只看视频 30 秒解锁。相同数字代表相同颜色。</p></div>
      <aside class="water-settings"><h2>设置本轮挑战</h2><fieldset><legend>选择难度</legend><label v-for="item in WATER_LEVELS" :key="item.id"><input v-model="levelId" type="radio" name="water-level" :value="item.id" /><strong>{{ item.label }}</strong><span>{{ item.colors }} 色 · {{ item.seconds / 60 }} 分钟</span></label></fieldset><ChallengeMediaSettings ref="mediaSettings" /><div class="water-rules"><h3>怎么玩</h3><p>先点有水的管，再点目标管。只能倒入空管或顶层同色的管，一次倒入连续同色的水，直到倒完或目标管装满。</p><p>每种颜色各装满一管即通关。额外空管需正常观看随机本地视频 30 秒，观看时游戏计时继续，短视频会循环。每看一个随机视频 30 秒可获得 1 次撤销机会，用于撤销最近 60 步中的一步。重置本局不重置计时，也不会返还已使用的撤销机会。离开页面或刷新也会继续计时。</p><p>超时后全站进入观看任务，完整看完视频，或转盘抽取并接受惩罚后解锁。</p></div><button class="water-start primary" :disabled="!mediaSettings?.ready" @click="startRound">生成关卡，开始倒水</button></aside>
    </div>
    <template v-else-if="round.phase === 'puzzle'">
      <div class="water-round-bar"><div><h2>{{ WATER_LEVELS.find(item => item.id === round.levelId)?.label }} · {{ round.colors }} 色挑战</h2><p class="water-progress" role="status">已归类 {{ completed }} / {{ round.colors }} 色 · 倒水 {{ round.moves }} 步</p></div><div class="water-timer" :class="{ urgent: secondsLeft <= 15 }" role="timer" :aria-label="`剩余 ${secondsLeft} 秒`"><Clock3 :size="20" />{{ formatTime(secondsLeft) }}</div></div>
      <div class="water-action-bar"><p aria-live="polite">{{ feedback || (selected === null ? '选择一只装有水的试管。' : `已选择 ${selected + 1} 号管，绿色管口表示可以倒入。`) }}</p><div><button class="water-undo" :disabled="busy || !round.history.length" @click="undo"><Undo2 :size="15" />{{ round.undoCredits > 0 ? `撤销（剩 ${round.undoCredits} 次）` : '看视频撤销' }}</button><button class="water-restart" :disabled="busy" @click="restart"><RotateCcw :size="15" />重置本局</button></div></div>
      <div class="water-playfield"><WaterSortBoard :tubes="round.tubes" :colors="round.colors" :selected="selected" :targets="targets" :disabled="busy" :flow="flow" :locked-tube="round.extraTubeUnlocked === false ? round.lockedTube : null" @select="selectTube" /></div>
      <WaterTubeUnlock v-if="adVisible && round.phase === 'puzzle'" :purpose="adPurpose" @close="adVisible = false" @complete="finishAd" />
      <div class="water-legend" aria-label="颜色图例"><span v-for="(color, index) in WATER_COLORS.slice(0, round.colors)" :key="color.name"><i :style="{ background: color.hex }"></i>{{ index + 1 }} · {{ color.name }}</span></div>
      <div class="water-footer"><span>撤销 {{ round.undos }} 次 · 重置 {{ round.restarts }} 次；可用撤销 {{ round.undoCredits || 0 }} 次；撤销和重置均不返还时间。</span><button @click="giveUp">放弃本轮，进入观看任务</button></div>
    </template>
    <div v-else-if="round.phase === 'watch'" class="water-other" role="status">正在进入全站观看任务…</div>
    <div v-else class="water-complete" role="status"><CheckCircle2 :size="42" /><h2>{{ round.phase === 'solved' ? '所有颜色归位！' : round.phase === 'exited' ? '已接受惩罚，退出本轮' : '观看任务已完成' }}</h2><p v-if="round.phase === 'solved'">完成 {{ round.colors }} 色排序，共倒水 {{ round.moves }} 步，本轮无需观看任务。</p><p v-else-if="round.phase === 'exited'">{{ round.exitDraw.penalty.label }}：{{ round.exitDraw.penalty.details }}</p><RouterLink v-if="round.phase === 'exited'" to="/tools/choice-wheel">查看我的惩罚任务</RouterLink><WaterSortBoard :tubes="round.tubes" :colors="round.colors" disabled preview /><button class="primary" @click="newRound">再来一局</button></div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { CheckCircle2, Clock3, RotateCcw, Undo2 } from '@lucide/vue'
import ChallengeMediaSettings from './ChallengeMediaSettings.vue'
import WaterSortBoard from './WaterSortBoard.vue'
import WaterTubeUnlock from './WaterTubeUnlock.vue'
import { useVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { remainingSeconds } from '../utils/videoPuzzle.js'
import { WATER_COLORS, WATER_LEVELS, completedWaterTubes, generateWaterBoard, isWaterTubeLocked, waterTubeLock, pourWaterRound, restartWaterRound, undoWaterRound, waterPour } from '../utils/waterSort.js'

const { session, storageError, persist, checkDeadline, activeRoute } = useVideoPuzzleSession()
const round = computed(() => session.value?.game === 'water' ? session.value : null)
const otherActive = computed(() => session.value?.phase === 'puzzle' && !round.value)
const levelId = ref('easy')
const level = computed(() => WATER_LEVELS.find(item => item.id === levelId.value))
const previewBoard = computed(() => generateWaterBoard(level.value.colors, () => 0.42).tubes)
const mediaSettings = ref(null)
const now = ref(Date.now())
const secondsLeft = computed(() => round.value ? remainingSeconds(round.value.deadline, now.value) : 0)
const selected = ref(null)
const adVisible = ref(false)
const adPurpose = ref('tube')
const flow = ref(null)
const busy = computed(() => !!flow.value)
const completed = computed(() => completedWaterTubes(round.value?.tubes || []))
const targets = computed(() => round.value && selected.value !== null ? round.value.tubes.map((_, index) => !isWaterTubeLocked(round.value, index) && waterPour(round.value.tubes, selected.value, index) ? index : -1).filter(index => index >= 0) : [])
const error = ref('')
const feedback = ref('')
let clock, flowTimer, feedbackTimer
function formatTime(value) { const seconds = Math.max(0, value || 0); return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}` }
function tick() { now.value = Date.now(); checkDeadline() }
function say(message) { feedback.value = message; clearTimeout(feedbackTimer); feedbackTimer = setTimeout(() => { feedback.value = '' }, 2500) }
function startRound() {
  if (session.value?.phase === 'puzzle' || session.value?.phase === 'watch') return
  const media = mediaSettings.value?.getSelection()
  if (!media) return
  error.value = ''
  try {
    const generated = generateWaterBoard(level.value.colors)
    const next = { game: 'water', phase: 'puzzle', ...media, levelId: level.value.id, colors: level.value.colors, seconds: level.value.seconds, deadline: Date.now() + level.value.seconds * 1000, ...waterTubeLock(generated.tubes), tubes: generated.tubes, initialTubes: generated.tubes.map(tube => [...tube]), history: [], moves: 0, undos: 0, undoCredits: 0, adUndo: null, restarts: 0, watched: 0 }
    localStorage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next))
    session.value = next
    selected.value = null
    feedback.value = ''
    now.value = Date.now()
  } catch (reason) { error.value = reason.message || '关卡保存失败，请检查本地存储后重试。' }
}
function selectTube(index) {
  tick()
  if (round.value?.phase !== 'puzzle' || busy.value) return
  if (isWaterTubeLocked(round.value, index)) { selected.value = null; adPurpose.value = 'tube'; adVisible.value = true; return }
  const tube = round.value.tubes[index]
  if (selected.value === null) { if (!tube.length) say('先选择一只有水的试管。'); else selected.value = index; return }
  if (selected.value === index) { selected.value = null; return }
  const from = selected.value
  const poured = waterPour(round.value.tubes, from, index)
  if (!poured) {
    say(tube.length === 4 ? '目标管已满。可选择其他管，或重新选择水源。' : '只能倒入空管或顶层同色的管。')
    return
  }
  session.value = pourWaterRound(round.value, from, index, now.value)
  selected.value = null
  persist()
  if (round.value.phase === 'puzzle') {
    flow.value = { from, to: index, color: poured.color }
    clearTimeout(flowTimer)
    flowTimer = setTimeout(() => { flow.value = null }, 320)
    say(`从 ${from + 1} 号管向 ${index + 1} 号管倒入 ${poured.amount} 格${WATER_COLORS[poured.color].name}水。`)
  }
}
function finishAd() {
  adVisible.value = false
  say(adPurpose.value === 'undo' ? '已获得 1 次撤销机会，点击撤销使用。' : '额外空管已解锁。')
}
function undo() {
  tick()
  if (round.value?.phase !== 'puzzle' || busy.value || !round.value.history.length) return
  if (!(round.value.undoCredits > 0)) { selected.value = null; adPurpose.value = 'undo'; adVisible.value = true; return }
  session.value = undoWaterRound(round.value, now.value)
  selected.value = null
  persist()
  say('已消耗 1 次机会撤销上一步，倒计时保持不变。')
}
function restart() { tick(); if (round.value?.phase !== 'puzzle' || busy.value) return; session.value = restartWaterRound(round.value, now.value); selected.value = null; persist(); say('已恢复开局水位，倒计时保持不变。') }
function giveUp() { if (round.value?.phase === 'puzzle') { session.value = { ...round.value, phase: 'watch', watched: 0 }; persist() } }
function newRound() { if (round.value && ['solved', 'watched', 'exited'].includes(round.value.phase)) { session.value = null; selected.value = null; flow.value = null; adVisible.value = false; feedback.value = ''; persist() } }
function pageHide() { if (round.value) persist() }
onMounted(() => { tick(); clock = setInterval(tick, 250); window.addEventListener('pagehide', pageHide) })
onBeforeUnmount(() => { clearInterval(clock); clearTimeout(flowTimer); clearTimeout(feedbackTimer); window.removeEventListener('pagehide', pageHide); if (round.value) persist() })
</script>

<style scoped>
.water-page { max-width: 1320px; margin: auto; color: #202330; }
.water-heading { margin-bottom: 26px; }
.water-heading h1 { font-size: clamp(26px, 3vw, 34px); font-weight: 750; letter-spacing: -.025em; }
.water-heading p { margin-top: 8px; color: #686d7c; font-size: 14px; line-height: 1.8; }
button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; padding: 10px 14px; border: 1px solid #e6e7ed; border-radius: 10px; background: white; color: #334155; font-size: 13px; font-weight: 600; cursor: pointer; }
button:disabled { opacity: .45; cursor: not-allowed; }
button.primary { background: #4f46e5; border-color: #4f46e5; color: white; }
:is(button, input):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
.water-setup { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(300px, 1fr); gap: 28px; align-items: start; }
.water-preview-panel, .water-playfield { border-radius: 14px; background: #edf2f7; }
.water-preview-panel { padding: 20px 14px; }
.water-preview-heading { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; padding: 0 8px; }
.water-preview-heading h2 { font-size: 16px; font-weight: 700; }
.water-preview-heading span, .water-preview-panel > p { color: #686d7c; font-size: 12px; line-height: 1.8; }
.water-preview-panel > p { text-align: center; margin-top: 12px; }
.water-settings { padding: 24px; border: 1px solid #e6e7ed; border-radius: 14px; background: white; }
.water-settings h2 { font-size: 18px; font-weight: 700; }
.water-settings fieldset { padding: 0; border: 0; margin: 22px 0; }
.water-settings legend, .water-rules h3 { font-size: 14px; font-weight: 700; }
.water-settings fieldset label { display: flex; align-items: center; gap: 10px; padding: 13px 0; border-bottom: 1px solid #e6e7ed; font-size: 13px; cursor: pointer; }
.water-settings fieldset span { margin-left: auto; color: #686d7c; }
.water-settings input { accent-color: #4f46e5; }
.water-rules { margin-top: 24px; }
.water-rules p { margin-top: 8px; color: #686d7c; font-size: 12px; line-height: 1.9; }
.water-start { width: 100%; margin-top: 24px; min-height: 44px; }
.water-round-bar { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 20px; }
.water-round-bar h2 { font-weight: 700; font-size: 16px; }
.water-progress { margin-top: 7px; font-size: 14px; color: #059669; font-variant-numeric: tabular-nums; }
.water-timer { display: flex; align-items: center; gap: 8px; font-size: 27px; font-weight: 750; color: #4f46e5; font-variant-numeric: tabular-nums; }
.water-timer.urgent { color: #dc2626; }
.water-action-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; }
.water-action-bar > p { color: #686d7c; font-size: 12px; line-height: 1.8; }
.water-action-bar > div { display: flex; gap: 8px; }
.water-playfield { padding: 12px; }
.water-legend { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px 20px; margin-top: 20px; }
.water-legend > span { display: flex; align-items: center; gap: 7px; color: #686d7c; font-size: 12px; }
.water-legend i { width: 10px; height: 10px; border-radius: 50%; }
.water-footer { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 24px; }
.water-footer > span { color: #686d7c; font-size: 12px; line-height: 1.8; }
.water-error { padding: 14px; margin-bottom: 18px; border-radius: 10px; background: #fff7ed; color: #9a3412; font-size: 13px; line-height: 1.8; }
.water-other { padding: 48px 20px; background: white; border-radius: 14px; text-align: center; line-height: 2.4; }
.water-other a, .water-complete a { color: #4f46e5; text-decoration: underline; }
.water-complete { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 36px 20px; border-radius: 14px; background: white; text-align: center; }
.water-complete > svg { color: #059669; }
.water-complete h2 { font-size: 26px; font-weight: 750; }
.water-complete p { color: #686d7c; font-size: 14px; line-height: 1.8; }
.water-complete :deep(.water-board) { width: 100%; max-width: 700px; }
@media (max-width: 900px) { .water-setup { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 600px) { .water-settings { padding: 20px; } .water-playfield { padding: 6px; } .water-timer { font-size: 23px; } }
</style>
