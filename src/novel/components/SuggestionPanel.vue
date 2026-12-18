<template>
  <aside v-if="visible" class="ns-suggest">
    <header>
      <h3>{{ title }}</h3>
      <button type="button" class="ns-suggest-dismiss" :disabled="busy" @click="$emit('dismiss')">丢弃</button>
    </header>
    <div class="ns-suggest-body">
      <slot />
    </div>
    <button type="button" class="ns-suggest-apply" :disabled="busy" @click="$emit('apply')">
      {{ busy ? '应用中…' : applyLabel }}
    </button>
  </aside>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  visible: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
  applyLabel: { type: String, default: '应用建议' },
})
defineEmits(['apply', 'dismiss'])
</script>

<style scoped>
.ns-suggest {
  display: grid;
  gap: 10px;
  padding: 12px;
  border: 1px dashed #fdba74;
  border-radius: 14px;
  background: #fff7ed;
}
.ns-suggest header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.ns-suggest h3 {
  margin: 0;
  font-size: 13px;
  color: #9a3412;
}
.ns-suggest-body {
  display: grid;
  gap: 8px;
  font-size: 13px;
  color: #44403c;
  line-height: 1.5;
}
.ns-suggest-apply,
.ns-suggest-dismiss {
  border: 0;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.ns-suggest-apply {
  justify-self: start;
  background: #9a3412;
  color: #fff;
}
.ns-suggest-apply:disabled,
.ns-suggest-dismiss:disabled {
  opacity: 0.6;
  cursor: wait;
}
.ns-suggest-dismiss {
  background: transparent;
  color: #b45309;
}
</style>
