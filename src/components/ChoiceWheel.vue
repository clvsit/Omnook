<template>
  <section class="choice-page">
    <header class="choice-heading">
      <span class="eyebrow"><Disc3 :size="17" /> SPIN & CHOOSE</span>
      <div class="wheel-title">
        <h1>选择转盘</h1>
        <button type="button" class="wheel-star" :aria-pressed="favorite" :disabled="initializing" @click="toggleFavorite">
          <Star :size="17" :fill="favorite ? 'currentColor' : 'none'" />{{ favorite ? '已收藏' : '收藏工具' }}
        </button>
      </div>
      <p>把纠结交给转盘，用手甩出这一次的答案。</p>
      <p v-if="storageMessage" class="sync-error" role="alert">{{ storageMessage }} <button @click="sync">重试</button></p>
    </header>

    <div class="choice-layout">
      <div class="wheel-panel">
        <div class="wheel-topline"><span><i :class="{ live: busy }"></i>{{ dragging ? '拖动中' : spinning ? '惯性旋转中' : '准备就绪' }}</span><span>{{ segments.length }} 个有效选项</span></div>
        <div class="wheel-stage">
          <div class="wheel-pointer" aria-hidden="true"></div>
          <svg ref="wheel" class="wheel" :class="{ dragging }" viewBox="0 0 440 440" role="img" aria-label="选择转盘，按住盘面沿圆周拖动后松手；也可使用下方按钮旋转" @pointerdown="startDrag" @pointermove="moveDrag" @pointerup="endDrag" @pointercancel="cancelDrag" @lostpointercapture="cancelDrag" @contextmenu.prevent>
            <circle cx="220" cy="220" r="214" fill="#fff" />
            <g :transform="`rotate(${rotation} 220 220)`">
              <circle v-if="!segments.length" cx="220" cy="220" r="204" fill="#e2e8f0" />
              <g v-for="(segment, index) in segments" :key="segment.id">
                <path :d="sectorPath(segment)" :fill="colors[index % colors.length]" stroke="white" stroke-width="2"><title>{{ segment.label }} · {{ percent(segment.share) }}%</title></path>
                <text v-if="segment.end - segment.start >= 8" :transform="labelTransform(segment)" x="134" y="0" text-anchor="middle" dominant-baseline="middle" fill="white" font-size="14" font-weight="700">{{ shortLabel(segment.label) }}</text>
              </g>
            </g>
            <circle cx="220" cy="220" r="37" fill="white" stroke="#eef2ff" stroke-width="7" />
            <text x="220" y="225" text-anchor="middle" fill="#7c3aed" font-size="13" font-weight="800">{{ dragging ? '松手' : '转动' }}</text>
          </svg>
        </div>
        <p class="wheel-hint"><MousePointer2 :size="16" /> 按住盘面沿圆周甩动，松手越快，转得越久</p>
        <div class="force-meter"><span>转动力</span><div><i :style="{ width: `${Math.min(100, Math.abs(velocity) / 1440 * 100)}%` }"></i></div><strong>{{ Math.round(Math.abs(velocity)) }} °/s</strong></div>
        <button type="button" class="spin-button" :disabled="busy || !canSpin" @click="quickSpin"><RotateCw :size="18" /> 帮我转一下</button>
        <div class="wheel-result" role="status" aria-live="polite" aria-atomic="true">
          <template v-if="result"><span>这次就选</span><strong>{{ result.label }}</strong><small>指针已停稳，答案揭晓</small></template>
          <template v-else><span>{{ busy ? '让它再转一会儿…' : '等待你的第一转' }}</span><strong class="placeholder">{{ busy ? '答案正在路上' : '今天会选中什么？' }}</strong><small>{{ canSpin ? '顺时针、逆时针都可以' : '请设置至少两个有效选项' }}</small></template>
        </div>
      </div>

      <aside class="settings-panel">
        <div class="panel-heading"><div><h2>转盘选项</h2><p>先选一个主题，也可以自己定。</p></div><span class="count-badge">{{ options.length }} / 24</span></div>
        <fieldset class="group-manager" :disabled="busy">
          <legend>我的选项组合</legend>
          <label class="group-label" for="wheel-group-select">选择已保存的组合</label>
          <select id="wheel-group-select" :value="selectedGroupId" @change="selectGroup($event.target.value)">
            <option value="">当前草稿</option>
            <option v-for="group in orderedGroups" :key="group.id" :value="group.id">{{ stars.includes(group.id) ? '★ ' : '' }}{{ group.name }}（{{ group.options.length }} 项）</option>
          </select>
          <label class="group-label" for="wheel-group-name">组合名称</label>
          <input id="wheel-group-name" v-model="groupName" maxlength="40" placeholder="例如：周末活动、工作日午餐" @input="groupMessage = ''" />
          <div class="group-actions">
            <button type="button" :disabled="!canSpin || !groupName.trim()" @click="saveGroup(true) && flush()">{{ activeGroup ? '另存为新组合' : '保存为新组合' }}</button>
            <button v-if="activeGroup" type="button" :disabled="!canSpin || !groupName.trim() || !hasChanges" @click="saveGroup() && flush()">更新当前组合</button>
            <button v-if="activeGroup" type="button" :aria-pressed="stars.includes(activeGroup.id)" @click="toggleStar(activeGroup.id)">{{ stars.includes(activeGroup.id) ? '★ 已收藏组合' : '☆ 收藏组合' }}</button>
            <button v-if="activeGroup" type="button" class="delete-group" @click="deleteGroup(); flush()">删除组合</button>
          </div>
          <p class="group-hint">{{ hasChanges ? '当前修改尚未更新到组合，可更新或另存为新组合。' : groups.length ? '选择组合即可载入选项与权重，然后转动转盘。' : '编辑下方选项，命名后保存，方便下次直接选择。' }}</p>
          <p v-if="groupMessage" class="group-message" role="status">{{ groupMessage }}</p>
        </fieldset>
        <div class="preset-list"><button v-for="preset in presets" :key="preset.id" type="button" :disabled="busy" :class="{ selected: presetId === preset.id }" @click="applyPreset(preset)">{{ preset.title }}</button></div>
        <p class="weight-note">权重越大，扇区越大。权重为 0 的选项不参与选择。</p>
        <fieldset :disabled="busy" class="option-fields">
          <legend class="sr-only">编辑选项与权重</legend>
          <div class="option-table-heading"><span>选项名称</span><span>权重</span><span>占比</span><span></span></div>
          <div v-for="(option, index) in options" :key="option.id" class="option-row">
            <label class="name-input"><i :style="{ background: optionColor(option.id) }"></i><input v-model="option.label" maxlength="40" :aria-label="`选项 ${index + 1} 名称`" placeholder="输入选项" @input="markCustom" /></label>
            <input v-model.number="option.weight" class="weight-input" type="number" min="0" max="1000" step="1" :aria-label="`选项 ${index + 1} 权重`" @input="markCustom" />
            <span class="option-share">{{ percent(segments.find(s => s.id === option.id)?.share || 0) }}%</span>
            <button type="button" class="remove-option" :aria-label="`删除选项 ${index + 1}`" @click="removeOption(option.id)"><X :size="16" /></button>
          </div>
          <button type="button" class="add-option" :disabled="options.length >= 24" @click="addOption"><Plus :size="16" /> 添加选项</button>
        </fieldset>
        <p v-if="validationMessage" class="validation-message" role="status">{{ validationMessage }}</p>
        <p class="save-note">组合和草稿自动同步到工具台，收藏的组合优先显示。</p>
        <div class="history-panel">
          <div class="history-heading"><h3>使用记录 · 共 {{ uses }} 次</h3><button v-if="history.length" type="button" @click="confirmClear">清空记录</button></div>
          <p class="group-hint">{{ history.length ? '显示最近 8 次选择' : '转盘停稳后，会记录选中的结果。' }}</p>
          <ol><li v-for="item in history" :key="item.id">
            <span><strong>{{ item.label }}</strong> · {{ item.source }}</span>
            <time :datetime="item.time">{{ formatSpinTime(item.time) }}</time>
          </li></ol>
        </div>
      </aside>
    </div>
    <PenaltySettings />
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Disc3, MousePointer2, Plus, RotateCw, Star, X } from '@lucide/vue'
import { advanceSpin, angleDelta, makeSegments, normalizeAngle, releaseVelocity, selectedSegment } from '../utils/choiceWheel.js'
import { useChoiceWheelGroups, wheelId } from '../composables/useChoiceWheelGroups.js'
import { useWheelSync } from '../composables/useWheelSync.js'
import { confirmDialog } from '../composables/appDialog.js'
import PenaltySettings from './PenaltySettings.vue'

const colors = ['#8b5cf6', '#6366f1', '#0891b2', '#14b8a6', '#e9a027', '#ed8b65', '#e56898', '#b46ad7']
const presets = [
  { id: 'food', title: '今天吃什么', items: [['家常菜', 4], ['面食', 3], ['火锅', 2], ['日料', 1], ['轻食', 2], ['烧烤', 1]] },
  { id: 'break', title: '休息做什么', items: [['散步 15 分钟', 3], ['听一首歌', 3], ['看一段视频', 2], ['伸展一下', 3], ['读几页书', 2], ['喝水休息', 3]] },
  { id: 'challenge', title: '随机小挑战', items: [['整理桌面', 3], ['运动 10 分钟', 2], ['学一个新词', 3], ['写一段日记', 2], ['自由选择', 1], ['再转一次', 1]] },
]
const makeOptions = preset => preset.items.map(([label, weight]) => ({ id: wheelId(), label, weight }))
const model = useChoiceWheelGroups(makeOptions(presets[0]))
const { options, presetId, groups, selectedGroupId, groupName, groupMessage, activeGroup, hasChanges, selectGroup, saveGroup, deleteGroup } = model

const wheel = ref(null)
const rotation = ref(0)
const velocity = ref(0)
const dragging = ref(false)
const spinning = ref(false)
const result = ref(null)
const segments = computed(() => makeSegments(options.value))
const rotating = computed(() => dragging.value || spinning.value)
const { favorite, stars, history, uses, initializing, storageMessage, sync, flush, toggleFavorite, toggleStar, recordSpin, clearHistory } = useWheelSync(model, rotating)
const busy = computed(() => initializing.value || rotating.value)
const orderedGroups = computed(() => [...groups.value].sort((a, b) => Number(stars.value.includes(b.id)) - Number(stars.value.includes(a.id))))
const formatSpinTime = value => new Date(value).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
async function confirmClear() {
  if (await confirmDialog({ title: '清空使用记录', message: '所有设备的选择记录和使用次数都会清空，收藏和选项组合会保留。', confirmText: '清空', cancelText: '取消', tone: 'danger' })) {
    await clearHistory()
  }
}
const validationMessage = computed(() => {
  if (options.value.some(item => !item.label.trim() || !Number.isFinite(Number(item.weight)) || item.weight === '' || Number(item.weight) < 0 || Number(item.weight) > 1000)) return '请填写选项名称，并将权重设为 0–1000 之间的数字。'
  return segments.value.length < 2 ? '至少需要两个权重大于 0 的选项才能转动。' : ''
})
const canSpin = computed(() => !validationMessage.value)
let frame = 0
let pointerId = null
let lastPointerAngle = 0
let samples = []

watch(options, () => {
  result.value = null
  rotation.value = 0
  groupMessage.value = ''
}, { deep: true })

function markCustom() { presetId.value = 'custom' }
function applyPreset(preset) { selectGroup(''); presetId.value = preset.id; options.value = makeOptions(preset) }
function addOption() { markCustom(); options.value.push({ id: wheelId(), label: `选项 ${options.value.length + 1}`, weight: 1 }) }
function removeOption(id) { markCustom(); options.value = options.value.filter(item => item.id !== id) }
function percent(share) { return Number((share * 100).toFixed(1)) }
function optionColor(id) { const index = segments.value.findIndex(item => item.id === id); return index < 0 ? '#cbd5e1' : colors[index % colors.length] }
function shortLabel(label) { return label.length > 8 ? `${label.slice(0, 7)}…` : label }
function point(angle, radius = 204) { const rad = angle * Math.PI / 180; return [220 + radius * Math.sin(rad), 220 - radius * Math.cos(rad)] }
function sectorPath(segment) {
  if (segment.end - segment.start >= 359.999999) return 'M220 16 A204 204 0 1 1 220 424 A204 204 0 1 1 220 16 Z'
  return `M220 220 L${point(segment.start).join(' ')} A204 204 0 ${segment.end - segment.start > 180 ? 1 : 0} 1 ${point(segment.end).join(' ')} Z`
}
function labelTransform(segment) { return `translate(220 220) rotate(${(segment.start + segment.end) / 2 - 90})` }
function pointerAngle(event) {
  const bounds = wheel.value.getBoundingClientRect()
  const x = event.clientX - bounds.left - bounds.width / 2
  const y = event.clientY - bounds.top - bounds.height / 2
  return Math.hypot(x, y) < bounds.width * 0.09 ? null : Math.atan2(y, x) * 180 / Math.PI
}
function startDrag(event) {
  if (initializing.value || !canSpin.value || pointerId !== null || !event.isPrimary || event.button !== 0) return
  const angle = pointerAngle(event)
  if (angle === null) return
  event.preventDefault()
  cancelAnimationFrame(frame)
  spinning.value = false
  dragging.value = true
  result.value = null
  velocity.value = 0
  pointerId = event.pointerId
  lastPointerAngle = angle
  samples = [{ time: performance.now(), angle: rotation.value }]
  wheel.value.setPointerCapture(pointerId)
}
function moveDrag(event) {
  if (event.pointerId !== pointerId) return
  const angle = pointerAngle(event)
  if (angle === null) { samples = []; lastPointerAngle = null; velocity.value = 0; return }
  if (lastPointerAngle !== null) rotation.value += angleDelta(lastPointerAngle, angle)
  lastPointerAngle = angle
  const now = performance.now()
  samples.push({ time: now, angle: rotation.value })
  samples = samples.filter(sample => now - sample.time <= 120)
  velocity.value = releaseVelocity(samples, now)
}
function releasePointer() {
  const id = pointerId
  pointerId = null
  dragging.value = false
  if (id !== null && wheel.value?.hasPointerCapture(id)) wheel.value.releasePointerCapture(id)
}
function endDrag(event) {
  if (event.pointerId !== pointerId) return
  moveDrag(event)
  const speed = releaseVelocity(samples, performance.now())
  releasePointer()
  startSpin(speed)
}
function cancelDrag(event) {
  if (event.pointerId !== pointerId) return
  releasePointer()
  velocity.value = 0
}
function finishSpin() {
  spinning.value = false
  velocity.value = 0
  rotation.value = normalizeAngle(rotation.value)
  const selected = selectedSegment(segments.value, rotation.value)
  if (!selected) return
  result.value = { label: selected.label }
  const source = activeGroup.value?.name || presets.find(p => p.id === presetId.value)?.title || '自定义草稿'
  recordSpin(selected.label, source)
}
function startSpin(speed) {
  cancelAnimationFrame(frame)
  velocity.value = speed
  if (Math.abs(speed) < 5) { finishSpin(); return }
  spinning.value = true
  let previousTime = performance.now()
  const tick = now => {
    const next = advanceSpin(rotation.value, velocity.value, Math.max(0, (now - previousTime) / 1000))
    previousTime = now
    rotation.value = next.rotation
    velocity.value = next.velocity
    if (Math.abs(velocity.value) < 5) { finishSpin(); return }
    frame = requestAnimationFrame(tick)
  }
  frame = requestAnimationFrame(tick)
}
function quickSpin() {
  if (busy.value || !canSpin.value) return
  result.value = null
  const random = crypto.getRandomValues(new Uint32Array(2))
  // A uniform additional angle gives each sector a chance proportional to its size.
  const distance = 1080 + random[0] / 4294967296 * 360
  startSpin((random[1] % 2 ? 1 : -1) * (distance * 0.65 + 5))
}
onBeforeUnmount(() => { cancelAnimationFrame(frame); releasePointer() })
</script>

<style scoped>
.choice-page { max-width: 1320px; margin: 0 auto; color: #172033; }
.choice-heading { margin-bottom: 28px; }
.wheel-title, .wheel-star { display: flex; align-items: center; gap: 12px; }
.wheel-star { gap: 6px; padding: 8px 12px; border-radius: 12px; border: 1px solid #ddd6fe; color: #6d28d9; background: #fff; cursor: pointer; font-size: 13px; }
.wheel-star[aria-pressed=true] { background: #ede9fe; }
.choice-heading .sync-error { color: #a53712; margin-top: 8px; }
.sync-error button { text-decoration: underline; }
.eyebrow { display: flex; align-items: center; gap: 8px; color: #8b5cf6; font-size: 12px; letter-spacing: .15em; font-weight: 800; }
.choice-heading h1 { margin: 10px 0; font-size: clamp(28px, 4vw, 38px); font-weight: 800; letter-spacing: -.04em; }
.choice-heading p, .panel-heading p { color: #64748b; font-size: 14px; line-height: 1.7; }
.choice-layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(340px, .9fr); gap: 24px; align-items: start; }
.wheel-panel, .settings-panel { border: 1px solid #fff; border-radius: 28px; box-shadow: 0 12px 40px #47556909; }
.wheel-panel { padding: 24px 30px; background: radial-gradient(ellipse at 50% 30%, #ede9fe 0, #f8faff 45%, #fff 78%); }
.wheel-topline { display: flex; justify-content: space-between; gap: 12px; color: #94a3b8; font-size: 12px; }
.wheel-topline span:first-child { display: flex; align-items: center; gap: 7px; color: #64748b; }
.wheel-topline i { width: 7px; height: 7px; background: #94a3b8; border-radius: 50%; }
.wheel-topline i.live { background: #8b5cf6; box-shadow: 0 0 0 4px #ede9fe; }
.wheel-stage { position: relative; width: min(100%, 470px); margin: 25px auto 12px; }
.wheel { display: block; width: 100%; overflow: visible; cursor: grab; touch-action: none; user-select: none; filter: drop-shadow(0 12px 16px #6d28d91a); }
.wheel.dragging { cursor: grabbing; }
.wheel-pointer { position: absolute; z-index: 1; left: 50%; top: -4px; transform: translateX(-50%); width: 25px; height: 36px; background: #1e293b; clip-path: polygon(0 0, 100% 0, 100% 45%, 50% 100%, 0 45%); filter: drop-shadow(0 2px 4px #0003); pointer-events: none; }
.wheel-hint { display: flex; align-items: center; justify-content: center; gap: 6px; color: #64748b; font-size: 12px; text-align: center; line-height: 1.8; }
.force-meter { display: flex; gap: 12px; align-items: center; max-width: 350px; margin: 18px auto; font-size: 11px; color: #94a3b8; }
.force-meter > div { height: 5px; flex: 1; overflow: hidden; background: #e8eaf2; border-radius: 9px; }
.force-meter i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #a78bfa, #7c3aed); }
.force-meter strong { width: 65px; text-align: right; font-variant-numeric: tabular-nums; font-weight: 500; }
.spin-button { display: flex; align-items: center; justify-content: center; gap: 9px; width: 100%; max-width: 350px; margin: 0 auto; border: 0; border-radius: 15px; padding: 14px; background: #7c3aed; color: white; font-size: 14px; font-weight: 700; box-shadow: 0 6px 15px #7c3aed22; cursor: pointer; }
.spin-button:hover { background: #6d28d9; }
button:disabled { opacity: .45; cursor: not-allowed; }
.wheel-result { display: flex; flex-direction: column; align-items: center; gap: 6px; margin-top: 24px; padding: 20px 10px 2px; border-top: 1px solid #ede9fe; text-align: center; }
.wheel-result span { font-size: 12px; color: #8b5cf6; font-weight: 600; }
.wheel-result strong { max-width: 100%; overflow-wrap: anywhere; font-size: 26px; font-weight: 800; }
.wheel-result strong.placeholder { font-size: 21px; color: #94a3b8; }
.wheel-result small { font-size: 11px; color: #94a3b8; }
.settings-panel { padding: 26px; background: #ffffffed; }
.panel-heading, .history-heading { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.panel-heading h2 { margin-bottom: 5px; font-size: 18px; font-weight: 800; }
.panel-heading p { font-size: 12px; }
.count-badge { background: #f1f5f9; color: #64748b; border-radius: 8px; padding: 6px 9px; white-space: nowrap; font-size: 11px; }
.preset-list { display: flex; gap: 7px; flex-wrap: wrap; margin: 22px 0 14px; }
.group-manager { min-width: 0; margin: 22px 0 0; padding: 15px; border: 1px solid #ede9fe; border-radius: 14px; background: #faf9ff; }
.group-manager legend { padding: 0 5px; font-size: 13px; font-weight: 700; color: #6d28d9; }
.group-label { display: block; margin: 8px 0 6px; color: #64748b; font-size: 11px; }
.group-manager select, .group-manager input { width: 100%; min-width: 0; padding: 10px; border: 1px solid #e2e8f0; border-radius: 9px; background: white; color: #334155; font-size: 12px; }
.group-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.group-actions button { padding: 8px 10px; border: 1px solid #ddd6fe; border-radius: 8px; background: white; font-size: 12px; color: #7c3aed; cursor: pointer; }
.group-actions button:first-child { background: #7c3aed; color: white; border-color: #7c3aed; }
.group-actions button.delete-group { color: #e11d48; border-color: #ffe4e6; }
.group-hint, .group-message { margin-top: 10px; font-size: 11px; line-height: 1.8; color: #64748b; overflow-wrap: anywhere; }
.group-message { color: #7c3aed; }
.preset-list button { border: 1px solid #e2e8f0; background: white; border-radius: 10px; padding: 9px 12px; font-size: 12px; color: #64748b; cursor: pointer; }
.preset-list button.selected { background: #f5f3ff; border-color: #c4b5fd; color: #7c3aed; font-weight: 700; }
.weight-note, .save-note { font-size: 11px; color: #94a3b8; line-height: 1.8; }
.option-fields { border: 0; min-width: 0; padding: 0; margin: 20px 0 0; }
.option-table-heading, .option-row { display: grid; grid-template-columns: minmax(0, 1fr) 65px 48px 25px; gap: 8px; align-items: center; }
.option-table-heading { padding-bottom: 10px; font-size: 11px; color: #94a3b8; }
.option-table-heading span:nth-child(3) { text-align: right; }
.option-row { margin-bottom: 9px; }
.name-input { min-width: 0; display: flex; align-items: center; gap: 8px; padding: 0 10px; border: 1px solid #e2e8f0; border-radius: 10px; background: #f8fafc; }
.name-input i { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.name-input input { padding: 10px 0; width: 100%; min-width: 0; border: 0; background: transparent; outline: none; font-size: 12px; }
.name-input:focus-within { border-color: #a78bfa; box-shadow: 0 0 0 3px #f5f3ff; }
.weight-input { width: 100%; min-width: 0; border: 1px solid #e2e8f0; border-radius: 10px; background: #f8fafc; padding: 10px 6px; font-size: 12px; }
.option-share { text-align: right; font-size: 11px; color: #94a3b8; font-variant-numeric: tabular-nums; }
.remove-option { display: flex; align-items: center; justify-content: center; border: 0; padding: 5px; background: transparent; color: #94a3b8; cursor: pointer; }
.remove-option:hover { color: #e11d48; }
.add-option { display: flex; align-items: center; justify-content: center; gap: 6px; width: 100%; padding: 11px; margin-top: 12px; border: 1px dashed #c4b5fd; background: #faf9ff; border-radius: 11px; color: #8b5cf6; font-size: 12px; cursor: pointer; }
.validation-message { margin-top: 12px; color: #c2410c; font-size: 12px; line-height: 1.7; }
.save-note { margin-top: 13px; }
.history-panel { margin-top: 24px; padding-top: 20px; border-top: 1px solid #f1f5f9; }
.history-heading h3 { font-size: 13px; font-weight: 700; }
.history-heading button { border: 0; background: none; color: #94a3b8; font-size: 11px; cursor: pointer; }
.history-panel ol { list-style: none; margin: 10px 0 0; padding: 0; }
.history-panel li { display: flex; justify-content: space-between; gap: 15px; padding: 8px 0; font-size: 12px; }
.history-panel li span { overflow-wrap: anywhere; }
.history-panel time { color: #94a3b8; flex-shrink: 0; }
button:focus-visible, input:focus-visible { outline: 2px solid #a78bfa; outline-offset: 3px; }
@media (max-width: 1050px) { .choice-layout { grid-template-columns: minmax(0, 1fr); } .settings-panel { width: 100%; } }
@media (max-width: 480px) { .wheel-panel, .settings-panel { padding: 20px 16px; border-radius: 20px; } .option-table-heading, .option-row { grid-template-columns: minmax(0, 1fr) 55px 42px 24px; gap: 5px; } .wheel-hint { font-size: 11px; } }
</style>
