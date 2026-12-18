<script setup>
import { useLibraryPageSize } from '../composables/useLibraryPageSize.js'
import { computed, nextTick, ref, watch } from 'vue'
import { Star, Upload, Search, ArrowRight, X, Shuffle } from '@lucide/vue'
import LibraryPagination from './LibraryPagination.vue'
import { mediaJson } from '../api/client.js'
import { confirmDialog } from '../composables/appDialog.js'

const props = defineProps({
  articles: Array, allArticles: Array, categories: Array, filters: Array,
  activeFilter: String, activeCategory: String, query: String, sort: String,
  progress: Function, favorite: Function, continueArticle: Object,
  loading: Boolean, error: String
})
const emit = defineEmits(['update:activeFilter', 'update:activeCategory', 'update:query', 'update:sort', 'read', 'random', 'upload', 'categories', 'reload', 'reset', 'favorite', 'entry', 'mark-read'])
const selected = ref([])
const batchCategory = ref('')
const busy = ref(false)
const message = ref('')
const failures = ref([])
const editing = ref(null)
const draft = ref({ title: '', author: '', categoryId: '' })
const infoError = ref('')
const search = ref(null)
const titleInput = ref(null)
let returnFocus = null
const articleList = ref(null)
const page = ref(1)
const pageSize = useLibraryPageSize('articles')
const pageCount = computed(() => Math.max(1, Math.ceil(props.articles.length / pageSize.value)))
const pageArticles = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return props.articles.slice(start, start + pageSize.value)
})
const filterState = () => [props.activeFilter, props.activeCategory, props.query, props.sort]
watch(filterState, () => {
  page.value = 1
})
watch(pageCount, count => { page.value = Math.min(page.value, count) })
watch(pageSize, (size, previous) => {
  page.value = Math.floor((page.value - 1) * previous / size) + 1
}, { flush: 'sync' })
watch([page, pageSize, filterState], () => {
  if (articleList.value) articleList.value.scrollTop = 0
}, { flush: 'post' })

const allSelected = computed(() => pageArticles.value.length > 0 && pageArticles.value.every(a => selected.value.includes(a.path)))
const partialSelected = computed(() => !allSelected.value && pageArticles.value.some(a => selected.value.includes(a.path)))
const heading = computed(() => {
  const category = props.categories.find(c => c.id === props.activeCategory)
  const state = props.filters.find(f => f.value === props.activeFilter)?.label || '全部文章'
  const name = category?.name || (props.activeCategory === '__none__' ? '未分类' : '')
  return name ? `${name}${props.activeFilter === 'all' ? '' : ` · ${state}`}` : state
})
watch(() => props.allArticles.map(a => a.path), paths => { selected.value = selected.value.filter(path => paths.includes(path)) })
watch(() => props.categories, categories => {
  if (batchCategory.value && !categories.some(c => c.id === batchCategory.value)) batchCategory.value = ''
  if (draft.value.categoryId && !categories.some(c => c.id === draft.value.categoryId)) draft.value.categoryId = ''
})
function toggle(path) { selected.value = selected.value.includes(path) ? selected.value.filter(p => p !== path) : [...selected.value, path] }
async function readArticle(article) {
  if (editing.value && !await closeInfo()) return
  emit('read', article)
}
function selectAll() {
  const visible = new Set(pageArticles.value.map(a => a.path))
  selected.value = allSelected.value ? selected.value.filter(p => !visible.has(p)) : [...new Set([...selected.value, ...visible])]
}
async function openInfo(article) {
  if (busy.value) return
  if (editing.value && !await closeInfo()) return
  returnFocus = document.activeElement
  editing.value = article
  draft.value = { title: article.title, author: article.author || '', categoryId: article.categoryId || '' }
  infoError.value = ''
  await nextTick(); titleInput.value?.focus()
}
const dirty = computed(() => editing.value && (draft.value.title !== editing.value.title || draft.value.author !== (editing.value.author || '') || draft.value.categoryId !== (editing.value.categoryId || '')))
async function closeInfo() {
  if (busy.value) return false
  if (dirty.value && !await confirmDialog({ title: '放弃信息修改？', message: '尚未保存的标题、作者和类目修改会丢失。', confirmText: '放弃修改', cancelText: '继续编辑' })) return false
  editing.value = null
  nextTick(() => returnFocus?.isConnected && returnFocus.focus())
  return true
}
async function saveInfo() {
  if (busy.value) return
  if (!draft.value.title.trim()) { infoError.value = '请填写逻辑标题'; return }
  busy.value = true; infoError.value = ''
  try {
    const path = editing.value.path
    const data = await mediaJson('/api/articles/library/entry/' + path.split('/').map(encodeURIComponent).join('/'), { method: 'PUT', body: { ...draft.value, title: draft.value.title.trim(), author: draft.value.author.trim() } })
    if (!data.success) throw new Error('保存失败，请重试')
    emit('entry', path, data.entry)
    editing.value = null; message.value = '文章信息已保存，原文件名保持不变。'
    nextTick(() => returnFocus?.isConnected && returnFocus.focus())
  } catch (error) { infoError.value = error.message }
  finally { busy.value = false }
}
async function moveSelected() {
  if (busy.value || !selected.value.length) return
  busy.value = true; failures.value = []; message.value = ''
  const paths = [...selected.value], failed = []
  let done = 0
  for (const path of paths) {
    try {
      const data = await mediaJson('/api/articles/library/entry/' + path.split('/').map(encodeURIComponent).join('/'), { method: 'PUT', body: { categoryId: batchCategory.value } })
      if (!data.success) throw new Error('保存失败')
      emit('entry', path, data.entry); done++
    } catch (error) { failed.push(path); failures.value.push({ path, message: error.message }) }
    message.value = `已处理 ${done + failed.length}/${paths.length} 篇，成功 ${done} 篇`
  }
  selected.value = failed
  message.value = `已归类 ${done} 篇文章${failed.length ? `，${failed.length} 篇失败。已保留失败项，可重试。` : '。'}`
  busy.value = false
}
function markSelected() {
  emit('mark-read', [...selected.value]); message.value = `已将 ${selected.value.length} 篇文章标为已读。`; selected.value = []
}
defineExpose({ focusSearch: () => search.value?.focus(), openInfo })
</script>

<template>
  <section class="article-library" :aria-busy="loading || busy">
    <header class="library-header"><h1>文章库<span>{{ allArticles.length }}</span></h1><button class="primary upload-button" :disabled="loading || busy" @click="emit('upload')"><Upload :size="16" />上传文章</button></header>
    <div class="library-grid">
      <nav class="library-navigation" aria-label="文章库筛选">
        <button v-for="filter in filters" :key="filter.value" class="filter-button" :class="{ active: activeFilter === filter.value }" :aria-pressed="activeFilter === filter.value" :disabled="busy" @click="emit('update:activeFilter', filter.value); filter.value === 'all' && emit('update:activeCategory', '')"><span>{{ filter.label }}</span><span>{{ filter.count }}</span></button>
        <div class="category-heading"><h2>类目</h2><button class="category-manage-button" :disabled="loading || !!error || busy" @click="emit('categories')">管理</button></div>
        <button v-for="category in categories" :key="category.id" class="filter-button" :class="{ active: activeCategory === category.id }" :aria-pressed="activeCategory === category.id" :disabled="busy" @click="emit('update:activeCategory', category.id)"><span>{{ category.name }}</span><span>{{ allArticles.filter(a => a.categoryId === category.id).length }}</span></button>
        <button class="filter-button" :class="{ active: activeCategory === '__none__' }" :aria-pressed="activeCategory === '__none__'" :disabled="busy" @click="emit('update:activeCategory', '__none__')"><span>未分类</span><span>{{ allArticles.filter(a => !a.categoryId).length }}</span></button>
        <p class="navigation-note">文件位置保持原样，类目帮助整理阅读收藏。</p>
      </nav>
      <main class="library-content">
        <div v-if="continueArticle" class="continue-reading"><div><span>上次读到 {{ Math.round(progress(continueArticle)) }}%</span><h2>{{ continueArticle.title }}</h2></div><button :disabled="busy" @click="readArticle(continueArticle)">继续阅读<ArrowRight :size="16" /></button></div>
        <div class="list-heading">
          <h2>{{ heading }}</h2><span>{{ articles.length }} 篇文章</span>
          <LibraryPagination label="文章" unit="篇" v-model:page="page" v-model:page-size="pageSize" :page-count="pageCount" :disabled="busy || loading" />
        </div>
        <div class="library-controls"><label class="library-search"><Search :size="18" /><input ref="search" type="search" aria-label="搜索文章" placeholder="搜索标题、作者或正文" :value="query" :disabled="busy" @input="emit('update:query', $event.target.value)" /><kbd>Ctrl K</kbd></label><label class="sort-control"><span class="sr-only">文章排序</span><select :value="sort" :disabled="busy" @change="emit('update:sort', $event.target.value)"><option value="recent">最近阅读</option><option value="newest">最新修改</option><option value="title">按标题</option><option value="category">按类目</option><option value="progress">阅读进度</option></select></label></div>
        <div v-if="selected.length" class="batch-toolbar"><span>已选 {{ selected.length }} 篇</span><select v-model="batchCategory" aria-label="批量目标类目" :disabled="busy"><option value="">未分类</option><option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option></select><button :disabled="busy" @click="moveSelected">{{ busy ? '处理中…' : failures.length ? '重试归类' : '移动类目' }}</button><button :disabled="busy" @click="markSelected">标为已读</button><button :disabled="busy" @click="selected = []; failures = []">取消选择</button></div>
        <p v-if="message" class="library-notice" role="status">{{ message }}</p>
        <ul v-if="failures.length" class="batch-errors" role="alert"><li v-for="failure in failures" :key="failure.path">{{ failure.path }}：{{ failure.message }}</li></ul>
        <section ref="articleList" class="article-list" aria-label="文章列表" tabindex="0">
          <div v-if="loading" class="library-loading" role="status"><span>正在加载文章库…</span><div v-for="n in 4" :key="n" class="skeleton-row"></div></div>
          <template v-else>
            <div v-if="articles.length" class="article-table-header"><input type="checkbox" aria-label="选择本页全部文章" :checked="allSelected" :indeterminate="partialSelected" :disabled="busy" @change="selectAll" /><span>标题 / 作者</span><span>类目</span><span>阅读进度</span><span>操作</span></div>
            <div v-for="article in pageArticles" :key="article.path" class="article-card article-row" :class="{ checked: selected.includes(article.path) }">
              <input type="checkbox" :aria-label="`选择${article.title}`" :checked="selected.includes(article.path)" :disabled="busy" @change="toggle(article.path)" />
              <div class="article-row-main"><button class="article-title" :disabled="busy" @click="readArticle(article)"><img v-if="article.imageUrl" :src="article.imageUrl" alt="" loading="lazy" /><span>{{ article.title }}</span></button><p class="article-row-meta">{{ article.author || '未填写作者' }} · {{ article.name }} · {{ article.statsEstimated ? '约 ' : '' }}{{ article.readingMinutes }} 分钟</p><p v-if="article.folder" class="article-source" :title="article.folder">{{ article.folder }}</p><p v-if="article.snippet" class="article-snippet">{{ article.snippet }}</p></div>
              <span class="row-category">{{ article.categoryName || '未分类' }}</span><div class="row-progress"><span>{{ progress(article) >= 95 ? '已读完' : progress(article) ? `${Math.round(progress(article))}%` : '未读' }}</span><progress :value="progress(article)" max="100" :aria-label="`${article.title}阅读进度`"></progress></div>
              <div class="article-row-actions"><button class="row-favorite" :class="{ active: favorite(article) }" :aria-label="`${favorite(article) ? '取消收藏' : '收藏'}${article.title}`" :aria-pressed="favorite(article)" :disabled="busy" @click="emit('favorite', article)"><Star :size="16" :fill="favorite(article) ? 'currentColor' : 'none'" /></button><button :aria-label="`编辑${article.title}的信息`" :disabled="busy" @click="openInfo(article)">编辑信息</button></div>
            </div>
            <div v-if="!articles.length" class="library-empty"><h2>{{ error || (allArticles.length ? '没有符合条件的文章' : '从第一篇文章开始') }}</h2><p>{{ error ? '请检查本地服务后重新加载。' : allArticles.length ? '尝试更换关键词、状态或类目。' : '上传 TXT 或 Markdown，填写作者和类目，建立自己的阅读收藏。' }}</p><button v-if="error" @click="emit('reload')">重新加载</button><button v-else-if="!allArticles.length" class="primary" @click="emit('upload')">上传文章</button><button v-else @click="emit('reset')">清除筛选</button></div>
          </template>
          <footer class="library-list-footer">
            <span>{{ articles.length }} 篇文章</span>
            <LibraryPagination label="文章" unit="篇" v-if="pageCount > 1" v-model:page="page" v-model:page-size="pageSize" :page-count="pageCount" :disabled="busy || loading" />
            <button :disabled="!allArticles.length || busy" @click="emit('random')"><Shuffle :size="16" />随机读一篇</button></footer>
        </section>
      </main>
    </div>
    <aside v-if="editing" class="article-info-panel" aria-labelledby="article-info-title" @keydown.esc.stop="closeInfo">
      <form @submit.prevent="saveInfo"><header><h2 id="article-info-title">编辑文章信息</h2><button type="button" aria-label="关闭信息编辑" :disabled="busy" @click="closeInfo"><X :size="18" /></button></header><label>逻辑标题<input ref="titleInput" v-model="draft.title" maxlength="120" required :disabled="busy" /></label><label>作者<input v-model="draft.author" maxlength="80" :disabled="busy" placeholder="填写作者姓名或笔名" /></label><label>类目<select v-model="draft.categoryId" :disabled="busy"><option value="">未分类</option><option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option></select></label><p class="source-path">原文件：{{ editing.path }}<br />修改展示信息不会移动或重命名原文件。</p><p v-if="infoError" class="info-error" role="alert">{{ infoError }}</p><footer><button type="button" :disabled="busy" @click="closeInfo">取消</button><button class="primary" type="submit" :disabled="busy">{{ busy ? '保存中…' : '保存信息' }}</button></footer></form>
    </aside>
  </section>
</template>

<style scoped>
.article-library { position: relative; height: 100%; min-height: 0; display: flex; flex-direction: column; padding: 0 24px 24px; background: #f7f8fc; color: #202330; font-size: 14px; }
button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 38px; padding: 7px 12px; border: 1px solid #e6e7ed; border-radius: 8px; background: transparent; color: inherit; font: inherit; font-weight: 600; transition: background 160ms ease; }
button:hover:not(:disabled) { background: #f0edff; } button:disabled { opacity: .5; cursor: not-allowed; }
button.primary { color: #ffffff; background: #4f46e5; border-color: #4f46e5; } button.primary:hover:not(:disabled) { background: #4338ca; }
input, select { min-width: 0; max-width: 100%; min-height: 40px; padding: 8px 10px; border: 1px solid #d9dce6; border-radius: 8px; background: #ffffff; color: #202330; font: inherit; }
input::placeholder { color: #73788b; } input[type=checkbox] { width: 16px; height: 16px; min-height: 0; padding: 0; accent-color: #4f46e5; }
:is(button,input,select):focus-visible { outline: 2px solid #6366f1; outline-offset: 3px; }
.library-header { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 22px 0; flex-shrink: 0; }
h1 { display: flex; align-items: center; gap: 10px; margin: 0; font-size: 28px; font-weight: 750; }
h1 span { padding: 2px 8px; border-radius: 6px; background: #eaeaf3; color: #5d6273; font-size: 13px; font-weight: 600; }
.upload-button { min-height: 42px; padding-inline: 16px; } h2 { font-size: 18px; font-weight: 600; }
.library-grid { display: grid; grid-template-columns: 208px minmax(0,1fr); gap: 18px; flex: 1; min-height: 0; }
.library-navigation, .library-content {
  min-width: 0;
  background: white;
  border: 1px solid #e6e7ed;
  border-radius: 14px;
  box-shadow: 0 6px 22px #17193206;
  scrollbar-width: thin;
  scrollbar-color: #c7cad8 transparent;
}
.library-navigation { overflow-y: auto; padding: 16px 12px; }
.category-manage-button, .filter-button.active > span:last-child { color: #4f46e5; }
.filter-button { width: 100%; justify-content: space-between; text-align: left; border-color: transparent; margin-bottom: 4px; font-weight: 500; }
.filter-button > span:first-child { overflow-wrap: anywhere; min-width: 0; } .filter-button > span:last-child { color: #686d7c; flex-shrink: 0; font-variant-numeric: tabular-nums; }
.filter-button.active { background: #efedfc; color: #4338ca; font-weight: 650; }
.category-heading { margin: 26px 0 8px; padding-left: 12px; display: flex; align-items: center; justify-content: space-between; } .category-heading h2 { font-size: 14px; } .category-heading button { border: 0; font-size: 12px; }
.navigation-note { margin: 32px 12px 0; color: #686d7c; font-size: 12px; line-height: 1.8; }
.library-content { display: flex; flex-direction: column; min-height: 0; overflow-y: auto; padding: 24px 28px; }
.library-content > * { flex: none; }
.article-list {
  flex: 1 1 0;
  min-height: 150px;
  overflow-y: auto;
  scroll-padding-top: 44px;
  scrollbar-width: thin;
  scrollbar-color: #c7cad8 transparent;
}
.article-list:focus-visible { outline: 2px solid #8178ed; outline-offset: 2px; }
.continue-reading { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 14px 16px; border-radius: 10px; background: #f5f5ff; }
.continue-reading > div { min-width: 0; } .continue-reading span { color: #686d7c; font-size: 12px; } .continue-reading h2 { margin-top: 4px; overflow-wrap: anywhere; font-size: 16px; }
.continue-reading button { flex-shrink: 0; color: #4338ca; background: white; border-color: #d9d6f2; }
.library-content > .list-heading:first-child { margin-top: 0; }
.list-heading { display: flex; flex-wrap: wrap; align-items: center; scroll-margin-block: 16px; gap: 12px; margin: 24px 0 16px; } .list-heading span { color: #686d7c; font-size: 12px; }
.library-controls { display: flex; gap: 12px; margin-bottom: 20px; }
.library-search { display: flex; flex: 1; min-width: 0; align-items: center; gap: 8px; position: relative; } .library-search svg { position: absolute; left: 12px; color: #686d7c; } .library-search input { width: 100%; background: #f7f8fa; padding-left: 38px; padding-right: 64px; } .library-search kbd { position: absolute; right: 12px; font-size: 11px; color: #686d7c; }
.article-table-header, .article-row { display: grid; grid-template-columns: 20px minmax(0,1fr) 80px 76px 116px; align-items: center; gap: 14px; }
.article-table-header { position: sticky; top: 0; z-index: 1; padding: 10px 8px; background: #f7f8fc; border-radius: 8px 8px 0 0; color: #686d7c; border-bottom: 1px solid #e6e7ed; font-size: 12px; }
.article-row { padding: 18px 8px; border-bottom: 1px solid #e6e7ed; border-radius: 0; background: transparent; box-shadow: none; }.article-row:hover { background: #f8f9fc; }
.article-title:hover:not(:disabled) { color: #4338ca; background: transparent; }
.article-row.checked { background: #f4f3ff; }
.article-row-main { min-width: 0; } .article-title { border: 0; background: transparent; justify-content: flex-start; text-align: left; min-height: 24px; padding: 0; font-size: 15px; } .article-title span { overflow-wrap: anywhere; } .article-title img { width: 32px; height: 40px; border-radius: 3px; object-fit: cover; flex-shrink: 0; }
.article-row-meta, .article-source, .article-snippet { color: #686d7c; font-size: 12px; line-height: 1.7; margin-top: 5px; overflow-wrap: anywhere; } .article-snippet { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.row-category { overflow-wrap: anywhere; font-size: 13px; } .row-progress { font-size: 12px; font-variant-numeric: tabular-nums; } progress { display: block; width: 100%; height: 5px; border-radius: 4px; overflow: hidden; margin-top: 8px; appearance: none; border: 0; background: #e6e7ed; } progress::-webkit-progress-bar { background: #e6e7ed; } progress::-webkit-progress-value { background: #4f46e5; } progress::-moz-progress-bar { background: #4f46e5; }
.article-row-actions { display: flex; align-items: center; gap: 2px; } .article-row-actions button { font-size: 12px; padding: 6px; border: 0; } .row-favorite.active { color: #4f46e5; }
.batch-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 12px 0; } .batch-toolbar span { margin-right: auto; } .batch-toolbar select { max-width: 160px; }
.library-notice { margin: 12px 0; font-size: 13px; } .batch-errors, .info-error { color: #9b3531; font-size: 13px; overflow-wrap: anywhere; }
.library-empty { text-align: center; padding: 64px 12px; } .library-empty p { margin: 10px auto 20px; max-width: 42ch; color: #686d7c; line-height: 1.8; }
.list-heading h2 { overflow-wrap: anywhere; }
.list-heading > nav { margin-left: auto; }
.library-list-footer { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-top: 20px; color: #686d7c; font-size: 12px; }
.library-loading { display: grid; gap: 16px; color: #686d7c; } .skeleton-row { height: 64px; background: #f0f1f6; border-radius: 8px; }
.article-info-panel { position: absolute; z-index: 60; top: 0; right: 0; bottom: 0; width: min(360px,100%); box-shadow: -8px 0 30px #1719320d; padding: 24px; border-left: 1px solid #d9dce6; background: #ffffff; overflow-y: auto; }
.article-info-panel form { display: flex; flex-direction: column; gap: 20px; min-height: 100%; }.article-info-panel header { display: flex; align-items: center; justify-content: space-between; gap: 12px; } .article-info-panel label { display: grid; gap: 8px; font-weight: 600; } .article-info-panel footer { display: flex; justify-content: flex-end; gap: 8px; margin-top: auto; padding-top: 16px; } .source-path { color: #686d7c; font-size: 12px; overflow-wrap: anywhere; line-height: 1.8; }
::selection { background: #e0e7ff; color: #202330; }
@media (max-width: 1150px) { .library-grid { grid-template-columns: 160px minmax(0,1fr); } .library-content { padding: 20px; } .article-table-header,.article-row { grid-template-columns: 20px minmax(0,1fr) 64px 64px 96px; gap: 10px; } }
@media (max-width: 760px) { .article-library { padding: 0 12px 12px; } h1 { font-size: 22px; } .library-header { padding: 14px 0; } .library-grid { grid-template-columns: minmax(0,1fr); grid-template-rows: auto minmax(0,1fr); gap: 12px; } .library-navigation { display: flex; flex-wrap: wrap; gap: 4px; padding: 12px; max-height: 20dvh; overflow-y: auto; }.filter-button { width: auto; gap: 8px; min-width: 0; max-width: 100%; } .category-heading { margin: 0; padding: 0; } .category-heading h2,.navigation-note { display: none; }.library-content { padding: 16px; } .article-row { grid-template-columns: 20px minmax(0,1fr) 96px; }.article-table-header { grid-template-columns: 20px minmax(0,1fr); }.article-table-header span:nth-of-type(n+2) { display:none; }.row-category { grid-column:2; grid-row:auto; font-size:12px; }.row-progress { grid-column:3; grid-row:1; }.article-row-actions { grid-column:3; grid-row:2; flex-wrap:nowrap; justify-content:flex-end; }.library-controls { flex-wrap:wrap; }.library-search { flex-basis:100%; }.continue-reading { align-items:flex-start; }.continue-reading button { font-size:12px; padding:6px; }.library-search kbd { display:none; }.library-search input { padding-right:12px; }.batch-toolbar span { flex-basis:100%; } input,select { font-size:16px; }.article-info-panel { width:min(360px,100%); padding:20px; } }
@media (prefers-reduced-motion: reduce) { button { transition: none; } }
</style>
