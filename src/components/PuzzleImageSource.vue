<template>
  <section class="image-source">
    <template v-if="mode === 'library'">
      <form class="image-filters" @submit.prevent="loadImages()"><label>图片目录<select v-model="folderId" @change="loadImages()"><option value="">全部图片</option><option v-for="folder in folders" :key="folder.id" :value="folder.id">{{ folder.name }}</option></select></label><label>搜索图片<input v-model="keyword" type="search" placeholder="输入图片名称" /></label><button type="submit" :disabled="loading">搜索</button></form>
      <div class="random-image-actions"><button class="random-image" type="button" :disabled="loading || selecting || randomizing" @click="randomImage">{{ randomizing ? '正在随机抽取…' : folderId ? '从当前目录随机抽一张' : '从全部图片随机抽一张' }}</button><span>从整个范围抽取，不限于已加载的图片，也不受搜索词限制。</span></div>
      <p v-if="loading && !images.length" role="status">正在读取图片管理中的图片…</p>
      <div v-if="images.length" class="image-options"><button v-for="image in images" :key="image.id" type="button" class="image-option" :disabled="randomizing || selecting" :class="{ selected: selectedId === image.id }" :aria-pressed="selectedId === image.id" @click="selectImage(image)"><img :src="imageUrl(image, 'thumbnail')" :alt="image.title || image.originalName" loading="lazy" /><span>{{ image.title || image.originalName || '未命名图片' }}</span></button></div>
      <p v-else-if="!loading && !error" class="image-empty">没有找到图片，可以切换目录、修改搜索词，或直接上传一张图片。</p>
      <button v-if="hasMore" class="load-images" :disabled="loading" @click="loadImages(true)">{{ loading ? '正在加载…' : '加载更多' }}</button>
      <button v-if="error && !images.length" @click="loadImages()">重新加载图片</button>
    </template>
    <template v-else>
      <label class="upload-picker"><Upload :size="28" /><strong>上传一张图片，开始{{ activity }}</strong><span>支持浏览器可解码的常见图片格式，最大 30 MB</span><input class="puzzle-image-upload" type="file" accept="image/*" @change="onUpload" /></label>
      <p class="image-note">只在当前浏览器中用于本次挑战，不会自动加入图片管理。动图取载入时的单帧。</p>
    </template>
    <p v-if="selecting" class="image-note" role="status">正在读取高清原图…</p>
    <p v-if="error" class="image-error" role="alert">{{ error }}</p>
    <figure v-if="chosen" class="chosen-image"><img :src="chosen.image" :alt="chosen.title" /><figcaption><strong>{{ chosen.title }}</strong><span>{{ chosen.width }} × {{ chosen.height }} · 已保留原始比例</span></figcaption></figure>
  </section>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { Upload } from '@lucide/vue'
import { mediaJson, mediaUrl } from '../api/client.js'
import { encodePuzzleFrame } from '../utils/puzzleFrame.js'

const props = defineProps({ mode: { type: String, required: true }, activity: { type: String, default: '拼图' } })
const emit = defineEmits(['ready', 'reset'])
const images = ref([])
const folders = ref([])
const folderId = ref('')
const keyword = ref('')
const hasMore = ref(false)
const loading = ref(false)
const selecting = ref(false)
const randomizing = ref(false)
const selectedId = ref('')
const chosen = ref(null)
const error = ref('')
let listController
let randomController
let selectionVersion = 0
let disposed = false
const imageUrl = (image, kind) => mediaUrl(`/api/image/${encodeURIComponent(image.id)}/${kind}?v=${encodeURIComponent(image.imageVersion || '')}`)

async function loadImages(append = false) {
  randomController?.abort()
  if (randomizing.value) { selectionVersion++; randomizing.value = false; selecting.value = false }
  listController?.abort()
  const controller = new AbortController()
  listController = controller
  loading.value = true
  error.value = ''
  if (!append) { images.value = []; hasMore.value = false }
  try {
    const query = new URLSearchParams({ offset: String(append ? images.value.length : 0), limit: '24', keyword: keyword.value.trim() })
    if (folderId.value) query.set('folderId', folderId.value)
    const data = await mediaJson(`/api/image?${query}`, { signal: controller.signal })
    if (disposed || controller.signal.aborted) return
    images.value = append ? [...images.value, ...(data.images || [])] : data.images || []
    hasMore.value = !!data.hasMore
  } catch (reason) { if (!disposed && !controller.signal.aborted) error.value = reason.message || '读取图片失败，请重试。' }
  finally { if (!disposed && listController === controller) loading.value = false }
}
async function loadFolders() {
  try { const data = await mediaJson('/api/image/folders'); if (!disposed) folders.value = data.folders || [] }
  catch { /* Folder filtering is optional; browsing all images remains available. */ }
}
async function choose(url, metadata, objectUrl = false) {
  const version = ++selectionVersion
  selecting.value = true
  error.value = ''
  chosen.value = null
  emit('reset')
  try {
    const image = new Image()
    image.crossOrigin = 'anonymous'
    image.src = url
    await image.decode()
    if (disposed || version !== selectionVersion) return
    const frame = { ...encodePuzzleFrame(image, image.naturalWidth, image.naturalHeight), ...metadata }
    chosen.value = frame
    selectedId.value = metadata.imageId || ''
    emit('ready', frame)
  } catch (reason) { if (!disposed && version === selectionVersion) error.value = `无法使用这张图片，请尝试其他图片。${reason.message || ''}` }
  finally { if (objectUrl) URL.revokeObjectURL(url); if (!disposed && version === selectionVersion) selecting.value = false }
}
function selectImage(image) { return choose(imageUrl(image, 'file'), { title: image.title || image.originalName || '图片管理中的图片', imageId: image.id, kind: 'library' }) }
async function randomImage() {
  if (randomizing.value || selecting.value) return
  const controller = new AbortController()
  randomController = controller
  randomizing.value = true
  error.value = ''
  chosen.value = null
  selectedId.value = ''
  emit('reset')
  try {
    const query = new URLSearchParams({ offset: '0', limit: '1' })
    if (folderId.value) query.set('folderId', folderId.value)
    const first = await mediaJson(`/api/image?${query}`, { signal: controller.signal })
    if (disposed || controller.signal.aborted) return
    const total = first.total || 0
    if (!total) throw new Error('当前范围没有图片，请切换目录或上传图片。')
    const offset = Math.floor(Math.random() * total)
    query.set('offset', String(offset))
    const data = offset === 0 ? first : await mediaJson(`/api/image?${query}`, { signal: controller.signal })
    if (disposed || controller.signal.aborted) return
    if (!data.images?.[0]) throw new Error('图片列表发生变化，请重新抽取。')
    await selectImage(data.images[0])
  } catch (reason) { if (!disposed && !controller.signal.aborted) error.value = reason.message || '随机抽取失败，请重试。' }
  finally { if (!disposed && randomController === controller) randomizing.value = false }
}
function onUpload(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  selectionVersion++
  chosen.value = null
  selecting.value = false
  emit('reset')
  if (!file.type.startsWith('image/')) { error.value = '请选择图片文件。'; return }
  if (file.size > 30 * 1024 * 1024) { error.value = '图片超过 30 MB，请压缩后再试。'; return }
  choose(URL.createObjectURL(file), { title: file.name, kind: 'upload' }, true)
}
watch(() => props.mode, mode => {
  randomController?.abort()
  randomizing.value = false
  selectionVersion++
  selecting.value = false
  selectedId.value = ''
  chosen.value = null
  error.value = ''
  emit('reset')
  listController?.abort()
  if (mode === 'library') { loadImages(); loadFolders() }
}, { immediate: true })
onBeforeUnmount(() => { disposed = true; selectionVersion++; listController?.abort(); randomController?.abort() })
</script>

<style scoped>
.image-source { min-width: 0; }
.random-image-actions { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 16px; }
.random-image-actions span { color: #686d7c; font-size: 11px; line-height: 1.8; }
.image-filters { display: flex; align-items: end; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; }
.image-filters label { display: flex; flex: 1; flex-direction: column; gap: 6px; min-width: 120px; font-size: 12px; color: #686d7c; }
.image-filters :is(input, select) { width: 100%; min-width: 0; border: 1px solid #e6e7ed; border-radius: 8px; background: white; padding: 10px; font-size: 13px; }
button { padding: 10px 12px; border: 1px solid #e6e7ed; border-radius: 8px; background: white; color: #4f46e5; font-size: 13px; cursor: pointer; }
button:disabled { opacity: .5; cursor: wait; }
.image-options { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 10px; max-height: 400px; overflow: auto; padding: 3px; }
.image-option { display: flex; flex-direction: column; padding: 6px; color: #202330; text-align: left; min-width: 0; }
.image-option img { width: 100%; height: 100px; object-fit: contain; background: #f1f2f6; border-radius: 4px; }
.image-option span { max-width: 100%; padding: 7px 2px 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }
.image-option.selected { border-color: #4f46e5; background: #efedfc; }
.load-images { margin-top: 12px; }
.image-note, .image-empty { margin-top: 12px; color: #686d7c; font-size: 12px; line-height: 1.8; }
.image-error { margin-top: 12px; padding: 12px; color: #9a3412; background: #fff7ed; border-radius: 8px; font-size: 13px; line-height: 1.8; overflow-wrap: anywhere; }
.upload-picker { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; padding: 42px 18px; border: 1px dashed #a5a2dc; border-radius: 14px; background: white; text-align: center; cursor: pointer; }
.upload-picker svg { color: #4f46e5; }
.upload-picker strong { font-size: 16px; }
.upload-picker span { color: #686d7c; font-size: 12px; }
.upload-picker input { max-width: 100%; font-size: 13px; }
.chosen-image { margin-top: 24px; }
.chosen-image > img { display: block; width: 100%; max-height: 50vh; object-fit: contain; background: #13151c; border-radius: 10px; }
.chosen-image figcaption { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; margin-top: 12px; font-size: 12px; line-height: 1.8; overflow-wrap: anywhere; }
.chosen-image figcaption span { color: #686d7c; }
:is(button, select, input):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
</style>
