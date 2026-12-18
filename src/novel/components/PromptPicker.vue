<template>
  <label class="np-picker">
    <span>文风 Prompt</span>
    <select :value="modelValue || ''" @change="$emit('update:modelValue', $event.target.value || null)">
      <option value="">不挂接</option>
      <option v-for="prompt in prompts" :key="prompt.id" :value="prompt.id">{{ prompt.title }}</option>
    </select>
    <small v-if="missing">原 Prompt 已删除，生成时会跳过文风段。</small>
  </label>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { listStylePrompts } from '../api.js'

const props = defineProps({
  modelValue: { type: String, default: null },
})
defineEmits(['update:modelValue'])

const prompts = ref([])

onMounted(async () => {
  try {
    const data = await listStylePrompts()
    prompts.value = (data.prompts || []).filter((item) => item.type === 'standard')
  } catch {
    prompts.value = []
  }
})

const missing = computed(() => Boolean(props.modelValue) && !prompts.value.some((item) => item.id === props.modelValue))
</script>

<style scoped>
.np-picker {
  display: grid;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #78716c;
}
.np-picker select {
  height: 38px;
  border: 1px solid #e7e5e4;
  border-radius: 10px;
  padding: 0 10px;
  background: #fff;
  color: #1c1917;
  font-size: 13px;
  font-weight: 600;
}
.np-picker small {
  color: #c2410c;
  font-weight: 600;
}
</style>
