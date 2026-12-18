<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppHeader from '../components/AppHeader.vue'
import LibraryNav from '../components/LibraryNav.vue'
import UploadModal from '../components/UploadModal.vue'
import { apiRequest } from '../services/api'

defineProps({ theme: String })
defineEmits(['toggle-theme'])
const tab = ref('search'), source = ref('wikisource'), query = ref(''), page = ref(1)
const items = ref([]), hasNext = ref(false), feeds = ref([]), feedId = ref(''), feedUrl = ref('')
const error = ref(''), notice = ref(''), loading = ref(false), refreshing = ref(false)
const importUrl = ref(''), importOpen = ref(false)
let version = 0
const safeUrl = value => { try { return ['http:', 'https:'].includes(new URL(value).protocol) } catch { return false } }
async function load() {
  const current = ++version
  loading.value = true; error.value = ''; items.value = []
  try {
    if (tab.value === 'search') {
      if (!query.value.trim()) { hasNext.value = false; return }
      const params = new URLSearchParams({ query: query.value.trim(), source: source.value, page: String(page.value) })
      const result = await apiRequest(`/api/v1/sources/search?${params}`, { timeout: 60000 })
      if (current !== version) return
      items.value = result.items; hasNext.value = result.has_next
    } else {
      const params = new URLSearchParams({ page: String(page.value), pageSize: '30', includeContent: 'false' })
      if (feedId.value) params.set('feedId', feedId.value)
      const result = await apiRequest(`/api/rss/items?${params}`)
      if (current !== version) return
      items.value = (result.items || []).map(item => ({ ...item, url: item.link, author: item.feedName || '' }))
      hasNext.value = page.value * 30 < result.total
    }
  } catch (cause) { if (current === version) error.value = cause.message }
  finally { if (current === version) loading.value = false }
}
function search() { page.value = 1; load() }
function choose(item) { importUrl.value = item.url; importOpen.value = true }
async function loadFeeds() { feeds.value = (await apiRequest('/api/rss/feeds')).feeds || [] }
async function addFeed() {
  if (refreshing.value) return
  refreshing.value = true; error.value = ''
  try {
    const result = await apiRequest('/api/rss/feeds', { method: 'POST', body: JSON.stringify({ url: feedUrl.value }), timeout: 90000 })
    feedUrl.value = ''; await loadFeeds(); feedId.value = result.feed.id
    notice.value = result.refresh?.success === false
      ? `订阅已添加，但首次更新失败：${result.refresh.error || '请稍后重试'}`
      : '订阅已添加，可在“信息聚合”中管理。'
  } catch (cause) { error.value = cause.message }
  finally { refreshing.value = false }
}
async function refreshFeed() {
  if (!feedId.value || refreshing.value) return
  refreshing.value = true; error.value = ''
  try {
    const result = await apiRequest(`/api/rss/feeds/${encodeURIComponent(feedId.value)}/refresh`, { method: 'POST', timeout: 90000 })
    if (result.success === false || result.error) throw new Error(result.error || '订阅更新失败')
    await load()
  } catch (cause) { error.value = cause.message }
  finally { refreshing.value = false }
}
watch([tab, source, feedId], () => { page.value = 1; load() })
onMounted(async () => { try { await loadFeeds() } catch (cause) { error.value = cause.message } })
onBeforeUnmount(() => { version++ })
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <AppHeader :theme="theme" :show-upload="false" @toggle-theme="$emit('toggle-theme')" /><LibraryNav />
    <main class="mx-auto max-w-5xl px-4 py-8">
      <h1 class="font-serif text-3xl font-semibold">在线来源</h1>
      <p class="mt-2 text-sm text-base-content/60">找到值得读的内容，预览后加入自己的书房。</p>
      <div class="my-6 flex gap-2"><button class="btn rounded-full" :class="tab === 'search' ? 'btn-primary' : 'btn-ghost'" @click="tab = 'search'">公开书源</button><button class="btn rounded-full" :class="tab === 'rss' ? 'btn-primary' : 'btn-ghost'" @click="tab = 'rss'">RSS 订阅</button></div>
      <template v-if="tab === 'search'">
        <form class="flex flex-wrap gap-3" @submit.prevent="search"><select v-model="source" class="select w-auto" aria-label="书源"><option value="wikisource">中文维基文库</option><option value="gutenberg">Project Gutenberg（Gutendex）</option></select><input v-model="query" class="input min-w-40 flex-1" maxlength="200" aria-label="搜索公开内容" placeholder="书名、篇名或作者" /><button class="btn" :disabled="loading || !query.trim()">搜索</button></form>
        <p class="mt-3 text-xs leading-6 text-base-content/60">{{ source === 'wikisource' ? '维基文库按单页导入，整部作品请逐篇选择；目录页不等于全文。' : '通过 Gutendex 查找 EPUB 下载地址，来源网站的可用性可能变化。' }}</p>
      </template>
      <template v-else>
        <div class="flex flex-wrap gap-3"><select v-model="feedId" class="select max-w-sm" aria-label="选择订阅"><option value="">全部订阅</option><option v-for="feed in feeds" :key="feed.id" :value="feed.id">{{ feed.name || feed.url }}</option></select><button class="btn" :disabled="refreshing || !feedId" @click="refreshFeed">{{ refreshing ? '正在更新…' : '更新当前订阅' }}</button><RouterLink :to="{ name: 'rss' }" class="btn btn-ghost">管理订阅</RouterLink></div>
        <form class="mt-4 flex gap-2" @submit.prevent="addFeed"><input v-model="feedUrl" class="input min-w-0 flex-1" type="url" aria-label="订阅地址" placeholder="RSS 或 Atom 订阅地址" required /><button class="btn" :disabled="refreshing || !feedUrl.trim()">添加订阅</button></form>
        <p class="mt-3 text-xs leading-6 text-base-content/60">使用“信息聚合”中的同一份订阅。导入时会提取原文链接，订阅摘要不会当作全文保存。</p>
      </template>
      <p v-if="error" role="alert" class="mt-5 text-error">{{ error }}</p><p v-if="notice" role="status" class="mt-5 text-primary">{{ notice }}</p>
      <p v-if="loading" role="status" class="mt-8">正在获取内容…</p>
      <div class="mt-6 grid gap-3">
        <article v-for="item in items" :key="item.id" class="flex flex-wrap items-center gap-4 rounded-2xl border border-base-300 p-5"><div class="min-w-0 flex-1"><h2 class="break-words font-serif text-lg">{{ item.title }}</h2><p class="mt-1 text-xs text-base-content/60">{{ item.author }}</p><a v-if="safeUrl(item.url)" :href="item.url" target="_blank" rel="noopener noreferrer" class="mt-2 inline-block text-xs text-primary">查看来源</a></div><button class="btn btn-sm rounded-full" :disabled="!safeUrl(item.url)" @click="choose(item)">预览并导入</button></article>
        <p v-if="!loading && !items.length" class="rounded-2xl bg-base-200 p-8 text-center text-sm text-base-content/60">{{ tab === 'search' && !query.trim() ? '输入书名、篇名或作者开始搜索。' : '暂无匹配内容。' }}</p>
      </div>
      <div class="mt-6 flex justify-center gap-4"><button class="btn btn-sm" :disabled="page <= 1 || loading" @click="page--; load()">上一页</button><span class="self-center text-sm">第 {{ page }} 页</span><button class="btn btn-sm" :disabled="!hasNext || loading" @click="page++; load()">下一页</button></div>
    </main>
    <UploadModal :open="importOpen" :initial-url="importUrl" @close="importOpen = false" @finished="notice = $event.duplicate ? '书房已有这项内容。' : '已加入书房的待读列表。'" />
  </div>
</template>
