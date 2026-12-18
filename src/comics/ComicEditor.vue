<template>
  <form @submit.prevent="save">
    <fieldset :disabled="busy" class="min-w-0 space-y-4">
    <div class="flex flex-wrap items-end gap-3 rounded-xl border border-base-300 bg-base-100 p-4">
      <label class="grid min-w-40 flex-1 gap-1 text-sm font-medium">
        漫画标题
        <input v-model.trim="title" required maxlength="160" class="input input-bordered w-full" />
      </label>
      <button type="button" class="btn btn-outline" @click="picker = 'append'">从图库添加页</button>
      <button class="btn btn-primary" :disabled="busy || !pages.length || !title">{{ busy ? '正在保存…' : '保存漫画' }}</button>
    </div>
    <p v-if="error" class="alert alert-error" role="alert">{{ error }}</p>
    <p v-if="!pages.length" class="rounded-xl border border-base-300 p-8 text-center opacity-70">从图库添加带字原图，第一张作为封面。</p>

    <div v-else class="grid items-start gap-4 lg:grid-cols-[minmax(14rem,19rem)_minmax(0,1fr)]">
      <aside class="rounded-xl border border-base-300 bg-base-100 p-3">
        <h2 class="mb-2 font-semibold">页序 <span class="text-sm font-normal opacity-70">· {{ pages.length }} 页</span></h2>
        <ol class="max-h-[60vh] space-y-1 overflow-y-auto p-0.5">
          <li
            v-for="(page, index) in pages"
            :key="page.id"
            class="flex items-center gap-1 rounded-lg border p-1"
            :class="page.id === activeId ? 'border-primary bg-base-200' : 'border-transparent'"
            @dragover.prevent
            @drop.prevent="drop(index)"
          >
            <button
              type="button"
              draggable="true"
              class="flex min-w-0 flex-1 cursor-grab items-center gap-2 rounded p-1 text-left"
              :aria-current="page.id === activeId ? 'page' : undefined"
              @dragstart="startDrag($event, page.id)"
              @dragend="dragged = ''"
              @click="activeId = page.id"
            >
              <img v-if="images[page.originalId]" :src="comicImageUrl(images[page.originalId], 'thumbnail')" alt="" loading="lazy" class="size-10 shrink-0 rounded object-cover" />
              <span class="min-w-0 truncate text-sm">{{ index + 1 }}. {{ images[page.originalId]?.title || images[page.originalId]?.originalName || '原图不可用' }}</span>
            </button>
            <button type="button" class="btn btn-ghost btn-xs px-1" :aria-label="`上移第 ${index + 1} 页`" :disabled="index === 0" @click="moveItem(pages, index, index - 1)">↑</button>
            <button type="button" class="btn btn-ghost btn-xs px-1" :aria-label="`下移第 ${index + 1} 页`" :disabled="index === pages.length - 1" @click="moveItem(pages, index, index + 1)">↓</button>
          </li>
        </ol>
      </aside>

      <section v-if="activePage" class="min-w-0 space-y-4 rounded-xl border border-base-300 bg-base-100 p-4">
        <div class="flex items-center justify-between gap-2">
          <h2 class="font-semibold">第 {{ activeIndex + 1 }} 页</h2>
          <button type="button" class="btn btn-ghost btn-sm text-error" @click="removePage">移除本页</button>
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <div v-for="variant in ['original', 'clean']" :key="variant" class="rounded-lg bg-base-200 p-3">
            <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
              <h3 class="font-medium">{{ variant === 'original' ? '带字原图' : '无字图' }}</h3>
              <div class="flex gap-1">
                <button type="button" class="btn btn-sm" @click="picker = variant">{{ variant === 'original' || activePage.cleanId ? '更换' : '选择无字图' }}</button>
                <button v-if="variant === 'clean' && activePage.cleanId" type="button" class="btn btn-ghost btn-sm" @click="activePage.cleanId = null">解除配对</button>
              </div>
            </div>
            <ComicArtwork
              v-if="variant === 'original' || activePage.cleanId"
              :image="images[variant === 'original' ? activePage.originalId : activePage.cleanId]"
              :label="variant === 'original' ? '带字原图' : '无字图'"
              :regions="variant === 'original' ? regions : []"
              class="comic-editor-art"
              eager
            />
            <p v-else class="py-6 text-center text-sm opacity-70">尚未配对</p>
          </div>
        </div>
        <ComicTextEditor
          :key="activePage.id"
          :page="activePage"
          :original="images[activePage.originalId]"
          @regions="regions = $event"
        />
      </section>
    </div>

    <button v-if="initial" type="button" class="btn btn-ghost btn-sm text-error" :disabled="busy" @click="deleteComic">删除漫画</button>
    </fieldset>
  </form>
  <Teleport to="body">
    <ComicImagePicker
      v-if="picker"
      :title="{ append: '添加漫画页', original: '选择带字原图', clean: '选择无字图' }[picker]"
      :multiple="picker === 'append'"
      :excluded-id="picker === 'clean' ? activePage.originalId : picker === 'original' ? activePage.cleanId : undefined"
      @choose="applySelection"
      @close="picker = ''"
    />
  </Teleport>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { mediaJson } from '../api/client.js'
import ComicArtwork from './ComicArtwork.vue'
import ComicImagePicker from './ComicImagePicker.vue'
import ComicTextEditor from './ComicTextEditor.vue'
import { comicImageUrl, moveItem } from './comicImages.js'

const props = defineProps({ initial: Object, seed: { type: Array, required: true } })
const emit = defineEmits(['dirty', 'saved', 'deleted'])
const title = ref(props.initial?.title || '')
const pages = ref(props.initial ? JSON.parse(JSON.stringify(props.initial.pages)) : props.seed.map(makePage))
const images = ref(props.initial ? { ...props.initial.images } : Object.fromEntries(props.seed.map(image => [image.id, image])))
const activeId = ref(pages.value[0]?.id || '')
const activeIndex = computed(() => pages.value.findIndex(page => page.id === activeId.value))
const activePage = computed(() => pages.value[activeIndex.value])
const picker = ref('')
const dragged = ref('')
const regions = ref([])
const busy = ref(false)
const dirty = ref(!props.initial && !!pages.value.length)
const error = ref('')

watch([title, pages], () => { dirty.value = true }, { deep: true, flush: 'sync' })
watch(dirty, value => emit('dirty', value), { immediate: true })
watch(activeId, () => { regions.value = [] })

function makePage(image) {
  return { id: crypto.randomUUID(), originalId: image.id, cleanId: null, blocks: [] }
}

function applySelection(selection) {
  for (const image of selection) images.value[image.id] = image
  if (picker.value === 'append') {
    const added = selection.map(makePage)
    pages.value.push(...added)
    activeId.value = added[0].id
  } else if (picker.value === 'original') {
    activePage.value.originalId = selection[0].id
    regions.value = []
  } else {
    activePage.value.cleanId = selection[0].id
  }
}

function startDrag(event, id) {
  dragged.value = id
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', id)
}

function drop(index) {
  moveItem(pages.value, pages.value.findIndex(page => page.id === dragged.value), index)
  dragged.value = ''
}

function removePage() {
  if (!window.confirm('从漫画移除此页？图库中的图片会保留。')) return
  const index = activeIndex.value
  pages.value.splice(index, 1)
  activeId.value = pages.value[Math.min(index, pages.value.length - 1)]?.id || ''
}

async function save() {
  if (busy.value || !title.value || !pages.value.length) return
  busy.value = true
  error.value = ''
  try {
    const initial = props.initial
    const saved = await mediaJson(initial ? `/api/comics/${initial.id}` : '/api/comics', {
      method: initial ? 'PUT' : 'POST',
      body: { title: title.value, pages: pages.value, revision: initial?.revision },
    })
    emit('saved', saved.id)
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

async function deleteComic() {
  if (!window.confirm('删除这部漫画？图库中的图片会保留。')) return
  busy.value = true
  error.value = ''
  try {
    await mediaJson(`/api/comics/${props.initial.id}?revision=${props.initial.revision}`, { method: 'DELETE' })
    emit('deleted')
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.comic-editor-art :deep(img) { max-height: 48vh; object-fit: contain; }
</style>
