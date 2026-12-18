<template>
  <section class="nw-page">
    <header class="nw-top">
      <RouterLink :to="`/novel/${projectId}`">当前书设定</RouterLink>
      <input v-model="title" :disabled="generating" @change="scheduleSave" />
      <span>{{ charCount }} 字 · {{ statusLabel }}</span>
    </header>
    <GenerateToolbar
      :busy="generating"
      :has-body="hasBody"
      :has-previous="hasPrevious"
      :accepted="status === 'accepted'"
      :notes="notes"
      :target-chars="targetChars"
      :hint="toolbarHint"
      @write="runGenerate('write')"
      @continue="runGenerate('continue')"
      @rewrite="runGenerate('rewrite')"
      @stop="stopGenerate"
      @restore="restorePrevious"
      @accept="acceptChapter"
      @update:target-chars="targetChars = $event"
    />
    <p v-if="error" class="nw-notice">{{ error }}</p>
    <p v-else-if="loading" class="nw-quiet">正在打开这一章…</p>
    <div v-else class="nw-layout">
      <aside class="nw-side">
        <h2>本章大纲</h2>
        <p v-if="beat">
          <strong>{{ beat.title }}</strong>
          <small v-if="beat.pov">视角：{{ beat.pov }}</small>
        </p>
        <p class="nw-quiet">{{ beat?.summary || '还没有这一章的节拍。' }}</p>
        <h2>人物</h2>
        <p v-if="!characters.length" class="nw-quiet">圣经里还没有人物卡。</p>
        <article v-for="character in characters" :key="character.id" class="nw-card">
          <strong>{{ character.name }}</strong>
          <small>{{ character.role || '未标明' }}</small>
          <span v-if="character.goals">{{ character.goals }}</span>
        </article>
        <h2>摘要</h2>
        <p v-if="summary">{{ summary }}</p>
        <p v-else-if="status === 'accepted'" class="nw-quiet">摘要待补</p>
        <p v-else class="nw-quiet">接受本章后会写 120–200 字事实摘要，供后章连续性使用。</p>
        <button
          v-if="status === 'accepted' && !summary"
          type="button"
          class="nw-retry"
          :disabled="summarizing"
          @click="retrySummary"
        >{{ summarizing ? '摘要生成中…' : '补摘要' }}</button>
      </aside>
      <div class="nw-main">
        <label class="nw-notes">
          给下一轮的批注（重写必填）
          <textarea v-model="notes" rows="2" :disabled="generating" @input="scheduleSave"></textarea>
        </label>
        <textarea
          ref="bodyEl"
          v-model="body"
          class="nw-body"
          :readonly="generating"
          placeholder="在这里写本章，或点「写本章」让模型起稿。"
          @input="onBodyInput"
        ></textarea>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import GenerateToolbar from '../components/GenerateToolbar.vue'
import {
  acceptNovelChapter,
  cancelNovelChapter,
  generateNovelChapter,
  getNovelBible,
  getNovelChapter,
  getNovelOutline,
  getNovelStatus,
  putNovelChapter,
  restoreNovelChapter,
  summarizeNovelChapter,
} from '../api.js'
import { consumeNovelSse } from '../sse.js'

const route = useRoute()
const projectId = computed(() => String(route.params.id || ''))
const chapterId = computed(() => String(route.params.chapterId || ''))
const loading = ref(true)
const error = ref('')
const title = ref('')
const notes = ref('')
const body = ref('')
const status = ref('empty')
const charCount = ref(0)
const hasPrevious = ref(false)
const summary = ref('')
const generating = ref(false)
const summarizing = ref(false)
const targetChars = ref(3500)
const toolbarHint = ref('')
const beat = ref(null)
const characters = ref([])
const bodyEl = ref(null)
const statusMessage = ref('')
let saveTimer = null
let controller = null
let streamMode = ''
let summaryWait = 0

const statusLabel = computed(() => {
  if (generating.value) return '生成中'
  return { empty: '空白', draft: '草稿', accepted: '已接受', generating: '生成中', failed: '失败' }[status.value] || status.value
})
const hasBody = computed(() => countChars(body.value) > 0)

function countChars(text) {
  return String(text || '').replace(/\r\n/g, '\n').length
}

function applyChapter(chapter) {
  title.value = chapter.title
  notes.value = chapter.notes || ''
  body.value = chapter.body || ''
  status.value = chapter.status
  charCount.value = chapter.charCount || countChars(body.value)
  hasPrevious.value = Boolean(chapter.hasPrevious)
  summary.value = chapter.summary || ''
}

async function load() {
  loading.value = true
  error.value = ''
  toolbarHint.value = '刷新会中断生成；已写出的句子在磁盘上，点续写即可。'
  try {
    const [chapterResult, bibleResult, outlineResult, statusResult] = await Promise.all([
      getNovelChapter(projectId.value, chapterId.value),
      getNovelBible(projectId.value),
      getNovelOutline(projectId.value),
      getNovelStatus().catch(() => null),
    ])
    applyChapter(chapterResult.chapter)
    characters.value = bibleResult.characters || []
    beat.value = (outlineResult.beats || []).find((item) => item.chapterId === chapterId.value) || null
    if (statusResult?.authenticated === false) {
      statusMessage.value = statusResult.message || '未配置 XAI_API_KEY，生成会失败。'
      toolbarHint.value = statusMessage.value
    }
    if (chapterResult.chapter.status === 'generating' && !chapterResult.chapter.activeJobId) {
      toolbarHint.value = '上次生成已中断。已写出的句子在磁盘上，点续写即可。'
    } else if (chapterResult.chapter.status === 'accepted' && !chapterResult.chapter.summary) {
      toolbarHint.value = '摘要待补，可点「补摘要」。'
    }
  } catch (err) {
    error.value = err.message || '打不开这一章'
  } finally {
    loading.value = false
  }
}

function scheduleSave() {
  if (generating.value) return
  window.clearTimeout(saveTimer)
  saveTimer = window.setTimeout(save, 800)
}

function onBodyInput() {
  charCount.value = countChars(body.value)
  scheduleSave()
}

async function save() {
  if (generating.value) return
  try {
    const data = await putNovelChapter(projectId.value, chapterId.value, {
      title: title.value,
      notes: notes.value,
      body: body.value,
    })
    applyChapter(data.chapter)
  } catch (err) {
    error.value = err.message
  }
}

async function pinCursor() {
  await nextTick()
  const el = bodyEl.value
  if (!el) return
  const end = el.value.length
  el.scrollTop = el.scrollHeight
  try {
    el.setSelectionRange(end, end)
  } catch {
    /* readonly textarea may ignore selection */
  }
}

async function runGenerate(mode) {
  if (generating.value) return
  error.value = ''
  toolbarHint.value = ''
  if (mode === 'write' && hasBody.value) {
    error.value = '本章已有正文，请用续写或重写。'
    return
  }
  if (mode === 'continue' && !hasBody.value) {
    error.value = '空白章请先写本章，不要续写。'
    return
  }
  if (mode === 'rewrite' && !notes.value.trim()) {
    error.value = '重写需要填写批注。'
    return
  }
  window.clearTimeout(saveTimer)
  try {
    await save()
  } catch {
    /* generate still proceeds; backend validates */
  }
  controller = new AbortController()
  streamMode = mode
  generating.value = true
  status.value = 'generating'
  if (mode !== 'continue') body.value = ''
  try {
    const response = await generateNovelChapter(
      projectId.value,
      chapterId.value,
      {
        mode,
        revisionNotes: notes.value.trim() || null,
        targetChars: targetChars.value,
      },
      { signal: controller.signal },
    )
    await consumeNovelSse(response, {
      onStart() {
        if (streamMode !== 'continue') body.value = ''
      },
      onDelta(text) {
        body.value += text
        charCount.value = countChars(body.value)
        pinCursor()
      },
      onUsage(payload) {
        const bits = []
        if (payload.promptTokens != null) bits.push(`提示 ${payload.promptTokens}`)
        if (payload.completionTokens != null) bits.push(`正文 ${payload.completionTokens}`)
        if (payload.reasoningTokens != null) bits.push(`推理 ${payload.reasoningTokens}`)
        if (bits.length) toolbarHint.value = bits.join(' · ')
      },
      onDone(payload) {
        status.value = payload.status || 'draft'
        if (payload.charCount != null) charCount.value = payload.charCount
        if (payload.finishReason === 'length') {
          toolbarHint.value = '写到长度上限，可点续写。'
        } else if (payload.finishReason === 'cancelled') {
          toolbarHint.value = '已停止。已写出的句子在磁盘上，点续写即可。'
        }
        hasPrevious.value = streamMode === 'rewrite' || hasPrevious.value
      },
      onError(message, payload) {
        error.value = message
        status.value = payload?.status || (countChars(body.value) ? 'draft' : 'failed')
      },
    })
  } catch (err) {
    if (err?.name === 'AbortError') {
      toolbarHint.value = '已停止。已写出的句子在磁盘上，点续写即可。'
      status.value = countChars(body.value) ? 'draft' : 'empty'
    } else if (err?.status === 409) {
      error.value = err.message || '已有章节生成任务'
    } else {
      error.value = err.message || '生成失败。'
      status.value = countChars(body.value) ? 'draft' : 'failed'
    }
  } finally {
    generating.value = false
    controller = null
    streamMode = ''
    try {
      const data = await getNovelChapter(projectId.value, chapterId.value)
      applyChapter(data.chapter)
    } catch {
      charCount.value = countChars(body.value)
    }
  }
}

async function stopGenerate() {
  const current = controller
  try {
    await cancelNovelChapter(projectId.value, chapterId.value)
  } catch {
    /* socket abort still stops the generator */
  }
  current?.abort()
}

async function restorePrevious() {
  if (generating.value) return
  error.value = ''
  try {
    const data = await restoreNovelChapter(projectId.value, chapterId.value)
    applyChapter(data.chapter)
    toolbarHint.value = '已恢复上一稿。'
  } catch (err) {
    error.value = err.message || '没有上一稿。'
  }
}

async function acceptChapter() {
  if (generating.value || !hasBody.value) return
  error.value = ''
  window.clearTimeout(saveTimer)
  try {
    await save()
  } catch {
    /* accept still validates on the server */
  }
  try {
    const data = await acceptNovelChapter(projectId.value, chapterId.value)
    applyChapter(data.chapter)
    if (data.chapter.summary) {
      toolbarHint.value = '已接受。'
    } else if (data.job) {
      toolbarHint.value = '已接受，正在写摘要…'
      waitForSummary()
    } else {
      toolbarHint.value = '已接受。摘要待补（需要 XAI_API_KEY）。'
    }
  } catch (err) {
    error.value = err.message || '无法接受这一章。'
  }
}

async function retrySummary() {
  if (summarizing.value) return
  error.value = ''
  summarizing.value = true
  try {
    await summarizeNovelChapter(projectId.value, chapterId.value)
    toolbarHint.value = '正在写摘要…'
    await waitForSummary()
  } catch (err) {
    error.value = err.message || '摘要失败。'
    toolbarHint.value = '摘要待补。'
  } finally {
    summarizing.value = false
  }
}

async function waitForSummary() {
  const token = summaryWait + 1
  summaryWait = token
  summarizing.value = true
  try {
    for (let step = 0; step < 20; step += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 1000))
      if (token !== summaryWait) return
      const data = await getNovelChapter(projectId.value, chapterId.value)
      if (token !== summaryWait) return
      applyChapter(data.chapter)
      if (data.chapter.summary) {
        toolbarHint.value = '摘要已写入。'
        return
      }
    }
    if (token === summaryWait) toolbarHint.value = '摘要待补，可点「补摘要」。'
  } catch (err) {
    if (token === summaryWait) toolbarHint.value = err.message || '摘要待补。'
  } finally {
    if (token === summaryWait) summarizing.value = false
  }
}

watch([projectId, chapterId], () => {
  if (controller) controller.abort()
  load()
}, { immediate: true })

onBeforeUnmount(() => {
  window.clearTimeout(saveTimer)
  controller?.abort()
  summaryWait += 1
})
</script>

<style scoped>
.nw-page {
  display: grid;
  gap: 12px;
  width: 100%;
  min-height: calc(100vh - 80px);
}
.nw-top {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
}
.nw-top a { color: #9a3412; font-size: 13px; font-weight: 700; text-decoration: none; }
.nw-top input {
  border: 0;
  background: transparent;
  font-size: 22px;
  font-weight: 800;
}
.nw-top span { color: #78716c; font-size: 12px; }
.nw-notice { padding: 10px 12px; border-radius: 10px; background: #fff1f2; color: #9f1239; }
.nw-quiet { color: #78716c; font-size: 13px; }
.nw-layout {
  display: grid;
  grid-template-columns: minmax(180px, 0.7fr) minmax(0, 1.5fr);
  gap: 14px;
  align-items: start;
}
.nw-side,
.nw-main {
  display: grid;
  gap: 10px;
}
.nw-side {
  padding: 16px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.82);
}
.nw-side h2 { margin: 0; font-size: 15px; }
.nw-card {
  display: grid;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #fafaf9;
  font-size: 13px;
}
.nw-card small { color: #78716c; }
.nw-retry {
  border: 0;
  border-radius: 8px;
  padding: 7px 12px;
  background: #9a3412;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  justify-self: start;
}
.nw-retry:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.nw-notes {
  display: grid;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #78716c;
}
.nw-notes textarea,
.nw-body {
  width: 100%;
  border: 1px solid #e7e5e4;
  border-radius: 14px;
  padding: 12px 14px;
  font: inherit;
  background: #fff;
  color: #1c1917;
}
.nw-body {
  min-height: 520px;
  line-height: 1.7;
  resize: vertical;
}
.nw-body[readonly] {
  background: #fffbeb;
}
@media (max-width: 860px) {
  .nw-layout { grid-template-columns: 1fr; }
}
</style>
