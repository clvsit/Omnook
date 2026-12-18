<template>
  <Teleport to="body">
    <dialog ref="dialogEl" class="gs-dialog" aria-label="全局搜索" @cancel.prevent="close" @click.self="close" @keydown.stop="onKeydown">
      <div class="gs-box">
        <Search :size="18" />
        <input
          ref="inputEl"
          v-model="query"
          type="search"
          aria-label="搜索全部内容"
          maxlength="120"
          placeholder="搜索全部内容"
          @keydown.down.prevent="move(1)"
          @keydown.up.prevent="move(-1)"
          @keydown.enter.prevent="!$event.isComposing && openActive()"
          @keydown.esc.prevent="close"
        />
        <button type="button" class="gs-more" aria-label="关闭搜索" @click="close">Esc</button>
      </div>
      <p v-if="error" class="gs-hint" role="alert">{{ error }}</p>
      <p v-else-if="loading" class="gs-hint">正在搜索…</p>
      <p v-else-if="query.trim() && !items.length" class="gs-hint">没有匹配结果</p>
      <p v-else-if="!query.trim()" class="gs-hint">输入后即时搜索视频、文章、RSS、任务等</p>
      <div v-else class="gs-list">
        <button
          v-for="(item, index) in items"
          :key="`${item.type}-${item.id}`"
          type="button"
          class="gs-item"
          :class="{ active: index === active }"
          @mouseenter="active = index"
          @click="openItem(item)"
        >
          <span>{{ item.typeLabel }}</span>
          <strong>{{ item.title }}</strong>
          <small>{{ item.subtitle }}</small>
          <p v-if="item.snippet">{{ item.snippet }}</p>
        </button>
      </div>
      <footer class="gs-footer"><span>↑ ↓ 选择 · Enter 打开 · Esc 关闭</span><span v-if="items.length">显示 {{ items.length }} 条 · 每类最多 8 条</span></footer>
    </dialog>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search } from '@lucide/vue'
import { useLiveSearch } from '../composables/useLiveSearch.js'
import { mediaJson } from '../api/client.js'

const open = defineModel({ type: Boolean, default: false })
const router = useRouter()
const route = useRoute()
const query = ref('')

const active = ref(0)

const inputEl = ref(null)
const dialogEl = ref(null)
const { data, loading, error, runSearch } = useLiveSearch(query,
  (text, signal) => mediaJson(`/api/search?q=${encodeURIComponent(text)}`, { signal }),
  { delay: 180, enabled: open })
const items = computed(() => data.value?.items || [])
watch(items, () => { active.value = 0 })

function close() {
  open.value = false
}

function move(step) {
  if (!items.value.length) return
  active.value = (active.value + step + items.value.length) % items.value.length
  nextTick(() => dialogEl.value?.querySelector('.gs-item.active')?.scrollIntoView({ block: 'nearest' }))
}

function openItem(item) {
  close()
  router.push(item.href)
}

function openActive() {
  if (items.value[active.value]) openItem(items.value[active.value])
}

watch(open, async (value) => {
  if (!value) {
    dialogEl.value?.close()
    return
  }
  await nextTick()
  if (!open.value) return
  dialogEl.value?.showModal()
  inputEl.value?.focus()
  inputEl.value?.select()
  if (query.value.trim()) runSearch()
})

function onKeydown(event) {
  if (event.isComposing) return
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    event.stopImmediatePropagation()
    if (event.repeat) return
    open.value = !open.value
  } else if (open.value) {
    // Keep page-level reader/player shortcuts from handling dialog input.
    event.stopImmediatePropagation()
    if (event.key === 'Escape') {
      event.preventDefault()
      close()
    }
  }
}

// Old search bookmarks now open the dialog, retaining their search terms.
watch(() => route.query.globalSearch, value => {
  if (value !== '1') return
  query.value = typeof route.query.q === 'string' ? route.query.q : ''
  open.value = true
  const { globalSearch, q, ...rest } = route.query
  router.replace({ path: route.path, query: rest, hash: route.hash })
}, { immediate: true })

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  dialogEl.value?.close()
})
</script>

<style scoped>
.gs-dialog { width: min(720px, calc(100% - 32px)); max-height: 85dvh; margin: 10dvh auto 0; padding: 0; border: 0; overflow: auto; border-radius: 16px; background: #fff; box-shadow: 0 24px 80px #0f172a40; }
.gs-dialog::backdrop { background: #0f172a73; backdrop-filter: blur(4px); }
.gs-box { display: flex; align-items: center; gap: 10px; padding: 0 14px; height: 54px; border-bottom: 1px solid #e8ebf0; color: #94a3b8; }
.gs-box input { flex: 1; min-width: 0; border: 0; outline: 0; font-size: 15px; color: #172033; background: transparent; }
.gs-more { border: 0; background: #eef2ff; color: #4338ca; border-radius: 8px; padding: 6px 9px; font-size: 12px; font-weight: 700; cursor: pointer; }
.gs-hint { margin: 0; padding: 18px 16px 20px; color: #6d7585; font-size: 13px; }
.gs-list { max-height: min(52vh, 420px); overflow-y: auto; padding: 8px; }
.gs-item { display: grid; grid-template-columns: 72px 1fr; gap: 2px 10px; width: 100%; border: 0; border-radius: 10px; padding: 9px 10px; background: transparent; text-align: left; cursor: pointer; }
.gs-item.active { background: #eef2ff; }
.gs-item:focus-visible, .gs-more:focus-visible { outline: 2px solid #6366f1; outline-offset: -2px; }
.gs-item p { grid-column: 2; margin: 3px 0 0; color: #64748b; font-size: 12px; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.gs-footer { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; padding: 10px 16px; border-top: 1px solid #e8ebf0; color: #64748b; font-size: 11px; }
.gs-item span { grid-row: 1 / 3; align-self: center; color: #4338ca; font-size: 11px; font-weight: 800; }
.gs-item strong { min-width: 0; overflow-wrap: anywhere; color: #1e293b; font-size: 13px; }
.gs-item small { color: #64748b; font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
