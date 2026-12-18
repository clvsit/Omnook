<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import BooklightDialog from '../components/BooklightDialog.vue'
import { storeToRefs } from 'pinia'
import {
  ArrowRight, BookOpen, CheckSquare, ChevronDown, Clock3, Edit3, FolderPlus, Heart,
  Grid2X2, LibraryBig, List, MoreHorizontal, NotebookPen, Plus, RefreshCw,
  RotateCcw, Search, Trash2, Trophy, X,
} from '@lucide/vue'
import AppHeader from '../components/AppHeader.vue'
import LibraryNav from '../components/LibraryNav.vue'
import BookCover from '../components/BookCover.vue'
import UploadModal from '../components/UploadModal.vue'
import { useAppStore } from '../stores/app'
import { useLibraryStore } from '../stores/library'
import { getReadingRevision } from '../services/library'
import { useReadingSync } from '../utils/useReadingSync'
import { useAchievementsStore } from '../stores/achievements'

defineProps({ theme: String })
const emit = defineEmits(['toggle-theme'])
const appStore = useAppStore()
const library = useLibraryStore()
const achievements = useAchievementsStore()
const { books, total, categories, shelves, loading, error, filters, selected, recentBooks, readingCount } = storeToRefs(library)
const recentBook = computed(() => recentBooks.value[0])
const { libraryLayout: layout } = storeToRefs(appStore)

const uploadOpen = ref(false)
const shelfOpen = ref(false)
const editOpen = ref(false)
const deleteTarget = ref(null)
const reprocessOpen = ref(false)
const reprocessScope = ref('all')
const reprocessPending = ref(false)
const reprocessError = ref('')
const activeBook = ref(null)
const batchShelf = ref('')
const shelfDraft = ref('')
const dialogError = ref('')
const toast = reactive({ visible: false, text: '', type: 'success' })
const { summary: achievementSummary } = storeToRefs(achievements)
let searchTimer

const sortLabels = { recent: '最近阅读', uploaded: '上传时间', progress: '阅读进度', title: '书名' }
const statusLabels = { ready: '可阅读', pending: '等待处理', processing: '处理中', failed: '解析失败' }
const hasFilters = computed(() => filters.value.favorite || filters.value.query || filters.value.category || filters.value.shelf_id || filters.value.status || filters.value.kind || filters.value.reading_status)

const notify = (text, type = 'success') => {
  toast.text = text
  toast.type = type
  toast.visible = true
  setTimeout(() => (toast.visible = false), 2600)
}

const reload = () => Promise.all([library.loadBooks(), library.loadShelves()])
const refreshRecent = () => library.loadRecentBooks().catch(() => {})
const clearFilters = () => Object.assign(filters.value, { query: '', category: '', shelf_id: '', status: '', kind: '', reading_status: '', favorite: false })
const favoriteBusy = ref(new Set())
let revision
useReadingSync(async () => {
  const result = await getReadingRevision()
  if (revision && revision !== result.revision) {
    if (loading.value || favoriteBusy.value.size) return
    await Promise.all([library.loadBooks(true), library.loadRecentBooks()])
    if (error.value) return
  }
  revision = result.revision
}, true)
async function toggleFavorite(book) {
  if (favoriteBusy.value.has(book.id)) return
  favoriteBusy.value.add(book.id)
  try {
    await library.saveBook(book.id, { favorite: !book.favorite })
    if (filters.value.favorite) await library.loadBooks(true)
  } catch (cause) { notify(cause.message, 'error') }
  finally { favoriteBusy.value.delete(book.id) }
}
const setReadingStatus = async (book, reading_status) => {
  try {
    await library.saveBook(book.id, { reading_status })
    await library.loadBooks()
    notify('阅读状态已更新')
  } catch (cause) { notify(cause.message, 'error') }
}
const setSort = (sort) => {
  filters.value.sort = sort
  filters.value.order = sort === 'title' ? 'asc' : 'desc'
}
const openEdit = (book) => {
  activeBook.value = { ...book }
  editOpen.value = true
}
const saveEdit = async () => {
  dialogError.value = ''
  try {
    await library.saveBook(activeBook.value.id, {
      title: activeBook.value.title,
      author: activeBook.value.author || null,
      category: activeBook.value.category,
      description: activeBook.value.description || null,
    })
    editOpen.value = false
    notify('书籍信息已保存')
  } catch (cause) {
    dialogError.value = cause.message
  }
}
const confirmDelete = async () => {
  dialogError.value = ''
  try {
    await library.removeBook(deleteTarget.value.id)
    deleteTarget.value = null
    await refreshRecent()
    notify('书籍及关联数据已删除')
  } catch (cause) {
    dialogError.value = cause.message
  }
}
const retry = async (book) => {
  try {
    await library.retryBook(book.id)
    await refreshRecent()
    notify('EPUB 已重新解析完成')
  } catch (cause) {
    notify(cause.message, 'error')
  }
}
const openReprocess = (scope) => {
  reprocessScope.value = scope
  reprocessError.value = ''
  reprocessOpen.value = true
}
const confirmReprocess = async () => {
  reprocessPending.value = true
  reprocessError.value = ''
  try {
    const ids = reprocessScope.value === 'selected' ? [...selected.value] : null
    const result = await library.reprocessEpubs(ids)
    if (reprocessScope.value === 'selected') library.clearSelected()
    reprocessOpen.value = false
    await refreshRecent()
    const failedItem = result.items?.find((item) => item.status === 'failed')
    notify(failedItem
      ? `已重新解析 ${result.affected} 本，失败 ${result.failed} 本：${failedItem.error}`
      : `已重新解析 ${result.affected} 本 EPUB${result.skipped ? `，跳过 ${result.skipped} 本` : ''}`)
  } catch (cause) {
    reprocessError.value = cause.message
  } finally {
    reprocessPending.value = false
  }
}
const createShelf = async () => {
  if (!shelfDraft.value.trim()) return
  dialogError.value = ''
  try {
    await library.addShelf({ name: shelfDraft.value.trim(), color: 'jade' })
    shelfDraft.value = ''
    notify('书架已创建')
  } catch (cause) {
    dialogError.value = cause.message
  }
}
const removeShelf = async (shelf) => {
  dialogError.value = ''
  try {
    await library.removeShelf(shelf.id)
    notify(`已删除书架“${shelf.name}”`)
  } catch (cause) {
    dialogError.value = cause.message
  }
}
const runBatch = async (action) => {
  try {
    const result = await library.runBatch(action, batchShelf.value || null)
    if (action === 'delete') await refreshRecent()
    notify(`批量操作完成：处理 ${result.affected} 本，跳过 ${result.skipped} 本`)
  } catch (cause) {
    notify(cause.message, 'error')
  }
}
const handleUploadFinished = async (result) => {
  if (result.status === 'ready') notify(result.duplicate ? '内容已在书房中，无需重复导入' : '内容已加入书房')
  await library.loadBooks()
}

watch(filters, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => library.loadBooks(), 280)
}, { deep: true })
watch([editOpen, shelfOpen, deleteTarget], () => { dialogError.value = '' })

onMounted(async () => {
  await Promise.all([
    reload(),
    refreshRecent(),
    achievements.load().catch(() => {}),
  ])
})
onBeforeUnmount(() => clearTimeout(searchTimer))
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <AppHeader
      :theme="theme"
      :search="filters.query"
      @update:search="filters.query = $event"
      @toggle-theme="emit('toggle-theme')"
      @open-upload="uploadOpen = true"
    />

    <LibraryNav />
    <main class="mx-auto max-w-[1440px] px-4 pb-28 pt-6 sm:px-5 lg:px-10 lg:pt-8">
      <div class="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h1 class="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">我的书房</h1>
        <RouterLink v-if="achievementSummary" :to="{ name: 'achievements' }" class="inline-flex items-center gap-2 rounded-full border border-primary/15 bg-primary/7 px-3 py-1.5 text-xs text-base-content/70 transition hover:border-primary/35 hover:text-primary">
          <Trophy :size="16" class="text-primary" />
          <strong>{{ achievementSummary.level }}</strong>
          <span>{{ achievementSummary.unlocked_count }}/{{ achievementSummary.total_count }} 项</span>
          <span class="text-base-content/30">·</span>
          <span>连续 {{ achievementSummary.current_streak }} 天</span>
          <ArrowRight :size="14" />
        </RouterLink>
      </div>

      <section v-if="recentBook" aria-label="最近阅读" class="mb-7 grid gap-3 lg:grid-cols-2">
        <RouterLink :to="{ name: 'reader', params: { id: recentBook.id } }" class="flex min-w-0 items-center gap-3 rounded-2xl border border-primary/25 bg-primary/7 p-4 transition hover:border-primary/50 sm:gap-4">
          <BookCover :book="recentBook" size="xs" class="shrink-0" />
          <div class="min-w-0 flex-1">
            <div class="mb-1 flex items-center gap-2 text-xs font-medium text-primary"><Clock3 :size="13" /> 继续阅读</div>
            <p class="truncate font-serif text-lg font-semibold">{{ recentBook.title }}</p>
            <p v-if="recentBook.current_chapter" class="truncate text-xs text-base-content/65">{{ recentBook.current_chapter }}</p>
            <div class="mt-2 flex items-center gap-2">
              <progress class="progress progress-primary h-1.5 min-w-0 flex-1" aria-label="全书阅读进度" :value="recentBook.progress" max="100"></progress>
              <span class="font-mono text-xs text-base-content/60">{{ Math.round(recentBook.progress) }}%</span>
            </div>
          </div>
          <span class="grid size-9 shrink-0 place-items-center rounded-full bg-primary text-primary-content"><ArrowRight :size="17" /></span>
        </RouterLink>
        <div v-if="recentBooks.length > 1" class="min-w-0 rounded-2xl border border-base-300 bg-base-200/35 px-4 py-3">
          <h2 class="mb-1 text-xs font-medium text-base-content/65">最近读过</h2>
          <RouterLink v-for="book in recentBooks.slice(1)" :key="book.id" :to="{ name: 'reader', params: { id: book.id } }" class="flex min-w-0 items-center gap-3 rounded-lg px-2 py-2 text-sm hover:bg-base-200 hover:text-primary">
            <BookOpen :size="15" class="shrink-0 text-primary" />
            <span class="flex-1 truncate">{{ book.title }}</span>
            <span class="shrink-0 font-mono text-xs text-base-content/60">{{ Math.round(book.progress) }}%</span>
          </RouterLink>
        </div>
      </section>

      <section>
        <div class="mb-3 flex flex-wrap items-end gap-3">
          <div>
            <h2 class="font-serif text-2xl font-semibold">书架</h2>
            <p class="mt-1 text-sm text-base-content/45">{{ total }} 项内容 · {{ readingCount }} 项正在阅读</p>
          </div>
          <div class="flex flex-wrap items-center gap-2 sm:ml-auto">
            <button class="btn btn-ghost btn-sm rounded-full" @click="openReprocess('all')"><RefreshCw :size="15" /> 重新解析 EPUB</button>
            <button class="btn btn-ghost btn-sm rounded-full" @click="shelfOpen = true"><LibraryBig :size="15" /> 管理书架</button>
            <div class="dropdown dropdown-end">
              <button tabindex="0" class="btn btn-ghost btn-sm rounded-full font-normal">{{ sortLabels[filters.sort] }} <ChevronDown :size="15" /></button>
              <ul tabindex="0" class="menu dropdown-content z-20 mt-2 w-36 rounded-2xl border border-base-300 bg-base-100 p-2 shadow-xl">
                <li v-for="(label, key) in sortLabels" :key="key"><button @click="setSort(key)">{{ label }}</button></li>
              </ul>
            </div>
            <div class="join hidden sm:flex">
              <button class="btn btn-sm join-item" :class="layout === 'grid' ? 'btn-active' : 'btn-ghost'" @click="appStore.setLibraryLayout('grid')" aria-label="网格视图"><Grid2X2 :size="15" /></button>
              <button class="btn btn-sm join-item" :class="layout === 'list' ? 'btn-active' : 'btn-ghost'" @click="appStore.setLibraryLayout('list')" aria-label="列表视图"><List :size="16" /></button>
            </div>
          </div>
        </div>

        <label class="input mb-3 w-full rounded-xl bg-base-200/50 md:hidden">
          <Search :size="17" class="text-base-content/60" />
          <input v-model="filters.query" type="search" aria-label="搜索书名或作者" placeholder="搜索书名或作者" />
        </label>

        <div class="mb-6 flex flex-wrap gap-2">
          <button class="btn btn-sm rounded-full" :class="{ 'btn-primary': filters.favorite }" :aria-pressed="filters.favorite" @click="filters.favorite = !filters.favorite">
            <Heart :size="15" :fill="filters.favorite ? 'currentColor' : 'none'" /> 我的收藏
          </button>
          <select v-model="filters.kind" class="select select-sm w-auto rounded-full" aria-label="内容类型"><option value="">书籍与文章</option><option value="book">书籍</option><option value="article">文章</option></select>
          <select v-model="filters.reading_status" class="select select-sm w-auto rounded-full" aria-label="阅读状态"><option value="">全部阅读状态</option><option value="unread">待读收件箱</option><option value="reading">在读</option><option value="read">已读</option></select>
          <select v-model="filters.category" class="select select-sm w-auto rounded-full border-base-300 bg-base-100" aria-label="按分类筛选">
            <option value="">全部分类</option><option v-for="category in categories" :key="category" :value="category">{{ category }}</option>
          </select>
          <select v-model="filters.shelf_id" class="select select-sm w-auto rounded-full border-base-300 bg-base-100" aria-label="按书架筛选">
            <option value="">全部书架</option><option v-for="shelf in shelves" :key="shelf.id" :value="shelf.id">{{ shelf.name }}（{{ shelf.book_count }}）</option>
          </select>
          <select v-model="filters.status" class="select select-sm w-auto rounded-full border-base-300 bg-base-100" aria-label="按状态筛选">
            <option value="">全部状态</option><option v-for="(label, key) in statusLabels" :key="key" :value="key">{{ label }}</option>
          </select>
          <button v-if="hasFilters" class="btn btn-ghost btn-sm rounded-full" @click="clearFilters"><X :size="14" /> 清除筛选</button>
        </div>

        <div v-if="error" class="alert mb-7 rounded-2xl border border-error/20 bg-error/8 text-sm">
          <span>{{ error }}</span><button class="btn btn-sm ml-auto rounded-full" @click="reload"><RefreshCw :size="14" /> 重试</button>
        </div>
        <div v-if="loading && !books.length" class="grid min-h-80 place-items-center rounded-3xl bg-base-200/20">
          <span class="loading loading-ring loading-lg text-primary"></span>
        </div>

        <div v-else-if="books.length" :class="layout === 'grid' ? 'grid grid-cols-2 gap-x-3 gap-y-6 sm:gap-x-6 sm:gap-y-10 lg:grid-cols-3 xl:grid-cols-4' : 'grid gap-3'">
          <article v-for="book in books" :key="book.id" class="book-card group relative" :class="{ 'book-card-list': layout === 'list', 'opacity-60': loading }">
            <label class="absolute left-2 top-2 z-10 grid h-8 w-8 cursor-pointer place-items-center rounded-full bg-base-100/90 shadow-sm backdrop-blur" @click.stop>
              <input type="checkbox" class="checkbox checkbox-primary checkbox-sm" :checked="selected.includes(book.id)" :aria-label="`选择《${book.title}》`" @change="library.toggleSelected(book.id)" />
            </label>
            <button class="btn btn-circle btn-sm absolute right-12 top-2 z-10 border-0 bg-base-100/90 shadow-sm"
              :disabled="favoriteBusy.has(book.id)" :aria-pressed="book.favorite" :aria-label="(book.favorite ? '取消收藏' : '收藏') + book.title" @click.stop="toggleFavorite(book)">
              <Heart :size="16" :class="{ 'text-rose-600': book.favorite }" :fill="book.favorite ? 'currentColor' : 'none'" />
            </button>
            <div class="dropdown dropdown-end absolute right-2 top-2 z-10" @click.stop>
              <button tabindex="0" class="btn btn-circle btn-sm border-0 bg-base-100/90 shadow-sm" :aria-label="`${book.title}操作`"><MoreHorizontal :size="17" /></button>
              <ul tabindex="0" class="menu dropdown-content z-30 mt-2 w-40 rounded-2xl border border-base-300 bg-base-100 p-2 shadow-xl">
                <li><button @click="openEdit(book)"><Edit3 :size="14" /> 编辑信息</button></li>
                <li v-for="(label, value) in { unread: '待读', reading: '在读', read: '已读' }" :key="value"><button :disabled="book.reading_status === value" @click="setReadingStatus(book, value)">标记为{{ label }}</button></li>
                <li v-if="book.format === 'epub'"><button @click="retry(book)"><RotateCcw :size="14" /> 重新解析</button></li>
                <li><button class="text-error" @click="deleteTarget = book"><Trash2 :size="14" /> 删除书籍</button></li>
              </ul>
            </div>
            <RouterLink :to="{ name: 'book', params: { id: book.id } }" class="block"><BookCover :book="book" :size="layout === 'grid' ? 'md' : 'sm'" /></RouterLink>
            <div class="min-w-0 flex-1 pt-1">
              <div class="mb-2 flex flex-wrap items-center gap-2">
                <span class="badge badge-sm border-0 bg-base-200 text-[10px] text-base-content/55">{{ book.category }}</span>
                <span class="text-[10px] uppercase text-base-content/35">{{ book.format }}</span>
                <span class="text-[10px] text-base-content/60">{{ { unread: '待读', reading: '在读', read: '已读' }[book.reading_status] }}</span>
                <span v-if="book.status !== 'ready'" class="badge badge-sm" :class="book.status === 'failed' ? 'badge-error badge-soft' : 'badge-warning badge-soft'">{{ statusLabels[book.status] || book.status }}</span>
              </div>
              <RouterLink :to="{ name: 'book', params: { id: book.id } }"><h3 class="truncate font-serif text-base font-semibold transition hover:text-primary sm:text-xl">{{ book.title }}</h3></RouterLink>
              <p class="mt-1 truncate text-sm text-base-content/48">{{ book.author || '佚名' }}</p>
              <div class="mt-5 flex items-center gap-3"><progress class="progress progress-primary h-1.5 flex-1" :value="book.progress" max="100"></progress><span class="font-mono text-[11px] text-base-content/40">{{ Math.round(book.progress) }}%</span></div>
              <div class="mt-3 flex flex-wrap items-center gap-3 text-xs text-base-content/40">
                <span class="flex items-center gap-1.5"><NotebookPen :size="13" />{{ book.note_count }} 条笔记</span>
                <span v-for="shelf in book.shelves" :key="shelf.id" class="rounded-full bg-primary/8 px-2 py-0.5 text-primary">{{ shelf.name }}</span>
              </div>
            </div>
          </article>
          <button v-if="layout === 'grid'" class="group min-h-48 rounded-[1.6rem] border border-dashed border-base-content/18 bg-base-200/20 p-3 transition hover:border-primary/45 hover:bg-primary/5 sm:min-h-72 sm:p-8" @click="uploadOpen = true">
            <span class="mx-auto mb-4 grid h-13 w-13 place-items-center rounded-full border border-base-300 bg-base-100 transition group-hover:scale-105 group-hover:border-primary/30 group-hover:text-primary"><Plus :size="22" /></span>
            <span class="font-medium">添加一本新书</span><span class="mt-2 block text-xs text-base-content/60">EPUB</span>
          </button>
        </div>

        <div v-else class="grid min-h-80 place-items-center rounded-3xl border border-dashed border-base-300 bg-base-200/20 text-center">
          <div><BookOpen class="mx-auto mb-4 text-base-content/25" :size="36" /><h3 class="font-serif text-xl font-semibold">{{ hasFilters ? '没有找到符合条件的书' : '书房还是空的' }}</h3><p class="mt-2 text-sm text-base-content/45">{{ hasFilters ? '换个关键词或筛选条件试试看' : '上传第一本书，开始你的阅读旅程' }}</p><button v-if="!hasFilters" class="btn btn-primary btn-sm mt-5 rounded-full" @click="uploadOpen = true"><Plus :size="15" /> 上传书籍</button></div>
        </div>
      </section>
    </main>

    <div v-if="selected.length" class="fixed bottom-5 left-1/2 z-40 flex w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2 flex-wrap items-center gap-2 rounded-2xl border border-base-300 bg-base-100/95 p-3 shadow-2xl backdrop-blur">
      <span class="flex items-center gap-2 px-2 text-sm font-medium"><CheckSquare :size="16" class="text-primary" /> 已选 {{ selected.length }} 本</span>
      <select v-model="batchShelf" class="select select-sm ml-auto max-w-40 rounded-full"><option value="">选择书架</option><option v-for="shelf in shelves" :key="shelf.id" :value="shelf.id">{{ shelf.name }}</option></select>
      <button class="btn btn-sm rounded-full" :disabled="!batchShelf" @click="runBatch('add_to_shelf')"><FolderPlus :size="14" /> 加入书架</button>
      <button class="btn btn-sm rounded-full" @click="openReprocess('selected')"><RefreshCw :size="14" /> 重新解析 EPUB</button>
      <button class="btn btn-ghost btn-sm rounded-full text-error" @click="runBatch('delete')"><Trash2 :size="14" /> 删除</button>
      <button class="btn btn-ghost btn-circle btn-sm" @click="library.clearSelected"><X :size="15" /></button>
    </div>

    <BooklightDialog :open="editOpen" @dismiss="editOpen = false" aria-label="编辑书籍信息"><div class="modal-box rounded-3xl border border-base-300"><h3 class="font-serif text-xl font-semibold">编辑书籍信息</h3><div v-if="activeBook" class="mt-6 grid gap-4"><label class="form-control"><span class="label-text mb-1.5 text-xs">书名</span><input v-model="activeBook.title" class="input w-full" /></label><label class="form-control"><span class="label-text mb-1.5 text-xs">作者</span><input v-model="activeBook.author" class="input w-full" /></label><label class="form-control"><span class="label-text mb-1.5 text-xs">分类</span><input v-model="activeBook.category" class="input w-full" list="book-categories" /><datalist id="book-categories"><option v-for="category in categories" :key="category">{{ category }}</option></datalist></label><label class="form-control"><span class="label-text mb-1.5 text-xs">简介</span><textarea v-model="activeBook.description" class="textarea min-h-28 w-full"></textarea></label></div><p v-if="dialogError" role="alert" class="mt-3 text-sm text-error">{{ dialogError }}</p><div class="modal-action"><button class="btn btn-ghost rounded-full" @click="editOpen = false">取消</button><button class="btn btn-primary rounded-full" :disabled="!activeBook?.title?.trim() || !activeBook?.category?.trim()" @click="saveEdit">保存</button></div></div></BooklightDialog>

    <BooklightDialog :open="shelfOpen" @dismiss="shelfOpen = false" aria-label="管理自定义书架"><div class="modal-box rounded-3xl border border-base-300"><h3 class="font-serif text-xl font-semibold">管理自定义书架</h3><form class="mt-5 flex gap-2" @submit.prevent="createShelf"><input v-model="shelfDraft" class="input min-w-0 flex-1" maxlength="120" placeholder="例如：古典文学" /><button class="btn btn-primary rounded-full" :disabled="!shelfDraft.trim()"><Plus :size="15" /> 新建</button></form><div class="mt-5 grid gap-2"><div v-for="shelf in shelves" :key="shelf.id" class="flex items-center rounded-2xl bg-base-200/60 px-4 py-3"><LibraryBig :size="16" class="mr-3 text-primary" /><span>{{ shelf.name }}</span><span class="ml-2 text-xs text-base-content/40">{{ shelf.book_count }} 本</span><button class="btn btn-ghost btn-circle btn-xs ml-auto text-error" :aria-label="`删除${shelf.name}`" @click="removeShelf(shelf)"><Trash2 :size="14" /></button></div><p v-if="!shelves.length" class="py-6 text-center text-sm text-base-content/45">还没有自定义书架</p></div><p v-if="dialogError" role="alert" class="mt-3 text-sm text-error">{{ dialogError }}</p><div class="modal-action"><button class="btn rounded-full" @click="shelfOpen = false">完成</button></div></div></BooklightDialog>

    <BooklightDialog :open="Boolean(deleteTarget)" @dismiss="deleteTarget = null" aria-label="删除书籍"><div class="modal-box max-w-md rounded-3xl border border-error/20"><h3 class="font-serif text-xl font-semibold">删除《{{ deleteTarget?.title }}》？</h3><p class="mt-3 text-sm leading-6 text-base-content/55">正文、阅读进度、笔记、划线和 AI 对话将一起删除，此操作无法撤销。</p><p v-if="dialogError" role="alert" class="mt-3 text-sm text-error">{{ dialogError }}</p><div class="modal-action"><button class="btn btn-ghost rounded-full" @click="deleteTarget = null">取消</button><button class="btn btn-error rounded-full" @click="confirmDelete"><Trash2 :size="15" /> 确认删除</button></div></div></BooklightDialog>

    <BooklightDialog :open="reprocessOpen" :dismissible="!reprocessPending" aria-label="重新解析 EPUB" @dismiss="reprocessOpen = false">
      <div class="modal-box max-w-lg rounded-3xl">
        <h3 class="font-serif text-xl font-semibold">重新解析已有 EPUB？</h3>
        <p class="mt-3 text-sm leading-6 text-base-content/60">{{ reprocessScope === 'selected' ? '将按原始文件重建所选 EPUB 的目录和正文。' : '将按原始文件重建书房中全部 EPUB 的目录和正文。' }}文章不会受影响。手动调整过的章节结构会被覆盖。能对上原文的划线和笔记会保留位置，对不上的会留在读书笔记里，并标为待重新定位。</p>
        <p v-if="reprocessPending" role="status" class="mt-4 text-sm">正在重新解析，请稍候…</p>
        <p v-if="reprocessError" role="alert" class="mt-3 text-sm text-error">{{ reprocessError }}</p>
        <div class="modal-action">
          <button class="btn btn-ghost rounded-full" :disabled="reprocessPending" @click="reprocessOpen = false">取消</button>
          <button class="btn btn-warning rounded-full" :disabled="reprocessPending" @click="confirmReprocess"><RefreshCw :size="15" /> 开始重新解析</button>
        </div>
      </div>
    </BooklightDialog>

    <UploadModal :open="uploadOpen" @close="uploadOpen = false" @finished="handleUploadFinished" />
    <div v-if="toast.visible" class="toast toast-end z-50"><div class="alert rounded-2xl shadow-xl" :class="toast.type === 'error' ? 'alert-error' : 'alert-success'"><BookOpen :size="18" /><span>{{ toast.text }}</span></div></div>
  </div>
</template>
