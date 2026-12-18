<template>
  <div ref="board" class="water-board" :class="{ 'water-preview': preview }" :style="{ '--water-columns': columns, '--water-mobile-columns': colors === 4 ? 3 : 4 }">
    <button v-for="(tube, index) in tubes" :key="index" :ref="element => setTube(element, index)" type="button" class="water-tube" :class="{ selected: selected === index, available: targets.includes(index), pouring: flow?.from === index, receiving: flow?.to === index, complete: complete(tube), locked: lockedTube === index }" :disabled="disabled" :aria-label="lockedTube === index ? `${index + 1} 号管，观看视频 30 秒后解锁` : tubeLabel(tube, index)" :aria-pressed="selected === index" @click="$emit('select', index)">
      <span class="tube-visual"><span class="tube-rim"></span><span class="tube-vessel"><span v-for="slot in WATER_CAPACITY" :key="slot" class="water-layer" :style="{ bottom: `${(slot - 1) * 25}%`, backgroundColor: tube[slot - 1] === undefined ? 'transparent' : WATER_COLORS[tube[slot - 1]].hex }"><span v-if="tube[slot - 1] !== undefined">{{ tube[slot - 1] + 1 }}</span></span><span v-if="!tube.length" class="tube-empty">空</span><span class="tube-gloss"></span></span></span>
      <span v-if="lockedTube === index" class="tube-lock-label"><Lock :size="16" />视频 30 秒<br />解锁空管</span>
      <span class="tube-label">{{ index + 1 }} 号管 <Check v-if="complete(tube)" :size="13" aria-hidden="true" /></span>
    </button>
    <svg v-if="stream && flow" class="water-stream" :viewBox="`0 0 ${stream.width} ${stream.height}`" preserveAspectRatio="none" aria-hidden="true"><path :d="stream.path" :stroke="WATER_COLORS[flow.color].hex" fill="none" stroke-width="6" stroke-linecap="round" /></svg>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { Check, Lock } from '@lucide/vue'
import { WATER_CAPACITY, WATER_COLORS } from '../utils/waterSort.js'
const props = defineProps({ tubes: { type: Array, required: true }, colors: { type: Number, required: true }, selected: { default: null }, targets: { type: Array, default: () => [] }, disabled: Boolean, preview: Boolean, flow: { default: null }, lockedTube: { default: null } })
defineEmits(['select'])
const board = ref(null)
const tubeElements = new Map()
const stream = ref(null)
const columns = computed(() => props.colors / 2 + 1)
function setTube(element, index) { if (element) tubeElements.set(index, element); else tubeElements.delete(index) }
function complete(tube) { return tube.length === WATER_CAPACITY && tube.every(color => color === tube[0]) }
function tubeLabel(tube, index) { return `${index + 1} 号管，${tube.length ? `从底到顶：${tube.map(color => WATER_COLORS[color].name).join('、')}` : '空管'}${complete(tube) ? '，已归类完成' : ''}` }
watch(() => props.flow, async flow => {
  stream.value = null
  if (!flow) return
  await nextTick()
  const container = board.value?.getBoundingClientRect()
  const from = tubeElements.get(flow.from)?.querySelector('.tube-vessel')?.getBoundingClientRect()
  const to = tubeElements.get(flow.to)?.querySelector('.tube-vessel')?.getBoundingClientRect()
  if (!container || !from || !to || props.flow !== flow) return
  const x1 = from.left + from.width / 2 - container.left, y1 = from.top - container.top + 4
  const x2 = to.left + to.width / 2 - container.left, y2 = to.top - container.top + 4
  stream.value = { width: container.width, height: container.height, path: `M${x1} ${y1} Q${(x1 + x2) / 2} ${Math.min(y1, y2) - 35} ${x2} ${y2}` }
}, { flush: 'post' })
</script>

<style scoped>
.water-board { position: relative; display: grid; grid-template-columns: repeat(var(--water-columns), minmax(0, 1fr)); gap: 22px 18px; max-width: 900px; margin: auto; padding: 36px 18px 18px; }
.water-tube { display: flex; flex-direction: column; align-items: center; gap: 16px; min-width: 0; padding: 10px 4px; border: 1px solid transparent; border-radius: 14px; background: transparent; cursor: pointer; color: #475569; }
.water-tube:focus-visible { outline: 3px solid #8178ed; outline-offset: 2px; }
.water-tube:not(:disabled):hover { background: #ffffff99; }
.water-tube:disabled { cursor: default; }
.tube-visual { display: block; position: relative; width: 64px; height: 184px; transition: transform .2s ease; }
.tube-rim { position: absolute; z-index: 1; width: 72px; height: 8px; left: -4px; top: -4px; border: 2px solid #a1abba; border-radius: 5px; background: #f8fafc; }
.tube-vessel { display: block; position: relative; width: 100%; height: 100%; overflow: hidden; border: 2px solid #a1abba; border-top: 0; border-radius: 0 0 25px 25px; background: #ffffffbb; }
.water-layer { position: absolute; left: 0; right: 0; height: 25%; display: flex; align-items: center; justify-content: center; color: #172033; font-size: 12px; font-weight: 750; transition: background-color .24s; }
.tube-gloss { position: absolute; top: 10px; bottom: 20px; width: 4px; left: 7px; border-radius: 4px; background: #ffffff66; pointer-events: none; }
.tube-empty { position: absolute; top: 45%; left: 0; right: 0; color: #a1abba; font-size: 12px; text-align: center; }
.tube-label { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; white-space: nowrap; }
.selected .tube-visual { transform: translateY(-12px); }
.water-tube.locked { position: relative; }
.locked .tube-vessel { background: #e2e8f0; border-style: dashed; }
.locked .tube-empty { visibility: hidden; }
.tube-lock-label { position: absolute; top: 64px; left: 50%; transform: translateX(-50%); display: flex; flex-direction: column; align-items: center; gap: 5px; color: #64748b; font-size: 10px; line-height: 1.5; white-space: nowrap; }
.water-preview .tube-lock-label { top: 42px; }
.selected .tube-rim, .selected .tube-vessel { border-color: #4f46e5; }
.available .tube-rim { border-color: #059669; background: #d1fae5; }
.complete .tube-label { color: #059669; font-weight: 700; }
.pouring .tube-visual { transform: translateY(-12px) rotate(-12deg); }
.receiving .tube-rim { border-color: #059669; }
.water-stream { position: absolute; z-index: 3; inset: 0; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
.water-stream path { stroke-dasharray: 8 5; animation: flowing .35s linear infinite; }
.water-preview { padding-top: 26px; gap: 14px 10px; }
.water-preview .tube-visual { width: 48px; height: 140px; }
.water-preview .tube-rim { width: 56px; }
@keyframes flowing { to { stroke-dashoffset: -26; } }
@media (max-width: 600px) { .water-board { grid-template-columns: repeat(var(--water-mobile-columns), minmax(0, 1fr)); gap: 18px 8px; padding: 24px 6px 10px; } .tube-visual { width: 48px; height: 148px; } .tube-rim { width: 56px; } .water-tube { gap: 12px; } .tube-label { font-size: 11px; } .water-preview .tube-visual { height: 120px; } }
@media (prefers-reduced-motion: reduce) { .tube-visual, .water-layer { transition: none; } .water-stream path { animation: none; } }
</style>
