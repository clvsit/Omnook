<template>
  <div class="comic-reader overflow-hidden rounded-xl border border-base-300 bg-base-100">
    <div class="flex flex-wrap items-center gap-2 border-b border-base-300 p-2 sm:px-3">
      <div class="join">
        <button type="button" class="btn join-item btn-sm" :class="{ 'btn-active': layout === 'scroll' }" :aria-pressed="layout === 'scroll'" @click="switchLayout('scroll')">连续阅读</button>
        <button type="button" class="btn join-item btn-sm" :class="{ 'btn-active': layout === 'single' }" :aria-pressed="layout === 'single'" @click="switchLayout('single')">单页</button>
      </div>
      <div class="join">
        <button type="button" class="btn join-item btn-sm" :class="{ 'btn-active': !clean }" :aria-pressed="!clean" @click="switchArtwork(false)">带字</button>
        <button type="button" class="btn join-item btn-sm" :class="{ 'btn-active': clean }" :aria-pressed="clean" @click="switchArtwork(true)">无字版</button>
      </div>
      <button type="button" class="btn btn-sm" :class="{ 'btn-active': showText }" :aria-expanded="showText" @click="switchText">台词</button>
      <button v-if="remoteChanged" class="btn btn-outline btn-sm" @click="followRemote">同步到第 {{ resume.number }} 页</button>
      <div class="ml-auto flex items-center gap-1">
        <button type="button" class="btn btn-ghost btn-sm" :disabled="index === 0" aria-label="上一页" @click="go(index - 1)">‹</button>
        <select :value="index" class="select select-bordered select-sm w-auto" aria-label="跳转到漫画页" @change="go(Number($event.target.value))">
          <option v-for="(page, position) in comic.pages" :key="page.id" :value="position">{{ position + 1 }} / {{ comic.pages.length }}</option>
        </select>
        <button type="button" class="btn btn-ghost btn-sm" :disabled="index === comic.pages.length - 1" aria-label="下一页" @click="go(index + 1)">›</button>
      </div>
    </div>

    <div class="comic-reading-grid" :class="{ 'has-text': showText }">
      <div
        ref="stage"
        tabindex="0"
        aria-label="漫画页面"
        class="comic-stage min-w-0 overflow-auto bg-base-200"
        @scroll.passive="onScroll"
        @wheel.passive="releaseAnchor"
        @touchmove.passive="releaseAnchor"
        @pointerdown="releaseAnchor"
      >
        <figure v-for="entry in displayedPages" :key="entry.page.id" class="comic-sheet m-0 p-2 sm:p-4">
          <figcaption class="mx-auto mb-2 max-w-5xl text-center text-xs opacity-70">
            第 {{ entry.position + 1 }} 页
            <span v-if="clean && !entry.cleanImage"> · {{ failedCleanPages.has(entry.page.id) ? '无字图加载失败，显示原图' : '暂无无字图，显示原图' }}</span>
          </figcaption>
          <ComicArtwork
            :image="(clean && entry.cleanImage) || comic.images[entry.page.originalId]"
            :label="`第 ${entry.position + 1} 页漫画图`"
            :eager="entry.position <= 2 || Math.abs(entry.position - index) <= 1"
            class="comic-reader-art"
            @settled="onImageSettled(entry.position)"
            @unavailable="onArtworkUnavailable(entry)"
          />
        </figure>
      </div>

      <aside v-if="showText" class="comic-dialogue min-w-0 overflow-auto p-4" aria-label="当前页台词">
        <h2 class="mb-3 font-semibold">第 {{ index + 1 }} 页台词</h2>
        <ol v-if="visibleBlocks.length" class="space-y-2">
          <li v-for="block in visibleBlocks" :key="block.id" class="rounded-lg border border-base-300 p-2.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs opacity-70">{{ textKinds[block.kind] }}</span>
              <button v-if="locatable(block)" type="button" class="btn btn-ghost btn-xs" @click="showOriginal(block)">定位原图</button>
            </div>
            <p class="mt-1 whitespace-pre-wrap break-words">{{ block.text }}</p>
          </li>
        </ol>
        <p v-else class="text-sm opacity-70">这页还没有台词。</p>
      </aside>
    </div>

    <Teleport to="body">
      <dialog ref="originalDialog" class="modal" @close="focused = null">
        <div class="modal-box max-w-4xl">
          <div class="mb-3 flex items-center justify-between gap-2">
            <h2 class="font-semibold">第 {{ index + 1 }} 页 · 带字原图</h2>
            <button type="button" class="btn btn-ghost btn-sm" @click="originalDialog.close()">关闭</button>
          </div>
          <ComicArtwork v-if="focused" :image="original" label="带字原图" :regions="focused.polygons" class="comic-original-art" eager />
        </div>
        <form method="dialog" class="modal-backdrop"><button>关闭</button></form>
      </dialog>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import ComicArtwork from './ComicArtwork.vue'
import { textKinds } from './comicImages.js'

const props = defineProps({ comic: { type: Object, required: true }, resume: Object, canInitialize: Boolean })
const emit = defineEmits(['position'])
const saved = props.resume || {}
const failedCleanPages = ref(new Set())
const pages = computed(() => props.comic.pages.map((page, position) => ({
  page,
  position,
  cleanImage: failedCleanPages.value.has(page.id) ? null : props.comic.images[page.cleanId],
})))
const index = ref(Math.max(0, props.comic.pages.findIndex(page => page.id === saved.pageId)))
const layout = ref(saved.layout === 'single' ? 'single' : 'scroll')
const clean = ref(saved.clean === true)
const showText = ref(saved.showText === true)
const stage = ref(null)
const originalDialog = ref(null)
const focused = ref(null)
let scrollFrame = 0
let anchor = null
const offset = ref(saved.offset || 0)

const activePage = computed(() => props.comic.pages[index.value])
const original = computed(() => props.comic.images[activePage.value.originalId])
const displayedPages = computed(() => layout.value === 'single' ? [pages.value[index.value]] : pages.value)
const visibleBlocks = computed(() => activePage.value.blocks.filter(block => block.text.trim()))

const remoteChanged = computed(() => {
  const point = props.resume
  return point && props.comic.pages.some(page => page.id === point.pageId) &&
    (point.pageId !== activePage.value.id || Math.abs(point.offset - offset.value) > 0.01 ||
      point.layout !== layout.value || point.clean !== clean.value || point.showText !== showText.value)
})

function remember(delay = false) {
  emit('position', props.comic.id, {
    pageId: activePage.value.id, number: index.value + 1, offset: offset.value,
    layout: layout.value, clean: clean.value, showText: showText.value,
  }, delay)
}

function followRemote() {
  const point = props.resume
  layout.value = point.layout
  clean.value = point.clean
  showText.value = point.showText
  go(props.comic.pages.findIndex(page => page.id === point.pageId), point.offset, false)
}

function locatable(block) {
  return original.value && block.sourceImageId === original.value.id
    && block.sourceVersion === original.value.imageVersion && block.polygons?.length
}

function showOriginal(block) {
  focused.value = block
  originalDialog.value.showModal()
}

async function go(position, fraction = 0, save = true) {
  if (position < 0 || position >= props.comic.pages.length) return
  anchor = position
  cancelAnimationFrame(scrollFrame)
  index.value = position
  offset.value = fraction
  if (save) remember()
  await nextTick()
  alignAnchor()
}

function alignAnchor() {
  if (anchor === null) return
  const area = stage.value
  const target = area?.children[layout.value === 'single' ? 0 : anchor]
  if (target) {
    const rect = target.getBoundingClientRect()
    area.scrollTop += rect.top - area.getBoundingClientRect().top + rect.height * offset.value
  }
  cancelAnimationFrame(scrollFrame)
}

function releaseAnchor() {
  anchor = null
}

async function onImageSettled(position) {
  if (anchor === null || position > anchor) return
  await nextTick()
  alignAnchor()
}

function onArtworkUnavailable(entry) {
  if (clean.value && entry.cleanImage) failedCleanPages.value.add(entry.page.id)
}

function onScroll() {
  if (anchor !== null) return
  cancelAnimationFrame(scrollFrame)
  scrollFrame = requestAnimationFrame(() => {
    const area = stage.value
    if (!area || anchor !== null) return
    const remaining = area.scrollHeight - area.clientHeight - area.scrollTop
    const marker = area.getBoundingClientRect().top + Math.min(140, area.clientHeight * 0.25)
    let first = 0
    let last = area.children.length - 1
    while (first < last) {
      const middle = Math.floor((first + last) / 2)
      if (area.children[middle].getBoundingClientRect().bottom <= marker) first = middle + 1
      else last = middle
    }
    if (layout.value === 'scroll') index.value = area.scrollTop > 0 && remaining < 2 ? props.comic.pages.length - 1 : first
    const sheet = area.children[layout.value === 'single' ? 0 : index.value]
    if (!sheet) return
    const rect = sheet.getBoundingClientRect()
    offset.value = Math.min(1, Math.max(0, (area.getBoundingClientRect().top - rect.top) / Math.max(1, rect.height)))
    remember(true)
  })
}

function switchLayout(next) {
  if (next === layout.value) return
  layout.value = next
  go(index.value, offset.value)
}

function switchArtwork(next) {
  if (next === clean.value) return
  if (next) failedCleanPages.value.clear()
  clean.value = next
  go(index.value, offset.value)
}

function switchText() {
  showText.value = !showText.value
  go(index.value, offset.value)
}

function onKey(event) {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || originalDialog.value?.open
    || event.target.closest?.('input, select, textarea, [contenteditable]')) return
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault()
    go(index.value + (event.key === 'ArrowRight' ? 1 : -1))
  } else if (event.target === stage.value && ['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '].includes(event.key)) {
    releaseAnchor()
  }
}

onMounted(() => {
  go(index.value, offset.value, props.canInitialize && !props.resume)
  window.addEventListener('keydown', onKey)
})
onUnmounted(() => {
  cancelAnimationFrame(scrollFrame)
  window.removeEventListener('keydown', onKey)
})
</script>

<style scoped>
.comic-reading-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  height: max(340px, calc(100dvh - 195px));
}
.comic-reading-grid.has-text { grid-template-rows: minmax(0, 1fr) minmax(7rem, 28%); }
.comic-stage { overscroll-behavior: contain; }
.comic-dialogue { border-top: 1px solid var(--color-base-300); }
.comic-sheet { min-height: 12rem; }
.comic-sheet:last-child { min-height: 100%; }
.comic-reader-art { max-width: 64rem; margin-inline: auto; }
.comic-original-art :deep(img) { max-height: 70vh; }
@media (min-width: 900px) {
  .comic-reading-grid.has-text {
    grid-template-columns: minmax(0, 1fr) minmax(15rem, 24rem);
    grid-template-rows: minmax(0, 1fr);
  }
  .comic-dialogue { border-top: 0; border-left: 1px solid var(--color-base-300); }
}
</style>
