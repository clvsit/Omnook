<template>
  <div class="ng-bar">
    <div class="ng-actions">
      <button type="button" :disabled="busy || hasBody" @click="$emit('write')">写本章</button>
      <button type="button" :disabled="busy || !hasBody" @click="$emit('continue')">续写本章</button>
      <button type="button" :disabled="busy || !notes.trim()" @click="$emit('rewrite')">重写</button>
      <button type="button" class="ng-stop" :disabled="!busy" @click="$emit('stop')">停止</button>
      <button
        type="button"
        :disabled="busy || !hasBody || accepted"
        :title="accepted ? '已接受' : '接受本章，并异步写摘要'"
        @click="$emit('accept')"
      >接受</button>
      <button type="button" :disabled="busy || !hasPrevious" @click="$emit('restore')">恢复上一稿</button>
    </div>
    <label class="ng-target">
      约
      <input
        type="number"
        min="200"
        max="20000"
        :value="targetChars"
        :disabled="busy"
        @change="$emit('update:targetChars', clampTarget($event.target.value))"
      />
      字
    </label>
    <p v-if="hint" class="ng-hint">{{ hint }}</p>
  </div>
</template>

<script setup>
defineProps({
  busy: { type: Boolean, default: false },
  hasBody: { type: Boolean, default: false },
  hasPrevious: { type: Boolean, default: false },
  notes: { type: String, default: '' },
  accepted: { type: Boolean, default: false },
  targetChars: { type: Number, default: 3500 },
  hint: { type: String, default: '' },
})

defineEmits(['write', 'continue', 'rewrite', 'stop', 'restore', 'accept', 'update:targetChars'])

function clampTarget(value) {
  const next = Number(value)
  if (!Number.isFinite(next)) return 3500
  return Math.min(20000, Math.max(200, Math.round(next)))
}
</script>

<style scoped>
.ng-bar {
  display: grid;
  gap: 8px;
}
.ng-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.ng-actions button {
  border: 0;
  border-radius: 8px;
  padding: 7px 12px;
  background: #9a3412;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.ng-actions button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.ng-stop {
  background: #44403c !important;
}
.ng-target {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #78716c;
  font-size: 12px;
  font-weight: 700;
}
.ng-target input {
  width: 88px;
  height: 32px;
  border: 1px solid #e7e5e4;
  border-radius: 8px;
  padding: 0 8px;
  font: inherit;
}
.ng-hint {
  margin: 0;
  color: #c2410c;
  font-size: 12px;
}
</style>
