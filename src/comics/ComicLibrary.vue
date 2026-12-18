<template>
  <section class="mx-auto max-w-[1440px] px-3 py-4 sm:px-6">
    <header class="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2">
        <RouterLink :to="comicId || editing ? { name: 'comics' } : { name: 'images' }" class="btn btn-ghost btn-sm shrink-0">
          ‹ {{ comicId || editing ? '漫画库' : '图片管理' }}
        </RouterLink>
        <h1 class="truncate text-xl font-bold">{{ heading }}</h1>
      </div>
      <RouterLink v-if="!comicId && !editing" :to="{ name: 'comics', query: { new: '1' }, state: { comicImages: [] } }" class="btn btn-primary btn-sm">新建漫画</RouterLink>
      <div v-else-if="comic && !editing" class="flex gap-2">
        <button class="btn btn-sm" :aria-pressed="favoriteIds.has(comic.id)" @click="toggleFavorite(comic.id)">
          <Heart :size="16" :fill="favoriteIds.has(comic.id) ? 'currentColor' : 'none'" />
          {{ favoriteIds.has(comic.id) ? '已收藏' : '收藏' }}
        </button>
        <RouterLink :to="{ name: 'comics', params: { comicId }, query: { edit: '1' } }" class="btn btn-outline btn-sm">编辑漫画</RouterLink>
      </div>
    </header>

    <p v-if="syncError" class="alert alert-warning mb-3" role="alert">{{ syncError }} <button class="btn btn-sm" @click="refresh">重试</button></p>
    <nav v-if="!comicId && !editing && comics.length" class="mb-4 flex flex-wrap gap-1" aria-label="漫画筛选">
      <button v-for="tab in tabs" :key="tab.id" class="btn btn-sm" :class="filter === tab.id ? 'btn-primary' : 'btn-ghost'"
        :aria-pressed="filter === tab.id" @click="filter = tab.id">{{ tab.label }} {{ tab.items.length }}</button>
    </nav>
    <p v-if="loadError" class="alert alert-error" role="alert">{{ loadError }} <button class="btn btn-ghost btn-sm" @click="load">重试</button></p>
    <p v-else-if="loading" role="status" class="py-10 text-center opacity-70">正在加载漫画…</p>
    <ComicEditor
      v-else-if="editing"
      :key="route.fullPath"
      :initial="comic"
      :seed="seed"
      @dirty="dirty = $event"
      @saved="openSaved"
      @deleted="openLibrary"
    />
    <ComicReader v-else-if="comic" :key="comic.id" :comic="comic" :resume="positions[comic.id] || comic.resume" :can-initialize="!syncError" @position="savePosition" />
    <div v-else-if="visibleComics.length" class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      <article v-for="entry in visibleComics" :key="entry.id" class="relative min-w-0">
      <RouterLink
        :to="{ name: 'comics', params: { comicId: entry.id } }"
        class="block overflow-hidden rounded-xl border border-base-300 bg-base-100 transition hover:border-primary focus-visible:outline-2"
      >
        <img v-if="entry.cover" :src="comicImageUrl(entry.cover, 'thumbnail')" alt="" loading="lazy" class="aspect-[4/5] w-full bg-base-200 object-cover" />
        <div v-else class="grid aspect-[4/5] place-content-center bg-base-200 opacity-70">封面不可用</div>
        <div class="p-3">
          <h2 class="truncate font-semibold">{{ entry.title }}</h2>
          <p class="mt-1 text-sm opacity-70"><span v-if="positions[entry.id]">读到 {{ positions[entry.id].number }} / </span>{{ entry.pageCount }} 页<span v-if="entry.cleanCount"> · {{ entry.cleanCount }} 页有无字图</span></p>
          <progress v-if="positions[entry.id]" class="progress progress-primary mt-2 block h-1 w-full" :value="positions[entry.id].number" :max="entry.pageCount" aria-label="阅读进度"></progress>
        </div>
      </RouterLink>
      <button class="btn btn-circle btn-sm absolute right-2 top-2 bg-base-100"
        :aria-label="(favoriteIds.has(entry.id) ? '取消收藏 ' : '收藏 ') + entry.title"
        :aria-pressed="favoriteIds.has(entry.id)" @click="toggleFavorite(entry.id)">
        <Heart :size="17" :class="{ 'text-rose-600': favoriteIds.has(entry.id) }" :fill="favoriteIds.has(entry.id) ? 'currentColor' : 'none'" />
      </button>
      </article>
    </div>
    <p v-else-if="comics.length" class="py-10 text-center opacity-70">{{ filter === 'favorites' ? '点击封面上的爱心收藏漫画。' : '还没有阅读记录。' }}</p>
    <p v-else class="rounded-xl border border-base-300 p-10 text-center opacity-70">还没有漫画。可新建漫画，或在图片管理中多选图片后创建。</p>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { mediaJson } from '../api/client.js'
import { Heart } from '@lucide/vue'
import { useComicReading } from './useComicReading.js'
import ComicEditor from './ComicEditor.vue'
import ComicReader from './ComicReader.vue'
import { comicImageUrl } from './comicImages.js'

const route = useRoute()
const router = useRouter()
const comicId = computed(() => route.params.comicId || '')
const editing = computed(() => comicId.value ? route.query.edit === '1' : route.query.new === '1')
const comic = ref(null)
const seed = ref([])
const comics = ref([])
const { positions, favoriteIds, toggleFavorite, savePosition, syncError, refresh, flush } = useComicReading()
const filter = ref('all')
const tabs = computed(() => [
  { id: 'all', label: '全部', items: comics.value },
  { id: 'favorites', label: '我的收藏', items: comics.value.filter(item => favoriteIds.value.has(item.id)) },
  { id: 'reading', label: '继续阅读', items: comics.value.filter(item => positions.value[item.id])
    .sort((a, b) => positions.value[b.id].readAt.localeCompare(positions.value[a.id].readAt)) },
])
const visibleComics = computed(() => tabs.value.find(tab => tab.id === filter.value).items)
const loading = ref(false)
const loadError = ref('')
const dirty = ref(false)
let request
const heading = computed(() => editing.value ? (comicId.value ? '编辑漫画' : '新建漫画') : comic.value?.title || '漫画')

async function load() {
  request?.abort()
  const controller = new AbortController()
  request = controller
  comic.value = null
  loadError.value = ''
  seed.value = editing.value && !comicId.value ? (window.history.state?.comicImages || []) : []
  if (!comicId.value && editing.value) {
    loading.value = false
    return
  }
  loading.value = true
  try {
    await flush()
    await refresh()
    if (controller.signal.aborted) return
    if (comicId.value) {
      const response = await mediaJson(`/api/comics/${encodeURIComponent(comicId.value)}`, { signal: controller.signal })
      if (!controller.signal.aborted) comic.value = response
    } else {
      const response = await mediaJson('/api/comics', { signal: controller.signal })
      if (!controller.signal.aborted) comics.value = response.comics
    }
  } catch (error) {
    if (!controller.signal.aborted) loadError.value = error.message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

function confirmNavigation() {
  return !dirty.value || window.confirm('当前修改尚未保存，确定离开？')
}

function warnBeforeUnload(event) {
  if (!dirty.value) return
  event.preventDefault()
  event.returnValue = ''
}

function openSaved(id) {
  dirty.value = false
  router.replace({ name: 'comics', params: { comicId: id } })
}

function openLibrary() {
  dirty.value = false
  router.replace({ name: 'comics' })
}

onBeforeRouteLeave(confirmNavigation)
onBeforeRouteUpdate(confirmNavigation)
onMounted(() => window.addEventListener('beforeunload', warnBeforeUnload))
onUnmounted(() => {
  request?.abort()
  window.removeEventListener('beforeunload', warnBeforeUnload)
})
watch(() => route.fullPath, () => {
  if (route.name !== 'comics') return
  dirty.value = false
  load()
}, { immediate: true })
</script>
