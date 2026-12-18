<template>
  <article class="nc-card">
    <header>
      <input v-model="draft.name" placeholder="姓名" @change="emitSave" />
      <button type="button" class="nc-delete" @click="$emit('remove')">删除</button>
    </header>
    <input v-model="draft.role" placeholder="身份 / 作用" @change="emitSave" />
    <input v-model="draft.aliases" placeholder="别名" @change="emitSave" />
    <textarea v-model="draft.appearance" placeholder="外形" rows="2" @change="emitSave"></textarea>
    <textarea v-model="draft.personality" placeholder="性格" rows="2" @change="emitSave"></textarea>
    <textarea v-model="draft.goals" placeholder="目标" rows="2" @change="emitSave"></textarea>
    <textarea v-model="draft.secrets" placeholder="不可违反的设定 / 秘密" rows="2" @change="emitSave"></textarea>
    <textarea v-model="draft.notes" placeholder="备注" rows="2" @change="emitSave"></textarea>
  </article>
</template>

<script setup>
import { reactive, watch } from 'vue'

const props = defineProps({
  character: { type: Object, required: true },
})
const emit = defineEmits(['save', 'remove'])

const draft = reactive(copy(props.character))

watch(
  () => props.character,
  (value) => Object.assign(draft, copy(value)),
  { deep: true },
)

function copy(value) {
  return {
    name: value.name || '',
    role: value.role || '',
    aliases: value.aliases || '',
    appearance: value.appearance || '',
    personality: value.personality || '',
    goals: value.goals || '',
    secrets: value.secrets || '',
    notes: value.notes || '',
  }
}

function emitSave() {
  emit('save', { ...draft })
}
</script>

<style scoped>
.nc-card {
  display: grid;
  gap: 8px;
  padding: 12px;
  border: 1px solid #e7e5e4;
  border-radius: 14px;
  background: #fff;
}
.nc-card header {
  display: flex;
  gap: 8px;
}
.nc-card input,
.nc-card textarea {
  width: 100%;
  border: 1px solid #e7e5e4;
  border-radius: 8px;
  padding: 7px 9px;
  font: inherit;
  color: #1c1917;
  background: #fafaf9;
}
.nc-card header input {
  font-weight: 700;
}
.nc-delete {
  flex: none;
  border: 0;
  background: transparent;
  color: #b45309;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
</style>
