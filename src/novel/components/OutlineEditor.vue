<template>
  <div class="no-editor">
    <header>
      <h2>线性大纲</h2>
      <div class="no-head-actions">
        <slot name="actions" />
        <button type="button" class="no-add" @click="addBeat">加一章</button>
      </div>
    </header>
    <p v-if="!beats.length" class="no-empty">还没有节拍。先写章标题，保存后会生成空章节。</p>
    <article v-for="(beat, index) in beats" :key="beat.localId" class="no-beat">
      <div class="no-beat-head">
        <strong>{{ index + 1 }}</strong>
        <input v-model="beat.title" placeholder="章标题" />
        <button type="button" :disabled="index === 0" @click="move(index, -1)">上</button>
        <button type="button" :disabled="index === beats.length - 1" @click="move(index, 1)">下</button>
        <button type="button" class="no-remove" @click="remove(index)">删</button>
      </div>
      <input v-model="beat.pov" placeholder="视角人物（可选）" />
      <textarea v-model="beat.summary" rows="3" placeholder="80–150 字的节拍：这一章发生什么"></textarea>
    </article>
    <button type="button" class="no-save" :disabled="saving" @click="$emit('save', serialize())">
      {{ saving ? '保存中…' : '保存大纲' }}
    </button>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  saving: { type: Boolean, default: false },
})
defineEmits(['save'])

const beats = ref([])

watch(
  () => props.modelValue,
  (value) => {
    beats.value = (value || []).map((beat, index) => ({
      localId: beat.id || `new-${index}-${beat.title || ''}`,
      id: beat.id || null,
      chapterId: beat.chapterId || null,
      title: beat.title || '',
      summary: beat.summary || '',
      pov: beat.pov || '',
    }))
  },
  { immediate: true, deep: true },
)

function addBeat() {
  beats.value.push({
    localId: `new-${Date.now()}`,
    id: null,
    chapterId: null,
    title: '',
    summary: '',
    pov: '',
  })
}

function remove(index) {
  beats.value.splice(index, 1)
}

function move(index, delta) {
  const next = index + delta
  if (next < 0 || next >= beats.value.length) return
  const copy = beats.value.slice()
  const [item] = copy.splice(index, 1)
  copy.splice(next, 0, item)
  beats.value = copy
}

function serialize() {
  return beats.value.map((beat) => ({
    id: beat.id || undefined,
    chapterId: beat.chapterId || undefined,
    title: beat.title,
    summary: beat.summary,
    pov: beat.pov || null,
  }))
}
</script>

<style scoped>
.no-editor {
  display: grid;
  gap: 12px;
}
.no-editor header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.no-head-actions {
  display: flex;
  gap: 6px;
  align-items: center;
}
.no-editor h2 {
  margin: 0;
  font-size: 15px;
}
.no-empty {
  margin: 0;
  color: #78716c;
  font-size: 13px;
}
.no-beat {
  display: grid;
  gap: 8px;
  padding: 12px;
  border: 1px solid #e7e5e4;
  border-radius: 14px;
  background: #fff;
}
.no-beat-head {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) auto auto auto;
  gap: 6px;
  align-items: center;
}
.no-beat input,
.no-beat textarea {
  width: 100%;
  border: 1px solid #e7e5e4;
  border-radius: 8px;
  padding: 7px 9px;
  font: inherit;
  background: #fafaf9;
}
.no-beat-head button,
.no-add,
.no-save {
  border: 0;
  border-radius: 8px;
  padding: 6px 10px;
  background: #fff7ed;
  color: #9a3412;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.no-remove {
  background: transparent;
}
.no-save {
  justify-self: start;
  background: #9a3412;
  color: #fff;
  padding: 9px 14px;
}
.no-save:disabled {
  opacity: 0.6;
  cursor: wait;
}
</style>
