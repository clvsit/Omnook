<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  ArrowUp, BookOpenText, Bot, CircleStop, ExternalLink, LoaderCircle,
  RotateCcw, Sparkles, Trash2,
  X,
} from '@lucide/vue'
import { askBook, clearBookConversation, getAiStatus, getBookConversation } from '../services/ai'

const props = defineProps({
  bookId: { type: String, required: true },
  chapterId: { type: String, default: '' },
  chapterTitle: { type: String, default: '' },
  paragraphId: { type: String, default: '' },
  selectedText: { type: String, default: '' },
  closable: { type: Boolean, default: false },
})
const emit = defineEmits(['open-citation', 'close'])

const status = ref(null)
const sessionId = ref(null)
const messages = ref([])
const question = ref('')
const loading = ref(false)
const historyLoading = ref(true)
const error = ref('')
const scrollArea = ref(null)
let controller = null
let scopeVersion = 0
let historyVersion = 0

const suggestions = ['概括本章', '梳理核心观点', '这段和前文有什么联系？']

async function scrollToBottom() {
  await nextTick()
  if (scrollArea.value) scrollArea.value.scrollTop = scrollArea.value.scrollHeight
}

async function load() {
  const version = ++historyVersion
  historyLoading.value = true
  const [statusResult, conversationResult] = await Promise.allSettled([
    getAiStatus(),
    getBookConversation(props.bookId, props.chapterId),
  ])
  if (version !== historyVersion) return
  if (statusResult.status === 'fulfilled') status.value = statusResult.value
  else error.value = statusResult.reason.message
  if (conversationResult.status === 'fulfilled') {
    sessionId.value = conversationResult.value.session_id
    messages.value = conversationResult.value.messages
  } else error.value = conversationResult.reason.message
  historyLoading.value = false
  scrollToBottom()
}

async function send(preset = '') {
  const content = (preset || question.value).trim()
  if (!content || loading.value || historyLoading.value || !status.value?.available) return
  const version = scopeVersion
  question.value = ''
  error.value = ''
  loading.value = true
  controller = new AbortController()
  const optimisticId = `pending-${Date.now()}`
  messages.value.push({ id: optimisticId, role: 'user', content, citations: [] })
  scrollToBottom()
  try {
    const result = await askBook(props.bookId, {
      question: content,
      session_id: sessionId.value,
      chapter_id: props.chapterId || null,
      paragraph_id: props.paragraphId || null,
      selected_text: props.selectedText.slice(0, 8000) || null,
      spoiler_mode: false,
    }, controller.signal)
    if (version !== scopeVersion) return
    sessionId.value = result.session_id
    const index = messages.value.findIndex((item) => item.id === optimisticId)
    if (index >= 0) messages.value[index] = result.user_message
    messages.value.push(result.assistant_message)
  } catch (cause) {
    if (version !== scopeVersion) return
    messages.value = messages.value.filter((item) => item.id !== optimisticId)
    error.value = cause.message
    question.value = content
  } finally {
    if (version === scopeVersion) {
      loading.value = false
      controller = null
      scrollToBottom()
    }
  }
}

function stop() {
  controller?.abort()
}

async function clearHistory() {
  if (loading.value || historyLoading.value) return
  const version = scopeVersion
  historyLoading.value = true
  error.value = ''
  try {
    await clearBookConversation(props.bookId, props.chapterId)
    if (version !== scopeVersion) return
    sessionId.value = null
    messages.value = []
  } catch (cause) {
    if (version === scopeVersion) error.value = cause.message
  } finally {
    if (version === scopeVersion) historyLoading.value = false
  }
}

watch(() => [props.bookId, props.chapterId], () => {
  scopeVersion++
  controller?.abort()
  controller = null
  loading.value = false
  sessionId.value = null
  messages.value = []
  question.value = ''
  error.value = ''
  load()
}, { immediate: true })

watch(() => props.selectedText, (text) => {
  if (text) question.value = `请解释这段文字：“${text.slice(0, 240)}”`
}, { immediate: true })

onBeforeUnmount(() => {
  scopeVersion++
  historyVersion++
  controller?.abort()
})
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col bg-base-100 text-left">
    <div class="flex items-center gap-2 border-b border-base-300 px-4 py-3">
      <span class="relative flex h-8 w-8 items-center justify-center rounded-xl bg-primary/10 text-primary">
        <Sparkles :size="16" />
        <i class="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-base-100" :class="status?.available ? 'bg-success' : 'bg-warning'"></i>
      </span>
      <div class="min-w-0">
        <p class="text-sm font-semibold">问这一章</p>
        <p class="truncate text-[10px] text-base-content/45">{{ chapterTitle || status?.message || '正在连接 AI 服务…' }}</p>
      </div>
      <button v-if="messages.length" class="btn btn-ghost btn-circle btn-xs ml-auto text-base-content/45" title="清空对话" @click="clearHistory"><Trash2 :size="14" /></button>
      <span v-else class="ml-auto"></span>
      <button v-if="closable" class="btn btn-ghost btn-circle btn-xs" aria-label="关闭 AI 助手" @click="emit('close')"><X :size="15" /></button>
    </div>

    <div ref="scrollArea" class="reader-scroll min-h-0 flex-1 overflow-y-auto px-4 py-5">
      <div v-if="historyLoading" class="grid h-full place-items-center"><LoaderCircle :size="21" class="animate-spin text-primary" /></div>
      <div v-else-if="!messages.length" class="flex h-full min-h-64 flex-col justify-center text-center">
        <Bot :size="30" class="mx-auto text-primary/45" />
        <p class="mt-4 text-sm font-medium">从原文里找答案</p>
        <p class="mx-auto mt-2 max-w-64 text-xs leading-5 text-base-content/65">可以问人物、制度或选中的段落，并跳回回答引用的原文。</p>
        <div v-if="selectedText" class="mt-4 rounded-xl bg-primary/8 p-3 text-left text-xs leading-5 text-base-content/60">
          <span class="mb-1 block text-[10px] font-medium text-primary">已选择原文</span>
          <blockquote class="line-clamp-4">“{{ selectedText }}”</blockquote>
        </div>
        <div class="mt-5 flex flex-wrap justify-center gap-2">
          <button v-for="item in suggestions" :key="item" class="btn btn-outline btn-xs rounded-full font-normal" :disabled="!status?.available" @click="send(item)">{{ item }}</button>
        </div>
      </div>

      <div v-else class="space-y-5">
        <div v-for="message in messages" :key="message.id" :class="message.role === 'user' ? 'flex justify-end' : ''">
          <div v-if="message.role === 'user'" class="max-w-[88%] rounded-2xl rounded-br-md bg-primary px-4 py-3 text-sm leading-6 text-primary-content">{{ message.content }}</div>
          <div v-else class="text-sm leading-7 text-base-content/75">
            <h3 class="mb-1 flex items-center gap-2 text-xs font-semibold text-primary"><Sparkles :size="13" /> 解释</h3>
            <p class="whitespace-pre-line wrap-break-word">{{ message.content }}</p>
            <section class="mt-3 space-y-2">
              <h3 class="text-xs font-semibold text-base-content/80">原文依据</h3>
              <p v-if="!message.citations?.length" class="text-xs text-base-content/65">这条回答没有可核对的原文引文。</p>
              <button v-for="(citation, index) in message.citations" :key="`${citation.paragraph_id}-${index}`" class="group block w-full rounded-xl border border-base-300 bg-base-200/45 p-3 text-left transition hover:border-primary/35 hover:bg-primary/5" @click="emit('open-citation', citation)">
                <span class="flex items-center gap-1 text-[10px] font-medium text-primary"><BookOpenText :size="12" /> {{ citation.chapter_title }} <ExternalLink :size="11" class="ml-auto opacity-40 group-hover:opacity-80" /></span>
                <span class="mt-1.5 block wrap-break-word text-xs leading-5 text-base-content/70">“{{ citation.quote }}”</span>
              </button>
            </section>
          </div>
        </div>
        <div v-if="loading" class="flex items-center gap-2 text-xs text-base-content/65" role="status"><LoaderCircle :size="15" class="animate-spin text-primary" /> 正在阅读相关原文…</div>
      </div>
    </div>

    <div class="border-t border-base-300 p-3">
      <div v-if="error" class="mb-2 flex items-start gap-2 rounded-xl bg-error/10 px-3 py-2 text-xs leading-5 text-error"><span class="flex-1">{{ error }}</span><button class="btn btn-ghost btn-circle btn-xs" @click="error = ''; load()"><RotateCcw :size="12" /></button></div>
      <div class="rounded-2xl border border-base-300 bg-base-100 p-2 shadow-sm focus-within:border-primary/40">
        <textarea v-model="question" class="textarea max-h-32 min-h-16 w-full resize-none border-0 bg-transparent p-2 text-sm leading-5 shadow-none focus:outline-none" maxlength="4000" placeholder="问人物、观点或选中的这段话…" @keydown.enter.exact.prevent="send()"></textarea>
        <div class="flex items-center pl-2">
          <span class="text-[10px] text-base-content/65">默认防剧透</span>
          <button v-if="loading" class="btn btn-error btn-circle btn-sm ml-auto" aria-label="停止回答" @click="stop"><CircleStop :size="15" /></button>
          <button v-else class="btn btn-primary btn-circle btn-sm ml-auto" aria-label="发送问题" :disabled="!question.trim() || historyLoading || !status?.available" @click="send()"><ArrowUp :size="16" /></button>
        </div>
      </div>
    </div>
  </div>
</template>
