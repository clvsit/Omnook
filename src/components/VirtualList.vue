<template>
  <div ref="viewport" class="virtual-list" role="list" :aria-label="label" tabindex="0" @scroll.passive="schedule">
    <div class="virtual-list-space" :style="{ height: layout.height + 'px' }">
      <template v-for="row in renderedRows" :key="row.cells[0].key">
        <div v-for="(cell, column) in row.cells" :key="cell.key" v-measure="cell.key" class="virtual-list-cell"
          role="listitem" :aria-posinset="cell.index + 1" :aria-setsize="items.length"
          :style="{ top: row.top + 'px', left: column * (cellWidth + gap) + 'px', width: cellWidth + 'px' }">
          <slot :item="cell.item" :index="cell.index" />
        </div>
      </template>
    </div>
    <slot name="empty" v-if="!items.length" />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { buildRows, visibleRows } from '../composables/virtualRows.js'
const props = defineProps({
  items: { type: Array, required: true },
  itemKey: { type: [String, Function], default: 'id' },
  estimate: { type: Number, default: 100 },
  gap: { type: Number, default: 0 },
  minItemWidth: { type: Number, default: 0 },
  maxColumns: { type: Number, default: 4 },
  resetKey: { type: String, default: '' },
  revealKey: { type: [String, Number], default: null },
  label: { type: String, default: '列表' },
})
const viewport = ref(null), width = ref(500), height = ref(600), top = ref(0), revision = ref(0)
const heights = new Map()
let frame = 0, disposed = false, viewportObserver, cellObserver
const keyOf = item => typeof props.itemKey === 'function' ? props.itemKey(item) : item[props.itemKey]
const columns = computed(() => props.minItemWidth ? Math.min(props.maxColumns, Math.max(1, Math.floor((width.value + props.gap) / (props.minItemWidth + props.gap)))) : 1)
const cellWidth = computed(() => Math.max(1, (width.value - (columns.value - 1) * props.gap) / columns.value))
const layout = computed(() => { revision.value; return buildRows(props.items, keyOf, columns.value, props.estimate, heights, props.gap) })
const renderedRows = computed(() => visibleRows(layout.value.rows, Math.max(0, top.value - height.value), top.value + height.value * 2))
function schedule() {
  if (frame || disposed) return
  frame = requestAnimationFrame(() => { frame = 0; if (viewport.value) top.value = viewport.value.scrollTop })
}
function reset() {
  if (viewport.value) viewport.value.scrollTop = 0
  top.value = 0
}
function scrollToKey(key) {
  const index = props.items.findIndex(item => keyOf(item) === key)
  if (index < 0 || !viewport.value) return false
  const row = layout.value.rows[Math.floor(index / columns.value)]
  viewport.value.scrollTop = Math.max(0, row.top - (height.value - row.height) / 2)
  top.value = viewport.value.scrollTop
  return true
}
const vMeasure = {
  mounted(el, binding) {
    el.__virtualKey = binding.value
    if (!cellObserver) cellObserver = new ResizeObserver(entries => {
      const el = viewport.value
      const atBottom = el && el.scrollTop > 0 && el.scrollTop + el.clientHeight >= el.scrollHeight - 2
      const anchor = visibleRows(layout.value.rows, top.value, top.value + 1)[0]
      const anchorKey = anchor?.cells[0].key
      const oldTop = anchor?.top || 0
      let changed = false
      for (const { target } of entries) {
        if (!target.isConnected) continue
        const size = target.getBoundingClientRect().height
        if (size > 0 && Math.abs((heights.get(target.__virtualKey) ?? props.estimate) - size) > .5) {
          heights.set(target.__virtualKey, size); changed = true
        }
      }
      if (changed) {
        revision.value++
        // Keep the first visible row stable as image/line heights become known.
        if (atBottom) {
          nextTick(() => {
            if (disposed || !viewport.value) return
            viewport.value.scrollTop = viewport.value.scrollHeight
            schedule()
          })
        } else if (anchorKey !== undefined && viewport.value) {
          const index = props.items.findIndex(item => keyOf(item) === anchorKey)
          const nextTop = layout.value.rows[Math.floor(index / columns.value)]?.top
          if (nextTop !== undefined && top.value > 0) {
            const delta = nextTop - oldTop
            nextTick(() => {
              if (disposed || !viewport.value) return
              viewport.value.scrollTop += delta
              schedule()
            })
          }
        }
      }
    })
    cellObserver.observe(el)
  },
  unmounted(el) { cellObserver?.unobserve(el) },
}
watch(viewport, el => {
  viewportObserver?.disconnect()
  if (!el) return
  viewportObserver = new ResizeObserver(() => {
    const styles = getComputedStyle(el)
    const nextWidth = el.clientWidth - parseFloat(styles.paddingLeft || 0) - parseFloat(styles.paddingRight || 0)
    if (Math.abs(nextWidth - width.value) > .5) { heights.clear(); revision.value++; width.value = nextWidth }
    height.value = el.clientHeight || 600
    schedule()
  })
  viewportObserver.observe(el)
}, { flush: 'post' })
watch(() => props.resetKey, reset)
watch(() => props.revealKey, key => nextTick(() => scrollToKey(key)), { immediate: true })
watch(() => props.items, () => {
  // Drop measurements for removed records without retaining entire historical lists.
  const keys = new Set(props.items.map(keyOf))
  for (const key of heights.keys()) if (!keys.has(key)) heights.delete(key)
  schedule()
})
onBeforeUnmount(() => { disposed = true; cancelAnimationFrame(frame); viewportObserver?.disconnect(); cellObserver?.disconnect() })
defineExpose({ scrollToKey, reset })
</script>

<style scoped>
.virtual-list { min-height: 0; overflow-y: auto; overflow-anchor: none; }
.virtual-list-space { position: relative; width: 100%; }
.virtual-list-cell { position: absolute; display: flow-root; min-width: 0; }
</style>
