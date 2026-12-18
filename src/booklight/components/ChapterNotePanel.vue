<script>
import { getChapterNote, saveChapterNote } from '../services/notes'
import { createChapterNoteDrafts } from '../utils/chapterNoteDrafts'

const chapterNotes = createChapterNoteDrafts({ loadNote: getChapterNote, saveNote: saveChapterNote })
</script>

<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import { Eye, LoaderCircle, NotebookPen, Pencil, X } from '@lucide/vue'
import { renderMarkdown } from '../utils/markdown'

const props = defineProps({
  bookId: { type: String, required: true },
  chapterId: { type: String, default: '' },
  chapterTitle: { type: String, default: '' },
  closable: { type: Boolean, default: false },
})
const emit = defineEmits(['close'])

const mode = ref('write')
const note = shallowRef(null)
const state = computed(() => note.value?.state)
const content = computed({
  get: () => state.value?.content || '',
  set: (value) => { if (note.value) chapterNotes.edit(note.value, value) },
})
const preview = computed(() => renderMarkdown(content.value))
const status = computed(() => {
  const current = state.value
  if (!current) return '打开章节后即可记笔记'
  if (current.loading) return '正在读取本章笔记…'
  if (current.loadError) return `读取失败。 ${current.loadError}`
  if (current.saving) return '正在保存…'
  if (current.saveError) return `保存失败。 ${current.saveError}`
  if (current.restored) return '已恢复本地草稿，确认后可保存'
  if (current.dirty) return current.storageError ? '笔记待保存' : '本地草稿待同步'
  if (current.synced) return '已同步本章笔记'
  return '开始记录这一章'
})

watch([() => props.bookId, () => props.chapterId], ([bookId, chapterId], _, onCleanup) => {
  const current = bookId && chapterId ? chapterNotes.open(bookId, chapterId) : null
  note.value = current
  if (current) onCleanup(() => chapterNotes.close(current))
}, { immediate: true })
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col bg-base-100 text-left">
    <div class="flex items-center gap-2 border-b border-base-300 px-4 py-3">
      <span class="grid h-8 w-8 place-items-center rounded-xl bg-primary/10 text-primary">
        <NotebookPen :size="16" />
      </span>
      <div class="min-w-0">
        <p class="text-sm font-semibold">章节笔记</p>
        <p class="truncate text-[10px] text-base-content/45">{{ chapterTitle || '绑定当前章节' }}</p>
      </div>
      <div class="join ml-auto">
        <button class="btn btn-ghost btn-xs join-item" :class="mode === 'write' ? 'btn-active' : ''" @click="mode = 'write'"><Pencil :size="13" /></button>
        <button class="btn btn-ghost btn-xs join-item" :class="mode === 'preview' ? 'btn-active' : ''" @click="mode = 'preview'"><Eye :size="13" /></button>
      </div>
      <button v-if="closable" class="btn btn-ghost btn-circle btn-xs" aria-label="关闭章节笔记" @click="emit('close')"><X :size="15" /></button>
    </div>

    <div class="flex min-h-0 flex-1 flex-col px-4 py-4">
      <div v-if="state?.loading && !state.dirty" class="grid flex-1 place-items-center"><LoaderCircle :size="21" class="animate-spin text-primary" /></div>
      <template v-else-if="state && (!state.loadError || state.dirty)">
        <textarea
          v-if="mode === 'write'"
          v-model="content"
          :readonly="state.loading || Boolean(state.loadError)"
          aria-label="章节笔记内容"
          class="textarea min-h-0 flex-1 w-full resize-none rounded-2xl border-base-300 bg-base-200/35 p-4 font-mono text-sm leading-6"
          maxlength="200000"
          placeholder="用 Markdown 记下这一章的理解、疑问或大纲…"
        ></textarea>
        <div
          v-else
          class="markdown-body min-h-0 flex-1 overflow-y-auto rounded-2xl border border-base-300 p-4 text-sm leading-7"
          v-html="preview || '<p class=&quot;opacity-45&quot;>还没有内容可预览</p>'"
        ></div>
      </template>
    </div>

    <div class="flex items-center gap-2 border-t border-base-300 px-4 py-3 text-xs">
      <div class="min-w-0 flex-1" role="status">
        <p :class="state?.loadError || state?.saveError ? 'text-error' : 'text-base-content/65'">{{ status }}</p>
        <p v-if="state?.dirty && state.storageError" class="mt-1 text-error">浏览器无法保留草稿。请保存笔记后再刷新或关闭页面。</p>
      </div>
      <LoaderCircle v-if="state?.saving" :size="14" class="shrink-0 animate-spin text-primary" />
      <button v-else-if="state?.loadError" class="btn btn-ghost btn-xs shrink-0" @click="chapterNotes.load(note)">重试读取</button>
      <button v-else-if="state?.dirty && !state.loading" class="btn btn-ghost btn-xs shrink-0" @click="chapterNotes.save(note)">
        {{ state.saveError ? '重试保存' : state.restored ? '保存草稿' : '立即保存' }}
      </button>
    </div>
  </div>
</template>
