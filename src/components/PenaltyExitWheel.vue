<template>
  <section class="exit-panel">
    <div class="exit-heading"><div><h2>需要提前退出？</h2><p>转盘从惩罚列表中抽取一项，接受任务后退出观看。本轮只抽一次。</p></div><button v-if="!opened" class="exit-open" @click="openWheel">转盘抽惩罚退出</button></div>
    <div v-if="opened" class="exit-content">
      <div class="exit-wheel-wrap"><span class="exit-pointer" aria-hidden="true"></span><svg class="exit-wheel" viewBox="0 0 400 400" role="img" aria-label="提前退出惩罚转盘" :style="{ transform: `rotate(${rotation}deg)`, transition: animate ? 'transform 4s cubic-bezier(.12,.7,.12,1)' : 'none' }"><g v-for="(segment, index) in segments" :key="segment.id"><path :d="sectorPath(segment)" :fill="colors[index % colors.length]" stroke="white" stroke-width="2" /><text :transform="`translate(200 200) rotate(${(segment.start + segment.end) / 2 - 90})`" x="125" y="0" text-anchor="middle" dominant-baseline="middle" fill="white" font-size="11" font-weight="700">{{ segment.label.slice(0, 8) }}</text><title>{{ segment.label }}：{{ segment.details }}</title></g><circle cx="200" cy="200" r="28" fill="white" /></svg></div>
      <div class="exit-result" aria-live="polite">
        <template v-if="draw && ready"><span class="exit-category">{{ draw.penalty.category }}</span><h3>{{ draw.penalty.label }}</h3><p>{{ draw.penalty.details }}</p><p class="exit-note">接受后解除本次观看锁定，任务记录到“选择转盘 → 我的惩罚任务”，完成后自行勾选。</p><button class="accept-penalty" @click="accept">接受惩罚并退出观看</button></template>
        <template v-else><h3>{{ draw ? '正在抽取惩罚…' : '先抽签，再决定退出' }}</h3><p>{{ draw ? '结果已保存，刷新也不会重新抽取。' : '按各条目的权重抽取，不能反复重抽。也可以继续完整观看原视频。' }}</p><button class="draw-penalty" :disabled="!!draw" @click="spin">{{ draw ? '转盘旋转中…' : '转动转盘，抽取惩罚' }}</button></template>
        <button class="continue-watch" @click="opened = false">收起转盘，继续观看</button>
        <p v-if="error" class="exit-error" role="alert">{{ error }}</p>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { useVideoPuzzleSession } from '../composables/useVideoPuzzleSession.js'
import { makeSegments } from '../utils/choiceWheel.js'
import { DEFAULT_EXIT_PENALTIES, PENALTY_LIST_KEY, validPenaltyList } from '../utils/exitPenalties.js'

const { session, drawExitPenalty, acceptPenaltyExit, storageError } = useVideoPuzzleSession()
const draw = computed(() => session.value?.exitDraw)
const opened = ref(!!draw.value)
const options = ref(DEFAULT_EXIT_PENALTIES.map(item => ({ ...item })))
const rotation = ref(draw.value?.rotation || 0)
const animate = ref(false)
const error = ref('')
const now = ref(Date.now())
const ready = computed(() => draw.value && now.value >= draw.value.drawnAt + 4200)
const segments = computed(() => makeSegments(draw.value?.options || options.value))
const colors = ['#6366f1', '#8b5cf6', '#0d9488', '#0284c7', '#b45309', '#be185d']
let timer = setInterval(() => { now.value = Date.now() }, 100)
let animationFrame = 0
function openWheel() {
  document.querySelector('.required-player')?.pause()
  error.value = ''
  try { const saved = JSON.parse(localStorage.getItem(PENALTY_LIST_KEY) || 'null'); if (validPenaltyList(saved)) options.value = saved }
  catch { error.value = '无法读取自定义惩罚列表，本次使用内置列表。' }
  opened.value = true
}
function point(angle) { const rad = angle * Math.PI / 180; return `${200 + 194 * Math.sin(rad)} ${200 - 194 * Math.cos(rad)}` }
function sectorPath(segment) { return `M200 200 L${point(segment.start)} A194 194 0 ${segment.end - segment.start > 180 ? 1 : 0} 1 ${point(segment.end)} Z` }
async function spin() {
  if (draw.value) return
  const result = drawExitPenalty(options.value)
  if (!result) { error.value = storageError.value; return }
  animate.value = true
  await nextTick()
  animationFrame = requestAnimationFrame(() => { rotation.value = result.rotation })
}
function accept() { if (ready.value && !acceptPenaltyExit()) error.value = storageError.value }
onBeforeUnmount(() => { clearInterval(timer); cancelAnimationFrame(animationFrame) })
</script>

<style scoped>
.exit-panel { max-width: 1320px; margin: 28px auto 0; padding-top: 24px; border-top: 1px solid #e6e7ed; color: #202330; }
.exit-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.exit-heading h2 { font-size: 18px; font-weight: 700; }
.exit-heading p, .exit-result p { margin-top: 8px; font-size: 13px; line-height: 1.9; color: #686d7c; }
button { padding: 11px 15px; border: 1px solid #d9d6ef; border-radius: 10px; background: white; color: #4f46e5; font-size: 13px; font-weight: 600; cursor: pointer; }
button:disabled { opacity: .5; cursor: wait; }
button:focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
.exit-content { display: grid; grid-template-columns: minmax(240px, 380px) minmax(0, 1fr); align-items: center; gap: 36px; margin-top: 28px; }
.exit-wheel-wrap { position: relative; width: 100%; max-width: 380px; margin: auto; }
.exit-wheel { width: 100%; display: block; }
.exit-pointer { position: absolute; z-index: 1; top: -2px; left: 50%; transform: translateX(-50%); width: 22px; height: 30px; clip-path: polygon(0 0,100% 0,50% 100%); background: #202330; }
.exit-category { color: #4f46e5; font-size: 12px; font-weight: 600; }
.exit-result h3 { margin-top: 8px; font-size: 24px; font-weight: 750; }
.exit-result .exit-note { font-size: 12px; }
.accept-penalty, .draw-penalty { display: block; margin-top: 20px; background: #4f46e5; color: white; border-color: #4f46e5; }
.continue-watch { margin-top: 12px; }
.exit-result .exit-error { color: #b45309; }
@media (max-width: 700px) { .exit-content { grid-template-columns: minmax(0, 1fr); gap: 20px; } .exit-wheel-wrap { max-width: 320px; } }
@media (prefers-reduced-motion: reduce) { .exit-wheel { transition: none !important; } }
</style>
