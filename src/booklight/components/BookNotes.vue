<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import BooklightDialog from './BooklightDialog.vue'
import { Download, NotebookPen, Pencil, Search, Share2, Trash2, X } from '@lucide/vue'
import { deleteHighlight, deleteNote, exportBookNotes, getBookNotes, updateNote } from '../services/notes'
import { notesToMarkdown, noteShareText, renderMarkdown } from '../utils/markdown'

const props = defineProps({
  bookId: { type: String, required: true },
  bookTitle: { type: String, default: '' },
})
const emit = defineEmits(['count'])

const notes = ref([])
const detachedHighlights = ref([])
const query = ref('')
const error = ref('')
const notice = ref('')
const editOpen = ref(false)
const draft = ref({ id: '', title: '', content: '' })
const draftPreview = computed(() => renderMarkdown(draft.value.content))

async function load() {
  try {
    const result = await getBookNotes(props.bookId, { query: query.value })
    notes.value = result.items || []
    detachedHighlights.value = result.detached_highlights || []
    emit('count', notes.value.length)
  } catch (cause) {
    error.value = cause.message
  }
}

async function exportNotes() {
  try {
    const result = await exportBookNotes(props.bookId, crypto.randomUUID?.() || `${Date.now()}`)
    const blob = result.blob || new Blob([notesToMarkdown(props.bookTitle, notes.value)], { type: 'text/markdown' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `${(props.bookTitle || '读书笔记').replace(/[\\/:*?"<>|]/g, '-')} - 笔记.md`
    link.click()
    notice.value = '已导出 Markdown'
  } catch (cause) {
    error.value = cause.message
  }
}

async function share(item) {
  const text = noteShareText(props.bookTitle, item)
  try {
    if (navigator.share) {
      await navigator.share({ title: item.title || `${props.bookTitle}读书笔记`, text })
    } else {
      await navigator.clipboard.writeText(text)
      notice.value = '笔记已复制，可以粘贴到其他应用分享'
    }
  } catch (cause) {
    if (cause?.name !== 'AbortError') error.value = '无法分享这条笔记，请稍后重试'
  }
}

function edit(item) {
  error.value = ''
  draft.value = { id: item.id, title: item.title || '', content: item.content }
  editOpen.value = true
}

async function saveEdit() {
  error.value = ''
  try {
    const saved = await updateNote(draft.value.id, { title: draft.value.title, content: draft.value.content })
    notes.value = notes.value.map((item) => (item.id === saved.id ? saved : item))
    editOpen.value = false
  } catch (cause) {
    error.value = cause.message
  }
}

async function remove(item) {
  if (!window.confirm(`删除${item.title ? `“${item.title}”` : '这条笔记'}？此操作不可恢复。`)) return
  try {
    await deleteNote(item.id)
    notes.value = notes.value.filter((note) => note.id !== item.id)
    emit('count', notes.value.length)
  } catch (cause) {
    error.value = cause.message
  }
}

async function removeDetachedHighlight(item) {
  if (!window.confirm('删除这条待重新定位的划线？此操作不可恢复。')) return
  try {
    await deleteHighlight(item.id)
    detachedHighlights.value = detachedHighlights.value.filter((highlight) => highlight.id !== item.id)
  } catch (cause) {
    error.value = cause.message
  }
}

function noteLink(item) {
  return {
    name: 'reader',
    params: { id: props.bookId },
    query: { chapter: item.chapter_id, paragraph: item.paragraph_id },
  }
}

watch(query, (_, __, onCleanup) => {
  const timer = setTimeout(load, 280)
  onCleanup(() => clearTimeout(timer))
})
onMounted(load)
</script>

<template>
  <section class="mt-14 rounded-[1.8rem] border border-base-300 p-6 sm:p-8">
    <div class="flex flex-wrap items-center gap-3">
      <div class="mr-auto">
        <h2 class="font-serif text-2xl font-semibold">读书笔记</h2>
        <p class="mt-1 text-xs text-base-content/45">共 {{ notes.length }} 条，笔记保存在本机。</p>
      </div>
      <label class="input input-sm w-52 rounded-full bg-base-200/60"><Search :size="14" /><input v-model="query" placeholder="搜索笔记和原文" /></label>
      <button class="btn btn-outline btn-sm rounded-full" :disabled="!notes.length && !detachedHighlights.length" @click="exportNotes"><Download :size="14" /> 导出 Markdown</button>
    </div>
    <div v-if="notice" class="alert alert-success mt-5 py-3 text-sm">{{ notice }}</div>
    <div v-if="error" class="alert alert-error mt-5 py-3 text-sm">{{ error }}</div>
    <div v-if="notes.length" class="mt-6 grid gap-4 md:grid-cols-2">
      <article v-for="item in notes" :key="item.id" class="rounded-2xl border border-base-300 p-4">
        <div class="flex items-start gap-3">
          <component :is="item.location_pending ? 'div' : RouterLink" :to="item.location_pending ? undefined : noteLink(item)" class="min-w-0 flex-1">
            <p class="truncate text-xs font-medium text-primary">{{ item.chapter_title || '全书笔记' }}</p>
            <h3 class="mt-1 truncate font-serif text-lg font-semibold">{{ item.title || '无标题笔记' }}</h3>
            <p v-if="item.location_pending" class="mt-1 text-xs font-medium text-warning">待重新定位</p>
          </component>
          <button class="btn btn-ghost btn-circle btn-sm" aria-label="编辑笔记" @click="edit(item)"><Pencil :size="15" /></button>
          <button class="btn btn-ghost btn-circle btn-sm" aria-label="分享笔记" @click="share(item)"><Share2 :size="15" /></button>
          <button class="btn btn-ghost btn-circle btn-sm text-error" aria-label="删除笔记" @click="remove(item)"><Trash2 :size="15" /></button>
        </div>
        <blockquote v-if="item.selected_text || (item.location_pending && item.paragraph_excerpt)" class="mt-4 border-l-2 border-primary/40 pl-3 text-xs leading-5 wrap-break-word text-base-content/65">{{ item.selected_text || item.paragraph_excerpt }}</blockquote>
        <div class="markdown-body note-card-preview mt-4 line-clamp-5 text-sm leading-6 text-base-content/72" v-html="renderMarkdown(item.content)"></div>
      </article>
    </div>
    <div v-else-if="!detachedHighlights.length" class="mt-6 grid min-h-40 place-items-center rounded-2xl bg-base-200/55 text-center text-sm text-base-content/45"><div><NotebookPen :size="24" class="mx-auto mb-3 opacity-50" /><p>{{ query ? '没有匹配的笔记' : '阅读时选择一段文字，即可创建第一条笔记。' }}</p></div></div>
    <section v-if="detachedHighlights.length" class="mt-6">
      <h3 class="text-sm font-semibold">待重新定位的划线</h3>
      <ul class="mt-2 divide-y divide-base-300 rounded-2xl border border-base-300">
        <li v-for="item in detachedHighlights" :key="item.id" class="flex items-start gap-3 p-4">
          <div class="min-w-0 flex-1">
            <p class="text-xs text-base-content/65">{{ item.chapter_title || '原章节未知' }}</p>
            <blockquote class="mt-1 wrap-break-word text-sm">{{ item.selected_text }}</blockquote>
          </div>
          <button class="btn btn-ghost btn-circle btn-sm text-error" aria-label="删除划线" @click="removeDetachedHighlight(item)"><Trash2 :size="15" /></button>
        </li>
      </ul>
    </section>
    <BooklightDialog :open="editOpen" @dismiss="editOpen = false" aria-label="编辑笔记"><div class="modal-box max-w-xl rounded-3xl"><div class="flex items-center"><h2 class="font-serif text-2xl font-semibold">编辑笔记</h2><button class="btn btn-ghost btn-circle ml-auto" @click="editOpen = false"><X :size="18" /></button></div><input v-model="draft.title" class="input mt-5 w-full" placeholder="标题（可选）" /><textarea v-model="draft.content" class="textarea mt-3 min-h-48 w-full"></textarea><div class="markdown-body mt-2 min-h-24 rounded-xl border border-base-300 p-4" v-html="draftPreview"></div><p v-if="error" role="alert" class="mt-3 text-sm text-error">{{ error }}</p><div class="modal-action"><button class="btn" @click="saveEdit">保存</button></div></div></BooklightDialog>
  </section>
</template>
