<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import BooklightDialog from '../components/BooklightDialog.vue'
import { useRoute, useRouter } from 'vue-router'
import {
  AlertTriangle, ArrowLeft, ArrowRight, BarChart3, BookOpen, Clock3, ImagePlus, Heart,
  ListTree, LoaderCircle, MessageCircle, NotebookPen, Pencil, RefreshCw, Save,
  Search, Sparkles, Trash2, Trophy, X,
} from '@lucide/vue'
import BrandMark from '../components/BrandMark.vue'
import BookCover from '../components/BookCover.vue'
import { useReadingSync } from '../utils/useReadingSync'
import BookNotes from '../components/BookNotes.vue'
import ChapterEditorModal from '../components/ChapterEditorModal.vue'
import {
  deleteBook, generateBookSummary, getBook, getChapters,
  getReadingStats, reprocessBook, updateBook, uploadCover,
} from '../services/library'

const route = useRoute()
const router = useRouter()
const remoteBook = ref(null)
const favoriteBusy = ref(false)
let favoriteVersion = 0
async function toggleFavorite() {
  if (!remoteBook.value || favoriteBusy.value) return
  favoriteVersion++
  favoriteBusy.value = true
  try {
    const saved = await updateBook(remoteBook.value.id, { favorite: !remoteBook.value.favorite })
    remoteBook.value.favorite = saved.favorite
  } catch (cause) { error.value = cause.message }
  finally { favoriteBusy.value = false }
}
useReadingSync(async () => {
  if (!remoteBook.value || favoriteBusy.value) return
  const version = favoriteVersion
  const latest = await getBook(remoteBook.value.id)
  if (version !== favoriteVersion || latest.id !== remoteBook.value?.id) return
  for (const field of ['favorite', 'progress', 'current_chapter', 'last_read_at', 'reading_status']) {
    remoteBook.value[field] = latest[field]
  }
})
const loading = ref(true)
const error = ref('')
const notice = ref('')
const toc = ref([])
const tocQuery = ref('')
const editOpen = ref(false)
const chapterEditorOpen = ref(false)
const editSaving = ref(false)
const coverFile = ref(null)
const coverPreview = ref('')
const summaryEditing = ref(false)
const summaryDraft = ref('')
const summaryPending = ref(false)
const readingStats = ref({ total_seconds: 0, days_read: 0, average_daily_seconds: 0, current_streak: 0, trend: [] })
const deleteOpen = ref(false)
const deleteConfirmation = ref('')
const reprocessOpen = ref(false)
const notesRevision = ref(0)
const operationPending = ref(false)
const editForm = ref({ title: '', author: '', category: '', description: '' })

const book = computed(() => remoteBook.value || {
  id: route.params.id, title: '正在载入…', author: '', category: '未分类', format: '',
  description: '', summary: '', progress: 0, current_chapter: '', note_count: 0,
})
const filteredToc = computed(() => {
  const keyword = tocQuery.value.trim().toLocaleLowerCase()
  if (!keyword) return toc.value
  return toc.value.filter((chapter) => chapter.title.toLocaleLowerCase().includes(keyword))
})
const estimatedHours = computed(() => Math.max(0, Math.round(((book.value.total_paragraphs || 0) * (100 - book.value.progress) / 100) / 450)))
const trendMax = computed(() => Math.max(1, ...readingStats.value.trend.map((item) => item.seconds)))
const deleteConfirmed = computed(() => deleteConfirmation.value.trim() === book.value.title)

function formatDuration(seconds) {
  const minutes = Math.round((seconds || 0) / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const remainder = minutes % 60
  return remainder ? `${hours} 小时 ${remainder} 分` : `${hours} 小时`
}

function dayLabel(value) {
  const date = new Date(`${value}T00:00:00`)
  return `${date.getMonth() + 1}/${date.getDate()}`
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [bookResult, chapterResult, statsResult] = await Promise.all([
      getBook(route.params.id),
      getChapters(route.params.id),
      getReadingStats(route.params.id),
    ])
    remoteBook.value = bookResult
    toc.value = chapterResult.items
    summaryDraft.value = bookResult.summary || ''
    readingStats.value = statsResult
  } catch (cause) {
    error.value = cause.message
  } finally {
    loading.value = false
  }
}

function openEdit() {
  editForm.value = {
    title: book.value.title || '',
    author: book.value.author || '',
    category: book.value.category || '未分类',
    description: book.value.description || '',
  }
  coverFile.value = null
  if (coverPreview.value) URL.revokeObjectURL(coverPreview.value)
  coverPreview.value = ''
  editOpen.value = true
}

function chooseCover(event) {
  const file = event.target.files?.[0]
  if (!file) return
  if (coverPreview.value) URL.revokeObjectURL(coverPreview.value)
  coverFile.value = file
  coverPreview.value = URL.createObjectURL(file)
}

async function saveBookInfo() {
  if (!editForm.value.title.trim() || !editForm.value.category.trim()) return
  editSaving.value = true
  error.value = ''
  try {
    let result = await updateBook(book.value.id, {
      title: editForm.value.title.trim(),
      author: editForm.value.author.trim() || null,
      category: editForm.value.category.trim(),
      description: editForm.value.description.trim() || null,
    })
    if (coverFile.value) {
      result = await uploadCover(book.value.id, coverFile.value)
      if (result.cover_path) result.cover_path = `${result.cover_path}?v=${Date.now()}`
    }
    remoteBook.value = result
    editOpen.value = false
    notice.value = '书籍信息已保存'
  } catch (cause) {
    error.value = cause.message
  } finally {
    editSaving.value = false
  }
}

async function createSummary() {
  summaryPending.value = true
  error.value = ''
  try {
    const result = await generateBookSummary(book.value.id)
    summaryDraft.value = result.summary
    remoteBook.value = { ...remoteBook.value, summary: result.summary }
    summaryEditing.value = true
    notice.value = '已生成本地摘要，你可以继续修改后保存'
  } catch (cause) {
    error.value = cause.message
  } finally {
    summaryPending.value = false
  }
}

async function saveSummary() {
  summaryPending.value = true
  error.value = ''
  try {
    remoteBook.value = await updateBook(book.value.id, { summary: summaryDraft.value.trim() || null })
    summaryEditing.value = false
    notice.value = '全书摘要已保存'
  } catch (cause) {
    error.value = cause.message
  } finally {
    summaryPending.value = false
  }
}

function updateChapters(chapters) {
  toc.value = chapters
  remoteBook.value = { ...remoteBook.value, total_chapters: chapters.length }
}

async function removeBook() {
  if (!deleteConfirmed.value) return
  operationPending.value = true
  error.value = ''
  try {
    await deleteBook(book.value.id)
    await router.replace({ name: 'library' })
  } catch (cause) {
    error.value = cause.message
    deleteOpen.value = false
  } finally {
    operationPending.value = false
  }
}

async function startReprocess() {
  operationPending.value = true
  error.value = ''
  try {
    remoteBook.value = await reprocessBook(book.value.id)
    notesRevision.value += 1
    reprocessOpen.value = false
    await load()
    if (!error.value) notice.value = '重新解析完成，目录和正文已更新'
  } catch (cause) {
    error.value = cause.message
  } finally {
    operationPending.value = false
  }
}

onMounted(load)
watch([editOpen, reprocessOpen], ([editing, reprocessing]) => {
  if (editing || reprocessing) error.value = ''
})
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <header class="border-b border-base-300">
      <div class="mx-auto flex h-18 max-w-[1320px] items-center px-5 lg:px-10">
        <BrandMark />
        <RouterLink :to="{ name: 'library' }" class="btn btn-ghost btn-sm ml-auto rounded-full"><ArrowLeft :size="16" /> 返回书房</RouterLink>
      </div>
    </header>

    <main class="mx-auto max-w-[1200px] px-5 pb-24 pt-10 lg:px-10 lg:pt-18">
      <div v-if="error" class="alert alert-error mb-8 rounded-2xl"><span>{{ error }}</span><button class="btn btn-ghost btn-xs ml-auto" @click="error = ''"><X :size="15" /></button></div>
      <div v-if="notice" class="alert alert-success mb-8 rounded-2xl"><span>{{ notice }}</span><button class="btn btn-ghost btn-xs ml-auto" @click="notice = ''"><X :size="15" /></button></div>

      <section class="grid gap-10 md:grid-cols-[230px_1fr] lg:gap-16">
        <BookCover :book="book" size="lg" />
        <div class="flex flex-col justify-center">
          <div class="flex items-center gap-2">
            <span class="badge border-0 bg-primary/10 text-primary">{{ book.category }}</span>
            <span class="text-xs uppercase text-base-content/40">{{ book.format }}</span>
            <span v-if="book.status !== 'ready'" class="badge badge-warning badge-sm">{{ book.status === 'failed' ? '解析失败' : '解析中' }}</span>
          </div>
          <h1 class="mt-5 font-serif text-4xl font-semibold sm:text-5xl">{{ book.title }}</h1>
          <button class="btn btn-sm mt-3 rounded-full" :aria-pressed="!!book.favorite" :disabled="favoriteBusy || !remoteBook" @click="toggleFavorite">
            <Heart :size="16" :fill="book.favorite ? 'currentColor' : 'none'" /> {{ book.favorite ? '已收藏' : '收藏' }}
          </button>
          <p class="mt-2 font-serif text-lg text-base-content/50">{{ book.author || '作者未填写' }}</p>
          <div class="mt-3 flex flex-wrap items-center gap-3 text-sm text-base-content/65">
            <span>{{ book.kind === 'article' ? '文章' : '书籍' }} · {{ { unread: '待读', reading: '在读', read: '已读' }[book.reading_status] }}</span>
            <span v-if="book.created_at">导入于 {{ new Date(book.created_at).toLocaleDateString() }}</span>
            <a v-if="book.source_url" :href="book.source_url" target="_blank" rel="noopener noreferrer" class="text-primary underline">查看原始来源</a>
          </div>
          <p class="mt-7 max-w-2xl text-sm leading-7 text-base-content/58">{{ book.description || '暂时没有书籍简介。' }}</p>
          <div class="mt-8 max-w-xl">
            <div class="mb-2 flex justify-between text-xs text-base-content/45"><span>{{ book.current_chapter || (loading ? '正在载入…' : '尚未开始') }}</span><span>{{ Math.round(book.progress) }}%</span></div>
            <progress class="progress progress-primary h-2 w-full" :value="book.progress" max="100"></progress>
          </div>
          <div class="mt-8 flex flex-wrap gap-3">
            <RouterLink :to="{ name: 'reader', params: { id: book.id } }" class="btn btn-primary rounded-full px-7" :class="{ 'btn-disabled': book.status !== 'ready' }">{{ book.progress ? '继续阅读' : '开始阅读' }} <ArrowRight :size="17" /></RouterLink>
            <RouterLink :to="{ name: 'reader', params: { id: book.id }, query: { ai: '1' } }" class="btn rounded-full border-base-300 bg-base-100"><Sparkles :size="17" /> 问这本书</RouterLink>
            <button class="btn btn-outline rounded-full" @click="openEdit"><Pencil :size="16" /> 编辑书籍信息</button>
          </div>
        </div>
      </section>

      <section class="mt-18 grid gap-8 lg:grid-cols-[1fr_340px]">
        <div>
          <div class="mb-5 flex flex-wrap items-center gap-3">
            <h2 class="mr-auto font-serif text-2xl font-semibold">目录</h2>
            <label class="input input-sm w-48 rounded-full bg-base-200/60"><Search :size="14" /><input v-model="tocQuery" placeholder="搜索章节标题" /></label>
            <button class="btn btn-outline btn-sm rounded-full" @click="chapterEditorOpen = true"><ListTree :size="15" /> 调整目录</button>
          </div>
          <p v-if="tocQuery" class="mb-3 text-xs text-base-content/45">找到 {{ filteredToc.length }} 个章节</p>
          <div class="divide-y divide-base-300 border-y border-base-300">
            <RouterLink v-for="chapter in filteredToc" :key="chapter.id" :to="{ name: 'reader', params: { id: book.id }, query: { chapter: chapter.id } }" class="group flex items-center gap-5 py-5">
              <span class="w-7 font-mono text-xs text-base-content/30">{{ String(chapter.order_index + 1).padStart(2, '0') }}</span>
              <span class="font-serif text-lg transition group-hover:text-primary">{{ chapter.title }}</span>
              <ArrowRight class="ml-auto -translate-x-1 opacity-0 transition group-hover:translate-x-0 group-hover:opacity-70" :size="17" />
            </RouterLink>
            <p v-if="!loading && !filteredToc.length" class="py-8 text-center text-sm text-base-content/45">{{ tocQuery ? '没有匹配的章节' : '暂无可阅读章节' }}</p>
          </div>
        </div>

        <aside class="rounded-[1.6rem] bg-base-200/45 p-6">
          <h2 class="font-serif text-xl font-semibold">阅读档案</h2>
          <div class="mt-6 grid grid-cols-2 gap-3">
            <div class="rounded-2xl bg-base-100 p-4"><NotebookPen :size="18" class="mb-5 text-primary" /><strong class="block text-2xl">{{ book.note_count || 0 }}</strong><span class="text-xs text-base-content/45">条笔记</span></div>
            <div class="rounded-2xl bg-base-100 p-4"><MessageCircle :size="18" class="mb-5 text-primary" /><strong class="block text-2xl">{{ book.question_count || 0 }}</strong><span class="text-xs text-base-content/45">次问答</span></div>
          </div>
          <div class="mt-5 flex items-center gap-3 border-t border-base-300 pt-5 text-sm text-base-content/50"><Clock3 :size="16" /><span>{{ book.last_read_at ? `最近阅读于 ${new Date(book.last_read_at).toLocaleDateString()}` : '暂无阅读记录' }}</span></div>
          <div class="mt-3 flex items-center gap-3 text-sm text-base-content/50"><BookOpen :size="16" /><span>{{ estimatedHours ? `预计还需 ${estimatedHours} 小时读完` : book.progress >= 99 ? '已读完' : '不足 1 小时可读完' }}</span></div>
          <RouterLink :to="{ name: 'achievements' }" class="mt-4 flex items-center gap-3 rounded-xl bg-primary/7 px-3 py-2.5 text-sm text-primary transition hover:bg-primary/12"><Trophy :size="16" /><span>查看这本书积累的微光</span><ArrowRight :size="14" class="ml-auto" /></RouterLink>
          <div class="mt-6 border-t border-base-300 pt-5">
            <div class="flex items-center gap-2"><BarChart3 :size="16" class="text-primary" /><span class="text-sm font-medium">阅读趋势</span><span class="ml-auto text-xs text-base-content/40">近 14 天</span></div>
            <div class="mt-4 flex h-20 items-end gap-1" aria-label="近 14 天阅读时长趋势">
              <div v-for="item in readingStats.trend" :key="item.day" class="group relative flex h-full min-w-0 flex-1 items-end">
                <div class="w-full rounded-t-sm bg-primary/65 transition group-hover:bg-primary" :style="{ height: item.seconds ? `${Math.max(8, item.seconds / trendMax * 100)}%` : '2px' }"></div>
                <span class="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded bg-neutral px-2 py-1 text-[10px] text-neutral-content group-hover:block">{{ dayLabel(item.day) }} · {{ formatDuration(item.seconds) }}</span>
              </div>
            </div>
            <div class="mt-4 grid grid-cols-3 gap-2 text-center"><div><strong class="block text-sm">{{ formatDuration(readingStats.total_seconds) }}</strong><span class="text-[10px] text-base-content/40">累计阅读</span></div><div><strong class="block text-sm">{{ readingStats.days_read }}</strong><span class="text-[10px] text-base-content/40">阅读天数</span></div><div><strong class="block text-sm">{{ readingStats.current_streak }}</strong><span class="text-[10px] text-base-content/40">连续天数</span></div></div>
          </div>
        </aside>
      </section>

      <section class="mt-14 rounded-[1.8rem] border border-base-300 p-6 sm:p-8">
        <div class="flex flex-wrap items-start gap-3">
          <div class="mr-auto">
            <h2 class="font-serif text-2xl font-semibold">全书摘要</h2>
            <p class="mt-1 text-xs text-base-content/45">摘要在本机从正文中提取，不会上传书籍内容；生成后可自行修订。</p>
          </div>
          <button class="btn btn-outline btn-sm rounded-full" :disabled="summaryPending" @click="createSummary">
            <LoaderCircle v-if="summaryPending" :size="15" class="animate-spin" /><Sparkles v-else :size="15" />
            {{ book.summary ? '重新生成' : '生成摘要' }}
          </button>
          <button v-if="book.summary && !summaryEditing" class="btn btn-ghost btn-sm rounded-full" @click="summaryDraft = book.summary; summaryEditing = true"><Pencil :size="15" /> 修改</button>
        </div>
        <div v-if="summaryEditing" class="mt-6">
          <textarea v-model="summaryDraft" class="textarea min-h-56 w-full resize-y leading-7" maxlength="20000" placeholder="写下这本书的内容概览…"></textarea>
          <div class="mt-3 flex justify-end gap-2">
            <button class="btn btn-ghost btn-sm" @click="summaryEditing = false; summaryDraft = book.summary || ''">取消</button>
            <button class="btn btn-primary btn-sm" :disabled="summaryPending" @click="saveSummary"><Save :size="15" /> 保存摘要</button>
          </div>
        </div>
        <div v-else-if="book.summary" class="mt-6 whitespace-pre-line text-sm leading-8 text-base-content/70">{{ book.summary }}</div>
        <div v-else class="mt-6 rounded-2xl bg-base-200/55 p-8 text-center text-sm text-base-content/45">尚未生成摘要。点击“生成摘要”后，可预览并编辑结果。</div>
      </section>

      <BookNotes :key="notesRevision" :book-id="book.id" :book-title="book.title" @count="remoteBook && (remoteBook.note_count = $event)" />

      <section class="mt-14 flex flex-wrap items-center gap-4 rounded-[1.8rem] border border-base-300 p-6 sm:p-8">
        <div class="mr-auto"><h2 class="font-serif text-xl font-semibold">书籍管理</h2><p class="mt-1 text-xs text-base-content/45">重新读取原始 EPUB，或从本机彻底移除这本书及其关联数据。</p></div>
        <button class="btn btn-outline rounded-full" :disabled="book.format !== 'epub' || ['pending', 'processing'].includes(book.status)" @click="reprocessOpen = true"><RefreshCw :size="16" /> 重新解析</button>
        <button class="btn btn-outline rounded-full text-error" @click="deleteConfirmation = ''; deleteOpen = true"><Trash2 :size="16" /> 删除书籍</button>
      </section>
    </main>

    <BooklightDialog :open="editOpen" :dismissible="!editSaving" aria-label="编辑书籍信息" @dismiss="editOpen = false">
      <div class="modal-box max-w-2xl">
        <div class="flex items-center">
          <div><h2 class="font-serif text-2xl font-semibold">编辑书籍信息</h2><p class="mt-1 text-xs text-base-content/45">修正 EPUB 自动识别的元数据和封面。</p></div>
          <button class="btn btn-ghost btn-circle ml-auto" aria-label="关闭书籍信息编辑" :disabled="editSaving" @click="editOpen = false"><X :size="20" /></button>
        </div>
        <div class="mt-7 grid gap-6 sm:grid-cols-[150px_1fr]">
          <div>
            <div class="book-cover book-cover-md cover-jade relative overflow-hidden">
              <img v-if="coverPreview || book.cover_path" :src="coverPreview || book.cover_path" class="absolute inset-0 h-full w-full object-cover" alt="封面预览" />
            </div>
            <label class="btn btn-outline btn-sm mt-3 w-full rounded-full"><ImagePlus :size="15" /> 更换封面<input class="hidden" type="file" accept="image/jpeg,image/png,image/webp" @change="chooseCover" /></label>
            <p class="mt-2 text-center text-[0.65rem] text-base-content/40">JPG / PNG / WebP，最大 5 MB</p>
          </div>
          <div class="space-y-4">
            <label class="form-control"><span class="label-text mb-1.5 text-xs">书名</span><input v-model="editForm.title" class="input w-full" maxlength="300" /></label>
            <label class="form-control"><span class="label-text mb-1.5 text-xs">作者</span><input v-model="editForm.author" class="input w-full" maxlength="300" placeholder="作者未知时可留空" /></label>
            <label class="form-control"><span class="label-text mb-1.5 text-xs">分类</span><input v-model="editForm.category" class="input w-full" maxlength="120" /></label>
            <label class="form-control"><span class="label-text mb-1.5 text-xs">简介</span><textarea v-model="editForm.description" class="textarea min-h-28 w-full" /></label>
          </div>
        </div>
        <p v-if="error" role="alert" class="mt-3 text-sm text-error">{{ error }}</p>
        <div class="modal-action">
          <button class="btn btn-ghost" :disabled="editSaving" @click="editOpen = false">取消</button>
          <button class="btn btn-primary" :disabled="editSaving || !editForm.title.trim() || !editForm.category.trim()" @click="saveBookInfo"><LoaderCircle v-if="editSaving" :size="16" class="animate-spin" /><Save v-else :size="16" /> 保存修改</button>
        </div>
      </div>
    </BooklightDialog>

    <BooklightDialog :open="reprocessOpen" :dismissible="!operationPending" @dismiss="reprocessOpen = false" aria-label="重新解析书籍"><div class="modal-box max-w-lg rounded-3xl"><div class="flex items-start gap-4"><div class="grid size-11 shrink-0 place-items-center rounded-full bg-warning/15 text-warning"><AlertTriangle :size="21" /></div><div><h2 class="font-serif text-2xl font-semibold">重新解析这本书？</h2><p class="mt-3 text-sm leading-6 text-base-content/60">系统会重建目录和正文，手动调整的章节结构会被覆盖。能匹配到原文的划线和笔记会保留定位，其余批注会保留在读书笔记中，并标记为待重新定位。</p></div></div><p v-if="error" role="alert" class="mt-3 text-sm text-error">{{ error }}</p><div class="modal-action"><button class="btn btn-ghost" :disabled="operationPending" @click="reprocessOpen = false">取消</button><button class="btn btn-warning" :disabled="operationPending" @click="startReprocess"><LoaderCircle v-if="operationPending" :size="16" class="animate-spin" /><RefreshCw v-else :size="16" /> 确认重新解析</button></div></div></BooklightDialog>

    <BooklightDialog :open="deleteOpen" @dismiss="deleteOpen = false" aria-label="删除书籍"><div class="modal-box max-w-lg rounded-3xl"><div class="flex items-start gap-4"><div class="grid size-11 shrink-0 place-items-center rounded-full bg-error/12 text-error"><Trash2 :size="21" /></div><div class="min-w-0"><h2 class="font-serif text-2xl font-semibold">永久删除书籍？</h2><p class="mt-3 text-sm leading-6 text-base-content/60">将删除原始文件、解析正文、阅读记录、划线、笔记与 AI 对话。此操作无法恢复。</p></div></div><label class="mt-6 block"><span class="mb-2 block text-xs text-base-content/50">输入书名“{{ book.title }}”以确认</span><input v-model="deleteConfirmation" class="input w-full" autocomplete="off" /></label><div class="modal-action"><button class="btn btn-ghost" @click="deleteOpen = false">取消</button><button class="btn btn-error" :disabled="operationPending || !deleteConfirmed" @click="removeBook"><LoaderCircle v-if="operationPending" :size="16" class="animate-spin" /><Trash2 v-else :size="16" /> 永久删除</button></div></div></BooklightDialog>

    <ChapterEditorModal :open="chapterEditorOpen" :book-id="book.id" :chapters="toc" @close="chapterEditorOpen = false" @saved="updateChapters" />
  </div>
</template>
