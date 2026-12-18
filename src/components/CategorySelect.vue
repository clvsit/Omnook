<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  options: { type: Array, default: () => [] },
  label: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
  variant: { type: String, default: 'bar' }
})

const emit = defineEmits(['update:modelValue', 'change'])
const open = ref(false)
const root = ref(null)
const current = computed(() => props.options.find((item) => item.value === props.modelValue) || props.options[0])

function toggle() {
  if (props.disabled) return
  open.value = !open.value
}

function choose(value) {
  open.value = false
  if (value === props.modelValue) return
  emit('update:modelValue', value)
  emit('change', value)
}

function onPointerDown(event) {
  if (root.value && !root.value.contains(event.target)) open.value = false
}

function onKeydown(event) {
  if (!open.value || event.key !== 'Escape') return
  event.preventDefault()
  event.stopPropagation()
  open.value = false
}

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown)
  window.addEventListener('keydown', onKeydown, true)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
  window.removeEventListener('keydown', onKeydown, true)
})
</script>

<template>
  <div ref="root" class="category-select" :class="['is-' + variant, { 'is-set': variant === 'bar' && modelValue, 'is-open': open }]">
    <button type="button" class="category-select-button" :disabled="disabled" :aria-expanded="open" aria-haspopup="listbox" @click="toggle">
      <span v-if="label" class="category-select-kicker">{{ label }}</span>
      <span class="category-select-value">{{ current?.label || '全部' }}</span>
      <svg class="category-select-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" d="m6 9 6 6 6-6" />
      </svg>
    </button>
    <div v-if="open" class="category-select-menu" role="listbox">
      <button
        v-for="option in options"
        :key="option.value || 'all'"
        type="button"
        role="option"
        :aria-selected="option.value === modelValue"
        :class="{ 'is-selected': option.value === modelValue }"
        :title="option.label"
        @click="choose(option.value)"
      >
        <span>{{ option.label }}</span>
        <svg v-if="option.value === modelValue" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="m5 12 5 5L20 7" />
        </svg>
      </button>
    </div>
  </div>
</template>

<style scoped>
.category-select {
  position: relative;
  min-width: 0;
}

.category-select-button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  height: 30px;
  padding: 0 8px 0 10px;
  border: 1px solid #d7dfd0;
  border-radius: 999px;
  background: #fffef9;
  color: #294a34;
  font-size: 12px;
  font-weight: 650;
  line-height: 1;
}

.category-select.is-set .category-select-button {
  border-color: #b7c7ae;
  background: #e7eee0;
}

.category-select.is-open .category-select-button,
.category-select-button:hover:not(:disabled) {
  border-color: #8ea684;
}

.category-select-button:focus-visible {
  outline: 2px solid #54754b;
  outline-offset: 2px;
}

.category-select-button:disabled {
  opacity: 0.45;
  cursor: default;
}

.category-select-kicker {
  color: #7d8b7c;
  font-size: 11px;
  font-weight: 700;
}

.category-select.is-set .category-select-kicker {
  color: #54754b;
}

.category-select-value {
  min-width: 0;
  max-width: 7.5rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-select-chevron {
  width: 14px;
  height: 14px;
  flex: none;
  color: #7d8b7c;
  transition: transform 160ms ease;
}

.category-select.is-open .category-select-chevron {
  transform: rotate(180deg);
}

.category-select-menu {
  position: absolute;
  z-index: 50;
  top: calc(100% + 6px);
  left: 0;
  display: grid;
  gap: 2px;
  width: max-content;
  min-width: 100%;
  max-width: 16rem;
  max-height: 240px;
  overflow: auto;
  padding: 4px;
  border: 1px solid #dce0d2;
  border-radius: 12px;
  background: #fffef9;
  box-shadow: 0 16px 40px rgb(24 37 27 / 14%);
}

.category-select-menu button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  color: #3e5144;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
}

.category-select-menu button span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-select-menu button svg {
  width: 14px;
  height: 14px;
  flex: none;
  color: #34563e;
}

.category-select-menu button:hover {
  background: #f3f6ee;
}

.category-select-menu button.is-selected {
  background: #e7eee0;
  color: #294a34;
}

.category-select.is-menu {
  display: block;
}

.category-select.is-menu .category-select-button {
  width: 100%;
  height: 34px;
  border-radius: 8px;
  background: white;
}

.category-select.is-menu .category-select-value {
  flex: 1;
  max-width: none;
  text-align: left;
}

.category-select.is-menu .category-select-menu {
  right: 0;
  width: auto;
}

@media (max-width: 639px) {
  .category-select.is-bar .category-select-kicker {
    display: none;
  }

  .category-select.is-bar .category-select-value {
    max-width: 4.5rem;
  }
}
</style>
