<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import MarkdownIt from 'markdown-it'
import { Undo2, Redo2, X } from '@lucide/vue'
import TranslationEditor from './TranslationEditor.vue'
import { mediaJson } from '../api/client.js'
import { confirmDialog } from '../composables/appDialog.js'

const props = defineProps({ articlePath: { type: String, required: true }, targetLang: { type: String, default: 'zh' } })
const emit = defineEmits(['close'])
const editor = ref(null)
const content = ref('')
const cachedAI = ref('')
const savedContent = ref('')
const language = ref(props.targetLang)
const savedLanguage = ref(props.targetLang)
const preview = ref(false)
const loading = ref(true)
const saving = ref(false)
const generating = ref(false)
const preparing = ref(false)
const error = ref('')
const notice = ref('')
const stale = ref(false)
const status = ref('missing')
const progress = ref({ done: 0, total: 0 })
const markdown = new MarkdownIt({ html: false, breaks: true, linkify: true })
const rendered = computed(() => markdown.render(content.value))
const dirty = computed(() => content.value !== savedContent.value || language.value !== savedLanguage.value)
const locked = computed(() => loading.value || saving.value || generating.value || preparing.value)
const url = '/api/articles/library/translation/' + props.articlePath.split('/').map(encodeURIComponent).join('/')
let sourceHash = '', revision = 0, disposed = false, poll = 0
let stopRequested = false, polling = false
const recoveryKey = 'myhome:translation-draft:' + props.articlePath

function recoverableEdit(value) {
  content.value = value
  try { localStorage.setItem(recoveryKey, JSON.stringify({ content: value, targetLang: language.value, sourceHash, revision })) } catch { /* Server save remains available when local storage is full. */ }
  notice.value = ''
}
function beforeUnload(event) { if (dirty.value) { event.preventDefault(); event.returnValue = '' } }
async function load() {
  loading.value = true; error.value = ''
  try {
    const data = await mediaJson(url)
    if (disposed) return
    if (!data.success) throw new Error('译文读取失败，请重试')
    sourceHash = data.sourceHash || ''
    revision = data.draft?.revision || 0
    status.value = data.status
    cachedAI.value = data.status === 'stale' ? '' : data.translatedContent ?? data.content ?? ''
    stale.value = !!data.draft?.stale || data.status === 'stale'
    const initial = data.draft ? data.draft.content : data.status === 'stale' ? '' : data.translatedContent ?? data.content ?? ''
    content.value = savedContent.value = initial
    language.value = savedLanguage.value = data.draft?.targetLang || data.targetLang || props.targetLang
    let recovery
    try { recovery = JSON.parse(localStorage.getItem(recoveryKey) || 'null') } catch { /* Ignore malformed device recovery data. */ }
    if (recovery && (recovery.content !== initial || recovery.targetLang !== language.value)) {
      const restore = await confirmDialog({ title: '恢复未保存的译文？', message: '这台设备保留了上次未保存的编辑。恢复后可以继续修改并保存。', confirmText: '恢复编辑', cancelText: '使用已保存版本' })
      if (disposed) return
      if (restore) { content.value = recovery.content; language.value = recovery.targetLang || language.value; stale.value ||= recovery.sourceHash !== sourceHash }
      else localStorage.removeItem(recoveryKey)
    }
    if (data.status === 'running') {
      generating.value = true; progress.value = { done: data.done, total: data.total }
      notice.value = 'AI 翻译正在进行，完成后可手动编辑。'
      schedulePoll()
    }
  } catch (err) { if (!disposed) error.value = err.message }
  finally { if (!disposed) loading.value = false }
}
async function save() {
  if (loading.value || saving.value || generating.value || preparing.value) return false
  saving.value = true; error.value = ''; notice.value = ''
  const text = content.value, target = language.value
  try {
    const data = await mediaJson(url, { method: 'PUT', body: { content: text, targetLang: target, sourceHash, revision } })
    if (disposed) return false
    if (!data.success) throw new Error('译文保存失败，请重试')
    revision = data.draft.revision
    savedContent.value = text; savedLanguage.value = target
    stale.value = false; notice.value = '译文已保存，原文保持不变。'
    try { localStorage.removeItem(recoveryKey) } catch { /* Server save succeeded. */ }
    return true
  } catch (err) { if (!disposed) error.value = err.message; return false }
  finally { if (!disposed) saving.value = false }
}
function schedulePoll() { window.clearTimeout(poll); if (!disposed) poll = window.setTimeout(pollJob, 1000) }
async function pollJob() {
  if (polling || disposed) return
  polling = true
  window.clearTimeout(poll)
  try {
    const data = await mediaJson(url)
    if (disposed) return
    if (!data.success) throw new Error('无法读取 AI 翻译进度')
    status.value = data.status
    progress.value = { done: data.done || 0, total: data.total || 0 }
    const translated = data.translatedContent ?? data.content ?? ''
    cachedAI.value = translated
    if (translated) recoverableEdit(translated)
    if (data.status === 'running') { schedulePoll(); return }
    generating.value = false
    if (data.job?.state === 'error') { error.value = data.job.error || 'AI 翻译失败。已返回的段落仍可手动编辑。'; return }
    if (data.status === 'ready' || stopRequested || data.job?.state === 'cancelled') {
      if (translated) await save()
      notice.value = stopRequested || data.job?.state === 'cancelled' ? 'AI 翻译已停止，已返回的段落保留供编辑。' : 'AI 译文已填入，可以继续修改。'
    }
  } catch (err) {
    if (disposed) return
    error.value = err.message + '。可点击「刷新进度」重试。'
    // Keep the editor locked until we know the remote job has stopped.
  } finally { polling = false }
}
async function fillCachedAI() {
  if (locked.value || !cachedAI.value) return
  if (content.value.trim() && !await confirmDialog({ title: '填入已生成译文？', message: '将替换右侧当前内容，填入后可继续编辑并保存。', confirmText: '填入译文', cancelText: '取消' })) return
  recoverableEdit(cachedAI.value)
}
async function startAI() {
  if (locked.value) return
  preparing.value = true
  try {
    const accepted = await confirmDialog({ title: 'AI 翻译并填入', message: `${content.value.trim() ? 'AI 结果将替换右侧当前译文。' : ''}正文会发送给本机已登录的 Grok，原文不会修改。`, confirmText: '开始翻译', cancelText: '取消' })
    if (!accepted || disposed) return
    // Save the current version before starting so a failed job cannot destroy it.
    preparing.value = false
    if (dirty.value && !await save()) return
    preparing.value = true; error.value = ''; notice.value = ''; stopRequested = false
    const data = await mediaJson(url, { method: 'POST', body: { targetLang: language.value, consent: true, force: true } })
    if (disposed) return
    if (!data.success) throw new Error('AI 翻译没有开始')
    generating.value = true; preview.value = false
    progress.value = { done: data.job?.done || 0, total: data.job?.total || 0 }
    schedulePoll()
  } catch (err) { if (!disposed) error.value = err.message }
  finally { if (!disposed) preparing.value = false }
}
async function stopAI() {
  if (!generating.value || preparing.value) return
  preparing.value = true
  try {
    await mediaJson(url, { method: 'DELETE' })
    stopRequested = true
    preparing.value = false
    await pollJob()
  } catch (err) { if (!disposed) error.value = err.message }
  finally { if (!disposed) preparing.value = false }
}
async function requestClose() {
  if (saving.value || preparing.value) return false
  if (generating.value) {
    const accepted = await confirmDialog({ title: '关闭对照翻译？', message: 'AI 会继续在后台翻译，稍后重新打开可查看。当前编辑也会保留在本机。', confirmText: '关闭面板', cancelText: '继续查看' })
    return !!accepted
  }
  if (!dirty.value) return true
  const accepted = await confirmDialog({ title: '离开未保存的译文？', message: '尚未保存的内容会暂存在这台设备，下次打开可以恢复。也可以先保存译文再离开。', confirmText: '暂存并离开', cancelText: '继续编辑' })
  if (accepted) recoverableEdit(content.value)
  return !!accepted
}
async function close() { if (await requestClose()) emit('close') }
onMounted(() => { void load(); window.addEventListener('beforeunload', beforeUnload) })
onBeforeUnmount(() => { disposed = true; window.clearTimeout(poll); window.removeEventListener('beforeunload', beforeUnload) })
defineExpose({ requestClose })
</script>

<template>
  <section class="translation-panel" aria-labelledby="translation-panel-title" :aria-busy="locked">
    <header><div><h2 id="translation-panel-title">译文</h2><span>手动编辑 · Markdown</span></div><div class="translation-actions"><select v-model="language" aria-label="译文语言" :disabled="locked" @change="recoverableEdit(content)"><option value="zh">中文</option><option value="en">英文</option></select><button type="button" aria-label="关闭对照翻译" :disabled="saving || preparing" @click="close"><X :size="18" /></button></div></header>
    <div class="translation-toolbar"><div><button type="button" aria-label="撤销译文编辑" :disabled="locked || preview" @click="editor?.undo()"><Undo2 :size="16" /></button><button type="button" aria-label="重做译文编辑" :disabled="locked || preview" @click="editor?.redo()"><Redo2 :size="16" /></button><button type="button" :aria-pressed="preview" :disabled="loading" @click="preview = !preview">{{ preview ? '返回编辑' : '预览' }}</button></div><button v-if="!generating" type="button" :disabled="locked || !!error && !sourceHash" @click="startAI">AI 翻译并填入</button><button v-else type="button" :disabled="preparing" @click="stopAI">停止 AI</button></div>
    <div v-if="cachedAI && cachedAI !== content && !generating" class="cached-translation"><span>已有 AI 译文可用</span><button type="button" :disabled="locked" @click="fillCachedAI">填入已生成译文</button></div>
    <p v-if="stale" class="translation-warning">原文已变化。已有译文仍保留，请对照检查后保存。</p>
    <div v-if="loading" class="translation-loading" role="status">正在读取已保存的译文…</div>
    <template v-else>
      <div v-show="!preview" class="translation-editor-area"><TranslationEditor ref="editor" :model-value="content" :disabled="locked || !sourceHash" @update:model-value="recoverableEdit" @save="save" /></div>
      <div v-if="preview" class="translation-preview"><div v-if="content" v-html="rendered"></div><p v-else class="translation-preview-empty">还没有译文，可返回编辑手动填写，或使用 AI 翻译。</p></div>
    </template>
    <div v-if="error" class="translation-error" role="alert"><p>{{ error }}</p><button v-if="loading === false && !sourceHash" type="button" @click="load">重新读取</button><button v-else-if="generating" type="button" :disabled="preparing" @click="pollJob">刷新进度</button></div>
    <footer><div role="status"><span v-if="generating">AI 翻译 {{ progress.done }}/{{ progress.total }} 段</span><span v-else>{{ notice || (dirty ? '有未保存的修改' : content ? '已保存的译文可继续编辑' : '手动填写译文，或使用 AI 翻译') }}</span><span class="translation-word-count">{{ content.length }} 字符</span></div><button type="button" class="primary" :disabled="locked || !sourceHash || !dirty" @click="save">{{ saving ? '保存中…' : '保存译文' }}</button></footer>
  </section>
</template>

<style scoped>
.translation-panel { --translation-muted: #63705e; display: flex; flex-direction: column; min-width: 0; min-height: 0; height: 100%; background: var(--reader-bg, #faf9f4); color: inherit; border-left: 1px solid #7f8c7940; }
header { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 16px 20px; border-bottom: 1px solid #7f8c7930; }
header h2 { font-size: 17px; font-weight: 600; } header span { color: var(--translation-muted); font-size: 12px; }
button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 36px; padding: 6px 10px; border: 1px solid #7f8c7960; border-radius: 6px; color: inherit; font-size: 13px; background: transparent; white-space: nowrap; }
button:hover:not(:disabled) { background: #7f8c791c; } button:disabled { opacity: .5; cursor: not-allowed; } button.primary { background: #34563e; color: #fffef9; border-color: #34563e; }
button:focus-visible, select:focus-visible { outline: 2px solid #54754b; outline-offset: 2px; }
select { border: 1px solid #7f8c7960; border-radius: 6px; min-height: 36px; padding: 4px 8px; color: inherit; background: var(--reader-bg, #faf9f4); font-size: 13px; }
.translation-actions, .translation-toolbar, .translation-toolbar > div { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.translation-toolbar { justify-content: space-between; padding: 10px 20px; border-bottom: 1px solid #7f8c7930; }
.translation-editor-area, .translation-preview { flex: 1; min-height: 0; }
.translation-preview { padding: 24px; overflow-y: auto; font-size: 17px; line-height: 1.9; overflow-wrap: anywhere; }
.translation-preview :deep(p) { margin: 0 0 1em; } .translation-preview :deep(:is(h1,h2,h3)) { font-weight: 600; margin: 1em 0 .6em; } .translation-preview :deep(h1) { font-size: 26px; } .translation-preview :deep(h2) { font-size: 22px; } .translation-preview :deep(img) { max-width: 100%; height: auto; } .translation-preview :deep(pre) { white-space: pre-wrap; } .translation-preview :deep(ul),.translation-preview :deep(ol) { padding-left: 1.5em; list-style: revert; }
.translation-preview-empty, .translation-loading { color: var(--translation-muted); padding: 24px; font-size: 14px; line-height: 1.8; }
.translation-warning, .translation-error { padding: 10px 20px; font-size: 13px; line-height: 1.7; overflow-wrap: anywhere; }
.cached-translation { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 20px; font-size: 12px; }
.translation-warning { background: #b9a26720; } .translation-error { color: #a13e38; border-top: 1px solid #7f8c7930; }
footer { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding: 12px 20px; border-top: 1px solid #7f8c7930; font-size: 12px; }
footer > div { min-width: 0; flex: 1; color: var(--translation-muted); } .translation-word-count { display: block; font-variant-numeric: tabular-nums; }
:global(.theme-dark) .translation-panel { --translation-muted: #b6c2b1; } :global(.theme-dark) .translation-error { color: #f2aba3; }
@media(max-width:760px) { .translation-panel { border-left: 0; border-top: 1px solid #7f8c7940; } header, footer { padding: 10px 16px; } .translation-toolbar { padding: 8px 16px; } select { font-size: 16px; } .translation-preview { padding: 16px; } }
</style>
