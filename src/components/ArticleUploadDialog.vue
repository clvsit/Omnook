<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { mediaJson } from '../api/client.js'

const props = defineProps({ categories: { type: Array, required: true }, articles: { type: Array, default: () => [] } })
const emit = defineEmits(['close', 'uploaded'])
const dialog = ref(null)
const picker = ref(null)
const files = ref([])
const busy = ref(false)
const error = ref('')
const result = ref(null)
const activeFile = ref('')
const retryFiles = ref([])
const textFiles = computed(() => files.value.filter(item => item.isText))
const coverFiles = computed(() => files.value.filter(item => !item.isText))
watch(textFiles, items => { if (!items.some(item => item.file.name === activeFile.value)) activeFile.value = items[0]?.file.name || '' })
function applyCategoryToAll() {
  const selected = textFiles.value.find(item => item.file.name === activeFile.value)
  if (selected) textFiles.value.forEach(item => { item.categoryId = selected.categoryId })
}
function retryFailed() { files.value = retryFiles.value; retryFiles.value = []; result.value = null; error.value = '' }
const clashes = computed(() => textFiles.value.filter(item => props.articles.some(a => a.path === item.file.name)))
onMounted(() => dialog.value.showModal())

function selectFiles(event) {
  error.value = ''
  const selected = [...event.target.files]
  event.target.value = ''
  for (const file of selected) {
    if (files.value.some(item => item.file.name === file.name)) { error.value = `「${file.name}」已在列表中，请移除后重新选择。`; continue }
    if (!/\.(txt|md|png|jpe?g|gif|webp)$/i.test(file.name)) { error.value = '请选择 TXT、Markdown 或封面图片。'; continue }
    if (file.size > 8 * 1024 * 1024) { error.value = `「${file.name}」超过 8MB，请选择较小的文件。`; continue }
    if (files.value.length >= 40) { error.value = '一次最多选择 40 个文件。'; break }
    files.value.push({ file, isText: /\.(txt|md)$/i.test(file.name), title: file.name.replace(/\.[^.]+$/, ''), author: '', categoryId: '' })
  }
}
function close() {
  if (busy.value) return
  dialog.value.close()
  emit('close')
}
async function upload() {
  if (busy.value || !files.value.length || result.value) return
  error.value = ''
  const metadata = Object.fromEntries(textFiles.value.map(item => [item.file.name, { title: item.title.trim(), author: item.author.trim(), categoryId: item.categoryId }]))
  const invalid = textFiles.value.find(item => !item.title.trim())
  if (invalid) { activeFile.value = invalid.file.name; error.value = '请为每篇文章填写逻辑标题。'; return }
  const body = new FormData()
  for (const item of files.value) body.append('files', item.file)
  body.append('metadata', JSON.stringify(metadata))
  busy.value = true
  try {
    const data = await mediaJson('/api/articles/library/upload', { method: 'POST', body })
    if (!data.success) throw new Error('上传失败，请重试')
    result.value = data
    const savedNames = new Set((data.saved || []).map(item => item.originalName || item.name))
    const coverNames = new Set((data.covers || []).map(item => item.originalName))
    retryFiles.value = data.skipped?.length ? files.value.filter(item => item.isText ? !savedNames.has(item.file.name) : !coverNames.has(item.file.name)) : []
    emit('uploaded')
  } catch (err) { error.value = err.message || '上传失败，请重试，填写的信息已保留。' }
  finally { busy.value = false }
}
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="article-upload-dialog" aria-labelledby="upload-title" @cancel.prevent="close" @keydown.stop>
      <form @submit.prevent="upload">
        <header><div><h2 id="upload-title">上传文章</h2><p>添加文件，为新文章填写阅读信息。</p></div><button type="button" :disabled="busy" aria-label="关闭上传弹窗" @click="close"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6" /></svg></button></header>
        <div class="upload-body">
          <template v-if="!result">
            <div class="file-picker"><div><strong>{{ files.length ? `已选择 ${textFiles.length} 篇文章、${coverFiles.length} 张图片` : '选择要导入的文章' }}</strong><p>TXT / Markdown；可同时选择同名图片作为封面。每个文件最大 8MB。</p></div><button type="button" :disabled="busy" @click="picker.click()">{{ files.length ? '继续添加' : '选择文件' }}</button><input ref="picker" type="file" multiple accept=".txt,.md,.png,.jpg,.jpeg,.gif,.webp" :disabled="busy" hidden @change="selectFiles" /></div>
            <div v-if="textFiles.length" class="upload-workspace">
            <nav class="upload-file-list" aria-label="待上传文章"><button v-for="item in textFiles" :key="item.file.name" type="button" :class="{ active: activeFile === item.file.name }" :aria-pressed="activeFile === item.file.name" :disabled="busy" @click="activeFile = item.file.name"><strong>{{ item.file.name }}</strong><span>{{ item.title || '待填写标题' }}</span></button></nav>
            <div class="upload-file-details">
            <fieldset v-for="(item, index) in textFiles" v-show="activeFile === item.file.name" :key="item.file.name" :disabled="busy">
              <legend class="sr-only">{{ item.file.name }} 的文章信息</legend>
              <div class="file-heading"><span :title="item.file.name">{{ item.file.name }} · {{ Math.max(1, Math.round(item.file.size / 1024)) }} KB</span><button type="button" :aria-label="`移除${item.file.name}`" @click="files.splice(files.indexOf(item), 1)">移除</button></div>
              <label :for="`upload-title-${index}`">逻辑标题 <span>必填</span></label><input :id="`upload-title-${index}`" v-model="item.title" maxlength="120" placeholder="在文章库中显示的标题" />
              <div class="metadata-grid"><div><label :for="`upload-author-${index}`">作者 <span>选填</span></label><input :id="`upload-author-${index}`" v-model="item.author" maxlength="80" placeholder="填写作者姓名或笔名" /></div><div><label :for="`upload-category-${index}`">类目</label><select :id="`upload-category-${index}`" v-model="item.categoryId"><option value="">未分类</option><option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option></select></div></div>
              <button type="button" class="apply-upload-category" :disabled="busy || textFiles.length < 2" @click="applyCategoryToAll">类目应用到本次全部文章</button>
            </fieldset>
            </div></div>
            <ul v-if="coverFiles.length" class="cover-files"><li v-for="item in coverFiles" :key="item.file.name"><span>封面 · {{ item.file.name }}</span><button type="button" :disabled="busy" :aria-label="`移除${item.file.name}`" @click="files.splice(files.indexOf(item), 1)">移除</button></li></ul>
            <p v-if="clashes.length" class="upload-note">{{ clashes.length }} 篇文章与库内文件同名，将自动另存为新文件。</p>
            <p v-if="textFiles.length" class="upload-help">逻辑标题用于展示，文件名保持原样。作者和类目会随文章保存。</p>
          </template>
          <div v-else class="upload-result" role="status"><h3>上传完成</h3><p>已导入 {{ result.saved?.length || 0 }} 篇文章，保存 {{ result.covers?.length || 0 }} 张封面。</p><p v-if="result.renamed?.length">{{ result.renamed.length }} 篇同名文章已另存，原文保留。</p><ul v-if="result.skipped?.length"><li v-for="(item, index) in result.skipped" :key="index">{{ item.name }}：{{ item.reason }}</li></ul></div>
          <p v-if="error" class="upload-error" role="alert">{{ error }}</p>
        </div>
        <footer><span v-if="busy" role="status">正在上传并保存文章信息…</span><button v-if="result && retryFiles.length" type="button" @click="retryFailed">仅重试失败项（{{ retryFiles.length }}）</button><button type="button" :disabled="busy" @click="close">{{ result ? '完成' : '取消' }}</button><button v-if="!result" class="primary" type="submit" :disabled="busy || !files.length">{{ busy ? '上传中…' : textFiles.length ? `上传 ${textFiles.length} 篇文章` : files.length ? '上传封面' : '开始上传' }}</button></footer>
      </form>
    </dialog>
  </Teleport>
</template>

<style scoped>
.article-upload-dialog { position: fixed; inset: 0; margin: auto; width: min(720px, calc(100vw - 32px)); max-width: none; max-height: min(880px, calc(100dvh - 40px)); padding: 0; border: 0; border-radius: 14px; background: #ffffff; color: #202330; box-shadow: 0 24px 80px #17193230; font: 14px/1.6 "PingFang SC", "Microsoft YaHei", sans-serif; }
.article-upload-dialog::backdrop { background: #17193266; }
form { display: flex; flex-direction: column; max-height: inherit; }
header, footer { display: flex; align-items: center; gap: 12px; padding: 20px 24px; flex-shrink: 0; }
header { justify-content: space-between; border-bottom: 1px solid #e6e7ed; }
h2 { font-size: 22px; font-weight: 700; letter-spacing: -.02em; }
header p, .file-picker p, .upload-help, label span { color: #686d7c; }
header p { margin-top: 4px; }
header svg { width: 20px; height: 20px; }
.upload-body { min-height: 0; overflow-y: auto; padding: 24px; scrollbar-color: #c7cad8 #ffffff; }
button { min-height: 40px; padding: 8px 12px; border-radius: 8px; font-weight: 600; white-space: nowrap; cursor: pointer; transition: background 160ms ease; }
button:hover:not(:disabled) { background: #f0edff; }
button:disabled { opacity: .5; cursor: not-allowed; }
button:focus-visible, input:focus-visible, select:focus-visible { outline: 2px solid #6366f1; outline-offset: 3px; }
.file-picker { display: flex; align-items: center; gap: 16px; justify-content: space-between; padding: 18px; border: 1px dashed #8178ed; border-radius: 8px; }
.file-picker p { margin-top: 6px; font-size: 12px; }
.file-picker button { background: #f0edff; }
fieldset { margin: 24px 0 0; padding: 0 0 24px; border: 0; border-bottom: 1px solid #e6e7ed; min-width: 0; }
.file-heading { display: flex; justify-content: space-between; gap: 12px; align-items: center; margin-bottom: 8px; color: #686d7c; }
.file-heading span { min-width: 0; overflow-wrap: anywhere; }
label { display: block; margin: 0 0 6px; font-weight: 600; }
label span { margin-left: 4px; font-size: 12px; font-weight: 400; }
input:not([type=file]), select { width: 100%; min-width: 0; height: 42px; padding: 0 12px; border: 1px solid #d9dce6; border-radius: 8px; background: #ffffff; color: #202330; caret-color: #4f46e5; }
input::placeholder { color: #73788b; }
.metadata-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }
.metadata-grid > div { min-width: 0; }
.cover-files { padding: 0; margin: 20px 0; list-style: none; }
.cover-files li { display: flex; justify-content: space-between; gap: 12px; align-items: center; }
.cover-files span { min-width: 0; overflow-wrap: anywhere; }
.upload-help, .upload-note { margin-top: 16px; font-size: 12px; }
.upload-error { margin-top: 16px; color: #9b3531; }
.upload-result h3 { font-size: 18px; font-weight: 600; margin-bottom: 8px; }
.upload-result li { margin: 8px 0; overflow-wrap: anywhere; color: #9b3531; }
footer { justify-content: flex-end; border-top: 1px solid #e6e7ed; }
footer span { flex: 1; font-size: 12px; }
button.primary { background: #4f46e5; color: #ffffff; }
button.primary:hover:not(:disabled) { background: #4338ca; }
::selection { background: #e0e7ff; color: #202330; }
@media (max-width: 639px) { header, footer { padding: 16px; } .upload-body { padding: 16px; } .file-picker { flex-direction: column; align-items: flex-start; } .metadata-grid { grid-template-columns: 1fr; gap: 12px; } input:not([type=file]), select { font-size: 16px; } footer { flex-wrap: wrap; } }
@media (prefers-reduced-motion: reduce) { button { transition: none; } }

.article-upload-dialog { width: min(840px, calc(100vw - 32px)); }
.upload-workspace { display: grid; grid-template-columns: 200px minmax(0,1fr); gap: 24px; margin-top: 24px; }
.upload-file-list { display: flex; flex-direction: column; gap: 8px; }
.upload-file-list button { display: grid; gap: 5px; text-align: left; white-space: normal; overflow-wrap: anywhere; padding: 12px; border: 1px solid transparent; }
.upload-file-list button.active { background: #f0edff; border-color: #d9dce6; }
.upload-file-list span { font-size: 12px; color: #686d7c; }
.upload-file-details { min-width: 0; }
.upload-file-details fieldset { margin: 0; padding: 0; border: 0; }
.upload-file-details .metadata-grid { grid-template-columns: 1fr; }
.apply-upload-category { margin-top: 16px; font-size: 12px; }
@media (max-width: 639px) { .upload-workspace { grid-template-columns: 1fr; gap: 16px; } .upload-file-list { flex-direction: row; flex-wrap: wrap; } .upload-file-list button { max-width: 100%; } }
</style>
