<template>
  <dialog ref="dialog" class="modal" @close="$emit('close')">
    <div class="modal-box max-w-3xl">
      <div class="mb-3 flex items-center justify-between gap-2">
        <h2 class="text-lg font-semibold">{{ title }}</h2>
        <button type="button" class="btn btn-ghost btn-sm" aria-label="关闭图片选择" @click="dialog.close()">✕</button>
      </div>
      <form class="mb-3 flex gap-2" @submit.prevent="load()">
        <input v-model="keyword" class="input input-bordered min-w-0 flex-1" type="search" aria-label="搜索图库" placeholder="按标题或文件名搜索图库" />
        <button class="btn">搜索</button>
      </form>
      <p v-if="error" class="mb-3 text-error" role="alert">{{ error }}</p>
      <div class="grid max-h-[48vh] grid-cols-2 gap-2 overflow-auto p-1 sm:grid-cols-4">
        <button
          v-for="image in images"
          :key="image.id"
          type="button"
          :disabled="image.id === excludedId"
          :aria-pressed="chosen.has(image.id)"
          class="overflow-hidden rounded-lg border text-left disabled:opacity-35"
          :class="chosen.has(image.id) ? 'border-primary ring-2 ring-primary' : 'border-base-300'"
          @click="choose(image)"
        >
          <img :src="comicImageUrl(image, 'thumbnail')" alt="" loading="lazy" class="aspect-square w-full bg-base-200 object-cover" />
          <span class="block truncate p-2 text-sm">{{ image.title || image.originalName }}</span>
        </button>
      </div>
      <p v-if="!loading && !error && !images.length" class="py-4 text-center opacity-70">没有找到图片</p>
      <p v-if="loading" class="py-2 text-center opacity-70" role="status">正在加载图片…</p>
      <div class="modal-action flex-wrap">
        <button v-if="hasMore" type="button" class="btn btn-ghost" :disabled="loading" @click="load(true)">加载更多</button>
        <button v-if="multiple" type="button" class="btn btn-primary" :disabled="!chosen.size" @click="finish([...chosen.values()])">添加 {{ chosen.size }} 张</button>
      </div>
    </div>
    <form method="dialog" class="modal-backdrop"><button>关闭</button></form>
  </dialog>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { mediaJson } from '../api/client.js'
import { comicImageUrl } from './comicImages.js'

const props = defineProps({ title: String, multiple: Boolean, excludedId: String })
const emit = defineEmits(['close', 'choose'])
const dialog = ref(null)
const keyword = ref('')
const search = ref('')
const images = ref([])
const chosen = ref(new Map())
const hasMore = ref(false)
const loading = ref(false)
const error = ref('')
let request

async function load(append = false) {
  request?.abort()
  const controller = new AbortController()
  request = controller
  if (!append) {
    search.value = keyword.value.trim()
    images.value = []
    hasMore.value = false
  }
  loading.value = true
  error.value = ''
  try {
    const params = new URLSearchParams({ offset: images.value.length, limit: 48, keyword: search.value, sort: 'name' })
    const data = await mediaJson(`/api/image?${params}`, { signal: controller.signal })
    if (controller.signal.aborted) return
    images.value = [...images.value, ...data.images]
    hasMore.value = data.hasMore
  } catch (err) {
    if (!controller.signal.aborted) error.value = err.message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

function choose(image) {
  if (!props.multiple) return finish([image])
  if (chosen.value.has(image.id)) chosen.value.delete(image.id)
  else chosen.value.set(image.id, image)
}

function finish(selection) {
  emit('choose', selection)
  dialog.value.close()
}

onMounted(() => {
  dialog.value.showModal()
  load()
})
onUnmounted(() => request?.abort())
</script>
