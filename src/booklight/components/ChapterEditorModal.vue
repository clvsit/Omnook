<script setup>
import { ref, watch } from 'vue'
import BooklightDialog from './BooklightDialog.vue'
import { X } from '@lucide/vue'
import { reorderChapters, updateChapter } from '../services/library'

const props = defineProps({
  open: Boolean,
  bookId: String,
  chapters: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'saved'])
const draft = ref([])
const pending = ref(false)
const error = ref('')

watch(() => [props.open, props.chapters], () => {
  draft.value = props.chapters.map((item) => ({ ...item }))
  error.value = ''
})

async function save() {
  pending.value = true
  error.value = ''
  try {
    for (const item of draft.value) {
      const original = props.chapters.find((chapter) => chapter.id === item.id)
      if (original && original.title !== item.title) {
        await updateChapter(props.bookId, item.id, { title: item.title })
      }
    }
    const result = await reorderChapters(props.bookId, draft.value.map((item) => item.id))
    emit('saved', result.items)
    emit('close')
  } catch (cause) {
    error.value = cause.message
  } finally {
    pending.value = false
  }
}

function move(index, delta) {
  const next = index + delta
  if (next < 0 || next >= draft.value.length) return
  const copy = [...draft.value]
  const [item] = copy.splice(index, 1)
  copy.splice(next, 0, item)
  draft.value = copy
}
</script>

<template>
  <BooklightDialog :open="open" :dismissible="!pending" aria-label="调整目录" @dismiss="emit('close')">
    <div class="modal-box max-w-xl rounded-3xl border border-base-300">
      <div class="flex items-start gap-3">
        <h3 class="font-serif text-xl font-semibold">调整目录</h3>
        <button class="btn btn-ghost btn-circle btn-sm ml-auto" aria-label="关闭目录编辑" :disabled="pending" @click="emit('close')"><X :size="16" /></button>
      </div>
      <div class="mt-5 grid max-h-[50vh] gap-2 overflow-y-auto">
        <div v-for="(item, index) in draft" :key="item.id" class="flex items-center gap-2 rounded-2xl bg-base-200/60 px-3 py-2">
          <input v-model="item.title" class="input input-sm min-w-0 flex-1" :disabled="pending" :aria-label="`第 ${index + 1} 章标题`" />
          <button class="btn btn-ghost btn-xs" :disabled="pending || index === 0" @click="move(index, -1)">上移</button>
          <button class="btn btn-ghost btn-xs" :disabled="pending || index === draft.length - 1" @click="move(index, 1)">下移</button>
        </div>
      </div>
      <p v-if="error" class="mt-3 text-sm text-error">{{ error }}</p>
      <div class="modal-action">
        <button class="btn btn-ghost rounded-full" :disabled="pending" @click="emit('close')">取消</button>
        <button class="btn btn-primary rounded-full" :disabled="pending" @click="save">保存目录</button>
      </div>
    </div>
  </BooklightDialog>
</template>
