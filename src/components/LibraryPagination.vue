<script setup>
import { pageSizes } from '../composables/useLibraryPageSize.js'
defineProps({ label: { type: String, required: true }, unit: { type: String, required: true }, pageCount: { type: Number, required: true }, disabled: Boolean })
const page = defineModel('page', { type: Number, required: true })
const pageSize = defineModel('pageSize', { type: Number, required: true })
</script>

<template>
  <nav :aria-label="label + '分页'">
    <select v-model.number="pageSize" aria-label="每页显示数量" :disabled="disabled">
      <option v-for="size in pageSizes" :key="size" :value="size">每页 {{ size }} {{ unit }}</option>
    </select>
    <button type="button" :disabled="disabled || page === 1" @click="page--">上一页</button>
    <select v-model.number="page" :aria-label="'跳转到' + label + '页'" :disabled="disabled">
      <option v-for="n in pageCount" :key="n" :value="n">{{ n }} / {{ pageCount }} 页</option>
    </select>
    <button type="button" :disabled="disabled || page === pageCount" @click="page++">下一页</button>
  </nav>
</template>

<style scoped>
nav { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px; }
button, select {
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid #e6e7ed;
  border-radius: 7px;
  background: #fff;
  color: #202330;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
button:enabled:hover { color: #4f46e5; background: #efedfc; }
:disabled { opacity: .45; cursor: not-allowed; }
:focus-visible { outline: 2px solid #8178ed; outline-offset: 2px; }
@media (max-width: 480px) {
  nav { gap: 4px; }
  button, select { padding-inline: 4px; font-size: 12px; }
}
</style>
