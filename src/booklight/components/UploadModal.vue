<script setup>
import { computed, ref, watch } from 'vue'
import BooklightDialog from './BooklightDialog.vue'
import { Upload, X } from '@lucide/vue'
import { commitImport, previewImport, reprocessBook, uploadBook } from '../services/library'

const props = defineProps({ open: Boolean, initialUrl: { type: String, default: '' } })
const emit = defineEmits(['close', 'finished'])
const mode = ref('file')
const fileInput = ref(null)
const file = ref(null)
const progress = ref(0)
const stage = ref('')
const pending = computed(() => Boolean(stage.value))
const error = ref('')
const failedBookId = ref(null)
const url = ref('')
const title = ref('')
const author = ref('')
const text = ref('')
const preview = ref(null)
const duplicate = ref(null)
const canPreview = computed(() => mode.value === 'url' ? url.value.trim() : title.value.trim() && text.value.trim())

watch(() => props.open, (open) => {
  if (open) {
    mode.value = props.initialUrl ? 'url' : 'file'
    url.value = props.initialUrl
  } else {
    file.value = null
    if (fileInput.value) fileInput.value.value = ''
    progress.value = 0
    error.value = ''
    failedBookId.value = null
    preview.value = duplicate.value = null
    title.value = author.value = text.value = url.value = ''
  }
})
function changeMode(value) {
  mode.value = value
  preview.value = duplicate.value = null
  error.value = ''
}
function selectFile(event) {
  file.value = event.target.files?.[0] || null
  failedBookId.value = null
  error.value = ''
}
async function submitFile() {
  if (!file.value || pending.value) return
  const retryId = failedBookId.value
  stage.value = retryId ? '正在解析 EPUB…' : '正在上传文件…'
  progress.value = 0
  error.value = ''
  try {
    const result = retryId ? await reprocessBook(retryId) : await uploadBook(file.value, {
      onProgress: (value) => { progress.value = value },
      onTransferred: () => { stage.value = '正在解析 EPUB…' },
    })
    emit('finished', result)
    if (result.status === 'failed') {
      failedBookId.value = result.id
      error.value = result.error || 'EPUB 解析失败，可以重试解析或选择其他文件。'
    } else emit('close')
  } catch (cause) { error.value = cause.message }
  finally { stage.value = '' }
}
async function prepare() {
  if (!canPreview.value || pending.value) return
  stage.value = mode.value === 'url' ? '正在下载并提取内容…' : '正在准备正文…'
  error.value = ''
  duplicate.value = null
  try {
    const result = await previewImport({ mode: mode.value, url: url.value, title: title.value, author: author.value, text: text.value })
    if (result.duplicate) duplicate.value = result.duplicate
    else preview.value = result
  } catch (cause) { error.value = cause.message }
  finally { stage.value = '' }
}
async function save() {
  if (!preview.value?.title.trim() || pending.value) return
  stage.value = '正在保存到书房…'
  error.value = ''
  try {
    const result = await commitImport({ draft_id: preview.value.draft_id, title: preview.value.title, author: preview.value.author })
    emit('finished', result)
    emit('close')
  } catch (cause) { error.value = cause.message }
  finally { stage.value = '' }
}
</script>

<template>
  <BooklightDialog :open="open" :dismissible="!pending" aria-labelledby="booklight-upload-title" @dismiss="emit('close')">
    <div class="modal-box max-w-2xl rounded-3xl border border-base-300">
      <div class="flex items-start gap-3">
        <h3 id="booklight-upload-title" class="font-serif text-xl font-semibold">添加阅读内容</h3>
        <button class="btn btn-ghost btn-circle btn-sm ml-auto" aria-label="关闭添加内容" :disabled="pending" @click="emit('close')"><X :size="16" /></button>
      </div>
      <div class="mt-5 flex flex-wrap gap-2" aria-label="导入方式">
        <button v-for="(label, key) in { file: '本地 EPUB', url: '链接导入', text: '粘贴正文' }" :key="key" class="btn btn-sm rounded-full" :class="mode === key ? 'btn-primary' : 'btn-ghost'" :aria-pressed="mode === key" :disabled="pending" @click="changeMode(key)">{{ label }}</button>
      </div>
      <template v-if="mode === 'file'">
        <p class="mt-4 text-sm text-base-content/65">选择 EPUB 文件，解析后即可阅读。</p>
        <label class="mt-4 block rounded-2xl border border-base-300 bg-base-200 p-4">
          <span class="mb-2 block text-sm font-medium">EPUB 文件</span>
          <input ref="fileInput" class="file-input w-full" type="file" accept=".epub,application/epub+zip" :disabled="pending" @change="selectFile" />
        </label>
      </template>
      <form v-else-if="!preview" class="mt-5 grid gap-4" @submit.prevent="prepare">
        <label v-if="mode === 'url'" class="grid gap-2 text-sm">文章网页或 EPUB 下载链接<input v-model="url" class="input w-full" type="url" maxlength="4000" placeholder="https://…" :disabled="pending" required /></label>
        <template v-else>
          <label class="grid gap-2 text-sm">标题<input v-model="title" class="input w-full" maxlength="500" :disabled="pending" required /></label>
          <label class="grid gap-2 text-sm">作者（可选）<input v-model="author" class="input w-full" maxlength="300" :disabled="pending" /></label>
          <label class="grid gap-2 text-sm">来源链接（可选）<input v-model="url" class="input w-full" type="url" maxlength="4000" :disabled="pending" /></label>
          <label class="grid gap-2 text-sm">正文<textarea v-model="text" class="textarea min-h-48 w-full" maxlength="500000" :disabled="pending" required placeholder="粘贴文章正文，按换行保留段落"></textarea></label>
        </template>
        <p v-if="mode === 'url'" class="text-xs leading-6 text-base-content/60">提取后先预览，再保存。需要登录或动态加载的网页可改用“粘贴正文”。</p>
        <button class="btn rounded-full justify-self-start" :disabled="pending || !canPreview">提取并预览</button>
      </form>
      <section v-else class="mt-5 grid gap-4">
        <p class="text-xs text-base-content/60">{{ preview.kind === 'book' ? '书籍' : '文章' }} · {{ preview.chapter_count }} 个章节</p>
        <label class="grid gap-2 text-sm">标题<input v-model="preview.title" class="input w-full" maxlength="500" :disabled="pending" /></label>
        <label class="grid gap-2 text-sm">作者<input v-model="preview.author" class="input w-full" maxlength="300" :disabled="pending" /></label>
        <a v-if="preview.source_url" :href="preview.source_url" target="_blank" rel="noopener noreferrer" class="truncate text-sm text-primary">查看来源</a>
        <div class="max-h-64 overflow-y-auto whitespace-pre-wrap rounded-2xl bg-base-200 p-4 text-sm leading-7">{{ preview.excerpt }}</div>
        <p v-if="preview.preview_truncated" class="text-xs text-base-content/60">这里只展示部分内容，导入时保存完整正文。</p>
        <button class="btn btn-ghost btn-sm justify-self-start" :disabled="pending" @click="preview = null">返回修改来源</button>
      </section>
      <div v-if="duplicate" role="status" class="mt-4 rounded-xl bg-base-200 p-4 text-sm">书房已有《{{ duplicate.title }}》。<RouterLink :to="{ name: 'book', params: { id: duplicate.id } }" class="ml-2 text-primary" @click="emit('close')">打开已有内容</RouterLink></div>
      <div v-if="pending" class="mt-4"><p role="status" class="text-sm">{{ stage }}</p><progress class="progress progress-primary mt-2 w-full" :value="stage === '正在上传文件…' ? progress : undefined" max="100" :aria-label="stage"></progress></div>
      <p v-if="error" role="alert" class="mt-3 text-sm text-error">{{ error }}</p>
      <div class="modal-action">
        <button class="btn btn-ghost rounded-full" :disabled="pending" @click="emit('close')">取消</button>
        <button v-if="mode === 'file'" class="btn btn-primary rounded-full" :disabled="!file || pending" @click="submitFile"><Upload :size="15" /> {{ failedBookId ? '重试解析' : '开始上传' }}</button>
        <button v-else-if="preview" class="btn btn-primary rounded-full" :disabled="!preview.title.trim() || pending" @click="save">加入待读</button>
      </div>
    </div>
  </BooklightDialog>
</template>
