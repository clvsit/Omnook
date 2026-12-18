<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import BooklightDialog from '../components/BooklightDialog.vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, ChevronLeft, ChevronRight, Eye, List, Heart,
  LoaderCircle, Moon, NotebookPen, Pause,
  Play, Save, Search, Settings2, Sparkles, Sun, Trash2, Volume2, X,
} from '@lucide/vue'
import BrandMark from '../components/BrandMark.vue'
import AiReadingPanel from '../components/AiReadingPanel.vue'
import ChapterNotePanel from '../components/ChapterNotePanel.vue'
import { createHighlight, createNote, deleteHighlight, updateHighlight, updateNote } from '../services/notes'
import { getChapterContent, getReaderManifest, getReadingState, saveReadingState, searchBookContent } from '../services/reader'
import { updateBook } from '../services/library'
import { useReadingSync } from '../utils/useReadingSync'
import { createLatestRequest } from '../../composables/latestRequest'
import { highlightColors, paragraphSegments, selectionToolbarPosition, selectionWithinParagraph, textRangeAtOffset } from '../utils/annotations'
import { defaultReaderSettings, groupSearchResults, highlightExcerpt, isTypingTarget, resolveReadingStart } from '../utils/reader'
import { collectReaderPages, columnAt, measureReaderPages, pageForReadingPosition } from '../utils/readerPagination'
import { renderMarkdown } from '../utils/markdown'

defineProps({ theme: String })
const emit = defineEmits(['toggle-theme'])
const route = useRoute()
const router = useRouter()
const bookId = computed(() => String(route.params.id))
const scrollContainer = ref(null)
const readingViewport = ref(null)
const manifest = ref(null)
const chapter = ref(null)
const loading = ref(true)
const chapterLoading = ref(false)
const error = ref('')
const activePanel = ref('')
const openedPanels = reactive({ notes: false, ai: false })
const drawerTarget = ref(null)
const wideScreen = window.matchMedia('(min-width: 1280px)')
const dockPanel = ref(wideScreen.matches)
const panelLabels = { toc: '目录', notes: '章节笔记', ai: 'AI 阅读助手' }
const focusMode = ref(false)
const searchOpen = ref(false)
const searchQuery = ref('')
const searchResults = ref([])
const searchLoading = ref(false)
const searchError = ref('')
const moreSearchResults = ref(false)
const searchHit = ref('')
const searchRequest = createLatestRequest()
const selectionTool = ref(false)
const selectionToolbar = ref(null)
const selectionPosition = ref(null)
const selectionData = ref(null)
const aiSelection = ref(null)
const annotationPending = ref(false)
const activeHighlight = ref(null)
const noteOpen = ref(false)
const noteDraft = reactive({ id: '', title: '', content: '', highlightId: '' })
const noteStatus = ref('')
const noteMode = ref('write')
const pageIndex = ref(0)
const pageLayout = shallowRef(collectReaderPages([], 1))
const scrollProgress = ref(0)
const speaking = ref(false)
const speechSupported = typeof window !== 'undefined' && 'speechSynthesis' in window
const settings = reactive(defaultReaderSettings())
let saveTimer
let searchTimer
let searchHitTimer
let noteSaveTimer
let activityTimer
let layoutObserver
let layoutFrame
let selectionFrame
let activeSince = Date.now()
let bufferedActiveMilliseconds = 0
let pendingActivityId = null
let stateSaving = false
let queuedReadingState = null
const remoteState = ref(null)
const favoriteBusy = ref(false)
let positionRevision = ''
let syncGeneration = 0
let chapterBookId = ''
let readerDisposed = false
let pageActive = typeof document === 'undefined' || document.visibilityState !== 'hidden'

const chapters = computed(() => manifest.value?.chapters || [])
const currentChapterIndex = computed(() => chapters.value.findIndex((item) => item.id === chapter.value?.id))
const previousChapter = computed(() => chapters.value[currentChapterIndex.value - 1] || null)
const nextChapter = computed(() => chapters.value[currentChapterIndex.value + 1] || null)
const paragraphs = computed(() => chapter.value?.paragraphs || [])
const paged = computed(() => settings.reading_mode === 'paged')
const pageCount = computed(() => pageLayout.value.pages.length)
const chapterProgress = computed(() => {
  if (!chapter.value) return 0
  if (paged.value) return pageCount.value <= 1 ? 1 : pageIndex.value / (pageCount.value - 1)
  return scrollProgress.value
})
const wholeProgress = computed(() => {
  if (!chapters.value.length || currentChapterIndex.value < 0) return 0
  return Math.min(100, ((currentChapterIndex.value + chapterProgress.value) / chapters.value.length) * 100)
})
const articleStyle = computed(() => ({
  '--reader-font-size': `${settings.font_size}px`,
  '--reader-line-height': settings.line_height,
  '--reader-page-width': `${settings.page_width}px`,
}))
const fontClass = computed(() => `reader-font-${settings.font_family}`)
const notePreview = computed(() => renderMarkdown(noteDraft.content))
const searchGroups = computed(() => groupSearchResults(searchResults.value))

function paragraphElement(paragraphId) {
  const element = paragraphId && document.getElementById(`paragraph-${paragraphId}`)
  return element && readingViewport.value?.contains(element) ? element : null
}

function quoteRect(paragraphId, quote) {
  const paragraph = quote && paragraphElement(paragraphId)
  const offset = paragraph?.textContent.indexOf(quote) ?? -1
  return offset >= 0 ? textRangeAtOffset(paragraph, offset)?.getBoundingClientRect() : null
}

function syncPagedTabStops() {
  const viewport = readingViewport.value
  if (!viewport || !paged.value) return
  const bounds = viewport.getBoundingClientRect()
  for (const mark of viewport.querySelectorAll('mark.reader-highlight')) {
    const visible = [...mark.getClientRects()].some((rect) =>
      rect.right > bounds.left && rect.left < bounds.right
        && rect.bottom > bounds.top && rect.top < bounds.bottom,
    )
    mark.tabIndex = visible ? 0 : -1
  }
}

function setPage(index) {
  const viewport = readingViewport.value
  pageIndex.value = index
  if (viewport) {
    viewport.scrollLeft = index * viewport.getBoundingClientRect().width
    syncPagedTabStops()
  }
}

function repaginate(position) {
  const viewport = readingViewport.value
  if (!viewport) return
  pageLayout.value = measureReaderPages(viewport)
  const quote = quoteRect(position.paragraphId, position.quote)
  setPage(quote ? columnAt(viewport, quote.left) : pageForReadingPosition(pageLayout.value, position))
}

function scrollToPosition({ paragraphId, fraction = 0, center = false, scrollOffset = 0, quote }) {
  const container = scrollContainer.value
  if (!container) return
  const paragraph = paragraphElement(paragraphId)
  if (paragraph) {
    const rect = quoteRect(paragraphId, quote) || paragraph.getBoundingClientRect()
    const alignment = center ? Math.max(0, (container.clientHeight - rect.height) / 2) : 0
    const offset = Math.max(0, Math.min(1, fraction)) * rect.height
    container.scrollTo({ top: container.scrollTop + rect.top - container.getBoundingClientRect().top + offset - alignment })
  } else {
    container.scrollTo({ top: scrollOffset })
  }
}

const loadChapter = async (chapterId, options = {}) => {
  if (!chapterId || chapterLoading.value) return
  stopSpeech()
  chapterLoading.value = true
  error.value = ''
  try {
    const requestedBook = bookId.value
    const content = await getChapterContent(requestedBook, chapterId)
    if (readerDisposed || bookId.value !== requestedBook) return
    clearSelection(true)
    activeHighlight.value = null
    if (chapter.value?.id !== content.id) aiSelection.value = null
    chapterBookId = requestedBook
    chapter.value = content
    clearTimeout(searchHitTimer)
    searchHit.value = ''
    await router.replace({ name: 'reader', params: { id: bookId.value }, query: { chapter: chapterId } })
    await nextTick()
    if (readerDisposed) return
    if (paged.value) repaginate(options)
    else scrollToPosition(options)
    updateScrollProgress()
    if (options.highlight && paragraphElement(options.paragraphId)) {
      searchHit.value = options.paragraphId
      searchHitTimer = setTimeout(() => { searchHit.value = '' }, 3000)
    }
    if (!dockPanel.value && activePanel.value === 'toc') closePanel()
    scheduleSave()
  } catch (cause) {
    error.value = cause.message
  } finally {
    chapterLoading.value = false
  }
}

const initialize = async () => {
  loading.value = true
  try {
    const requestedAi = route.query.ai === '1'
    const requestedBook = bookId.value
    const result = await getReaderManifest(requestedBook)
    if (readerDisposed || bookId.value !== requestedBook) return
    manifest.value = result
    positionRevision = result.state.revision
    if (!chapters.value.length) throw new Error('这本书没有可阅读的章节')
    const saved = manifest.value.state
    if (saved?.reader_settings) Object.assign(settings, saved.reader_settings)
    const position = resolveReadingStart(chapters.value, saved, route.query)
    await loadChapter(position.chapterId, position)
    if (requestedAi) openPanel('ai')
  } catch (cause) {
    error.value = cause.message
  } finally {
    loading.value = false
  }
}

const localDay = (value = new Date()) => [
  value.getFullYear(),
  String(value.getMonth() + 1).padStart(2, '0'),
  String(value.getDate()).padStart(2, '0'),
].join('-')
const statePayload = () => {
  const position = readingPosition()
  const atChapterTop = settings.reading_mode === 'scroll' && !scrollContainer.value?.scrollTop
  return {
    chapter_id: chapter.value.id,
    paragraph_id: atChapterTop ? null : position.paragraphId,
    progress: wholeProgress.value,
    scroll_offset: settings.reading_mode === 'scroll' ? scrollContainer.value?.scrollTop || 0 : 0,
    locator: { page_index: pageIndex.value, paragraph_fraction: position.fraction },
    reader_settings: { ...settings },
  }
}

function readingPosition(mode = settings.reading_mode) {
  if (mode === 'paged') return pageLayout.value.pages[pageIndex.value]?.[0] || { paragraphId: null, fraction: 0 }
  const container = scrollContainer.value
  const paragraphs = container?.querySelectorAll('[data-paragraph-id]') || []
  if (!paragraphs.length) return { paragraphId: null, fraction: 0 }
  const top = container.getBoundingClientRect().top
  for (const paragraph of paragraphs) {
    const rect = paragraph.getBoundingClientRect()
    if (rect.bottom > top) {
      return {
        paragraphId: paragraph.dataset.paragraphId,
        fraction: rect.height ? Math.max(0, (top - rect.top) / rect.height) : 0,
      }
    }
  }
  return { paragraphId: paragraphs[paragraphs.length - 1].dataset.paragraphId, fraction: 1 }
}
const firstVisibleParagraphId = () => readingPosition().paragraphId
const collectActiveTime = () => {
  const now = Date.now()
  if (pageActive && !loading.value && chapter.value) {
    bufferedActiveMilliseconds += Math.min(300000, Math.max(0, now - activeSince))
  }
  activeSince = now
}
const saveState = async (queued = null) => {
  if (remoteState.value || !positionRevision) return
  if (!queued && (!chapter.value || chapterLoading.value)) return
  const pending = queued || { bookId: chapterBookId, data: statePayload() }
  if (stateSaving) {
    queuedReadingState = pending
    return
  }
  collectActiveTime()
  const reportedSeconds = Math.min(300, Math.floor(bufferedActiveMilliseconds / 1000))
  if (reportedSeconds && !pendingActivityId) {
    pendingActivityId = crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`
  }
  stateSaving = true
  syncGeneration++
  const now = new Date()
  try {
    const saved = await saveReadingState(pending.bookId, {
      ...pending.data,
      revision: positionRevision,
      active_seconds: reportedSeconds,
      activity_id: reportedSeconds ? pendingActivityId : null,
      local_day: reportedSeconds ? localDay(now) : null,
      local_hour: reportedSeconds ? now.getHours() : null,
      timezone_offset_minutes: reportedSeconds ? -now.getTimezoneOffset() : null,
    })
    positionRevision = saved.revision
    if (error.value.startsWith('阅读位置保存失败')) error.value = ''
    bufferedActiveMilliseconds = Math.max(0, bufferedActiveMilliseconds - reportedSeconds * 1000)
    if (reportedSeconds) pendingActivityId = null
    if (manifest.value && pending.bookId === chapterBookId) manifest.value.progress = saved.progress
  } catch (cause) {
    if (cause.status === 409 && !readerDisposed) {
      queuedReadingState = null
      try {
        const latest = await getReadingState(pending.bookId)
        if (latest.state.revision !== positionRevision) remoteState.value = latest.state
        else error.value = cause.message
      } catch { error.value = '阅读位置同步失败，请检查连接' }
    } else error.value = `阅读位置保存失败：${cause.message}`
  } finally {
    stateSaving = false
    if (queuedReadingState) {
      const next = queuedReadingState
      queuedReadingState = null
      void saveState(next)
    }
  }
}

async function toggleFavorite() {
  if (!manifest.value || favoriteBusy.value) return
  favoriteBusy.value = true
  syncGeneration++
  try {
    const result = await updateBook(bookId.value, { favorite: !manifest.value.favorite })
    manifest.value.favorite = result.favorite
  } catch (cause) { error.value = cause.message }
  finally { favoriteBusy.value = false }
}

useReadingSync(async () => {
  if (!manifest.value || loading.value || stateSaving || favoriteBusy.value) return
  const generation = syncGeneration
  const latest = await getReadingState(bookId.value)
  if (generation !== syncGeneration || readerDisposed) return
  manifest.value.favorite = latest.favorite
  remoteState.value = latest.state.revision !== positionRevision ? latest.state : null
})

async function resolvePosition(followRemote) {
  const point = remoteState.value
  if (!point || chapterLoading.value) return
  syncGeneration++
  clearTimeout(saveTimer)
  if (followRemote) {
    const position = resolveReadingStart(chapters.value, point, {})
    Object.assign(settings, point.reader_settings)
    await loadChapter(position.chapterId, position)
    if (error.value) return
  }
  positionRevision = point.revision
  remoteState.value = null
  if (!followRemote) await saveState()
}

const scheduleSave = () => {
  clearTimeout(saveTimer)
  saveTimer = setTimeout(saveState, 700)
}
function updateScrollProgress() {
  const element = scrollContainer.value
  scrollProgress.value = element
    ? Math.min(1, element.scrollTop / Math.max(1, element.scrollHeight - element.clientHeight))
    : 0
}
const handleScroll = () => {
  if (paged.value || chapterLoading.value) return
  updateScrollProgress()
  if (selectionTool.value) queueSelection()
  scheduleSave()
}

const changeChapter = (target) => target && loadChapter(target.id)
const turnPage = (index) => {
  clearSelection(true)
  activeHighlight.value = null
  setPage(index)
  scheduleSave()
}
const previousPage = () => {
  if (paged.value && pageIndex.value > 0) turnPage(pageIndex.value - 1)
  else changeChapter(previousChapter.value)
}
const nextPage = () => {
  if (paged.value && pageIndex.value < pageCount.value - 1) turnPage(pageIndex.value + 1)
  else changeChapter(nextChapter.value)
}

const runSearch = async () => {
  const query = searchQuery.value.trim()
  if (!query) return
  const request = searchRequest.start()
  searchLoading.value = true
  searchError.value = ''
  try {
    const result = await searchBookContent(bookId.value, query, request.signal)
    if (!request.isCurrent()) return
    searchResults.value = result.items
    moreSearchResults.value = Boolean(result.has_more)
  } catch (cause) {
    if (request.isCurrent()) searchError.value = cause.message
  } finally {
    if (request.isCurrent()) searchLoading.value = false
  }
}
const openSearchResult = async (result) => {
  if (chapterLoading.value) return
  searchOpen.value = false
  const quote = highlightExcerpt(result.excerpt, searchQuery.value.trim()).find((part) => part.match)?.text
  await loadChapter(result.chapter_id, { paragraphId: result.paragraph_id, quote, center: true, highlight: true })
}
watch([searchQuery, bookId], () => {
  clearTimeout(searchTimer)
  searchRequest.cancel()
  searchResults.value = []
  searchError.value = ''
  moreSearchResults.value = false
  searchLoading.value = Boolean(searchQuery.value.trim())
  if (searchLoading.value) searchTimer = setTimeout(runSearch, 250)
})

function clearSelection(erase = false) {
  selectionTool.value = false
  selectionData.value = null
  selectionPosition.value = null
  const selection = window.getSelection()
  if (erase && selection?.anchorNode && readingViewport.value?.contains(selection.anchorNode)) {
    selection.removeAllRanges()
  }
}

async function handleSelection() {
  if (readerDisposed || chapterLoading.value || searchOpen.value || noteOpen.value) return
  const selection = window.getSelection()
  const data = selectionWithinParagraph(selection, readingViewport.value)
  if (!data?.selectedText.trim()) {
    if (!selectionToolbar.value?.contains(document.activeElement)) clearSelection()
    return
  }
  const bounds = scrollContainer.value?.getBoundingClientRect()
  if (!bounds) return
  const visible = [...selection.getRangeAt(0).getClientRects()].findLast((rect) =>
    rect.width && rect.right > bounds.left && rect.left < bounds.right
      && rect.bottom > bounds.top && rect.top < bounds.bottom,
  )
  if (!visible) {
    clearSelection()
    return
  }
  const previous = selectionData.value
  if (previous?.paragraphId !== data.paragraphId || previous.startOffset !== data.startOffset
      || previous.endOffset !== data.endOffset || previous.selectedText !== data.selectedText) {
    selectionData.value = data
  }
  selectionTool.value = true
  activeHighlight.value = null
  await nextTick()
  if (selectionToolbar.value) {
    selectionPosition.value = selectionToolbarPosition(visible, bounds, selectionToolbar.value.getBoundingClientRect())
  }
}

function queueSelection() {
  cancelAnimationFrame(selectionFrame)
  selectionFrame = requestAnimationFrame(handleSelection)
}

function handleColumnScroll() {
  if (!paged.value || chapterLoading.value) return
  const viewport = readingViewport.value
  const width = viewport?.getBoundingClientRect().width
  if (!width) return
  const index = Math.min(pageCount.value - 1, Math.round(viewport.scrollLeft / width))
  if (index !== pageIndex.value) {
    pageIndex.value = index
    syncPagedTabStops()
    scheduleSave()
  }
  if (selectionTool.value) queueSelection()
}
const closePanel = () => { activePanel.value = '' }
const openPanel = (panel) => {
  focusMode.value = false
  activePanel.value = panel
  if (panel !== 'toc') openedPanels[panel] = true
}
const togglePanel = (panel) => {
  if (activePanel.value === panel) closePanel()
  else openPanel(panel)
}
const syncPanelLayout = (event) => { dockPanel.value = event.matches }
const explainSelection = () => {
  if (!selectionData.value) return
  aiSelection.value = { ...selectionData.value }
  clearSelection(true)
  openPanel('ai')
}
const openAiCitation = async (citation) => {
  if (!dockPanel.value) closePanel()
  await loadChapter(citation.chapter_id, {
    paragraphId: citation.paragraph_id, quote: citation.quote, center: true, highlight: true,
  })
}

const replaceHighlight = (updated) => {
  const paragraph = chapter.value?.paragraphs.find((item) => item.id === updated.paragraph_id)
  if (!paragraph) return
  const index = paragraph.highlights.findIndex((item) => item.id === updated.id)
  if (index >= 0) paragraph.highlights[index] = updated
  else paragraph.highlights.push(updated)
  if (paged.value) queueLayoutUpdate()
}
function activateHighlight(event, highlight, paragraphId) {
  if (event.type === 'click' && window.getSelection()?.isCollapsed === false) return
  clearSelection(true)
  activeHighlight.value = { ...highlight, paragraph_id: paragraphId, chapter_id: chapter.value.id, book_id: bookId.value }
}
const addHighlight = async (color = 'yellow') => {
  const selected = selectionData.value
  if (!selected || !chapter.value || annotationPending.value) return null
  const chapterId = chapter.value.id
  annotationPending.value = true
  error.value = ''
  try {
    const created = await createHighlight({
      book_id: bookId.value,
      chapter_id: chapterId,
      paragraph_id: selected.paragraphId,
      start_offset: selected.startOffset,
      end_offset: selected.endOffset,
      selected_text: selected.selectedText,
      color,
    })
    if (chapter.value?.id !== chapterId) return null
    replaceHighlight(created)
    if (selectionData.value === selected) clearSelection(true)
    return created
  } catch (cause) {
    error.value = cause.message
    return null
  } finally {
    annotationPending.value = false
  }
}
const recolorHighlight = async (color) => {
  if (!activeHighlight.value) return
  annotationPending.value = true
  try {
    const updated = await updateHighlight(activeHighlight.value.id, { color })
    replaceHighlight(updated)
    activeHighlight.value = updated
  } catch (cause) {
    error.value = cause.message
  } finally {
    annotationPending.value = false
  }
}
const removeHighlight = async () => {
  if (!activeHighlight.value) return
  annotationPending.value = true
  try {
    await deleteHighlight(activeHighlight.value.id)
    const paragraph = chapter.value?.paragraphs.find((item) => item.id === activeHighlight.value.paragraph_id)
    if (paragraph) {
      paragraph.highlights = paragraph.highlights.filter((item) => item.id !== activeHighlight.value.id)
      if (paged.value) queueLayoutUpdate()
    }
    activeHighlight.value = null
  } catch (cause) {
    error.value = cause.message
  } finally {
    annotationPending.value = false
  }
}
const openNewNote = async () => {
  let highlight = null
  if (selectionData.value) highlight = await addHighlight('yellow')
  if (!highlight && !activeHighlight.value) return
  const source = highlight || activeHighlight.value
  Object.assign(noteDraft, { id: '', title: '', content: '', highlightId: source.id })
  noteMode.value = 'write'
  noteStatus.value = '输入内容后自动保存'
  noteOpen.value = true
  activeHighlight.value = source
}
const saveNoteDraft = async () => {
  if (!noteOpen.value || !noteDraft.content.trim() || !activeHighlight.value) return
  noteStatus.value = '正在保存…'
  try {
    const payload = { title: noteDraft.title.trim() || null, content: noteDraft.content.trim() }
    const saved = noteDraft.id
      ? await updateNote(noteDraft.id, payload)
      : await createNote({
          ...payload,
          book_id: bookId.value,
          chapter_id: chapter.value.id,
          paragraph_id: activeHighlight.value.paragraph_id,
          highlight_id: activeHighlight.value.id,
        })
    noteDraft.id = saved.id
    noteStatus.value = '已自动保存'
  } catch (cause) {
    noteStatus.value = '保存失败'
    error.value = cause.message
  }
}
const scheduleNoteSave = () => {
  clearTimeout(noteSaveTimer)
  noteSaveTimer = setTimeout(saveNoteDraft, 650)
}
watch(() => [noteDraft.title, noteDraft.content], scheduleNoteSave)

function stopSpeech() {
  if (!speechSupported) return
  window.speechSynthesis.cancel()
  speaking.value = false
}

function textOnCurrentPage() {
  const viewport = readingViewport.value
  const anchors = pageLayout.value.pages[pageIndex.value] || []
  return anchors.map(({ paragraphId }) => {
    const paragraph = paragraphElement(paragraphId)
    const text = paragraph?.textContent || ''
    if (pageLayout.value.byParagraph.get(paragraphId).length === 1) return text
    function startOfColumn(column) {
      let low = 0
      let high = text.length
      while (low < high) {
        const middle = (low + high) >>> 1
        const rect = textRangeAtOffset(paragraph, middle)?.getBoundingClientRect()
        if (rect && columnAt(viewport, rect.left) < column) low = middle + 1
        else high = middle
      }
      return low
    }
    return text.slice(startOfColumn(pageIndex.value), startOfColumn(pageIndex.value + 1))
  }).join('\n')
}

const toggleSpeech = () => {
  if (!speechSupported || !chapter.value) return
  if (speaking.value) {
    stopSpeech()
    return
  }
  const text = paged.value ? textOnCurrentPage() : paragraphs.value.map((item) => item.content).join('\n')
  if (!text.trim()) return
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = manifest.value?.author || manifest.value?.title ? 'zh-CN' : navigator.language
  utterance.rate = settings.speech_rate
  utterance.onend = () => { speaking.value = false }
  utterance.onerror = () => { speaking.value = false }
  speaking.value = true
  window.speechSynthesis.speak(utterance)
}

const handleKey = (event) => {
  if (event.defaultPrevented || searchOpen.value || noteOpen.value || (!dockPanel.value && activePanel.value)) return
  if (event.key === 'Escape') {
    const toolbarFocused = selectionToolbar.value?.contains(document.activeElement)
    clearSelection(true)
    if (toolbarFocused) scrollContainer.value?.focus({ preventScroll: true })
    activeHighlight.value = null
    closePanel()
    return
  }
  if (isTypingTarget(event.target) || event.target?.tagName === 'SELECT' || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
  if (selectionToolbar.value?.contains(event.target)) return
  if (selectionPosition.value && event.key === 'Tab' &&
      (event.target === document.body || scrollContainer.value?.contains(event.target))) {
    event.preventDefault()
    selectionToolbar.value?.querySelector('button')?.focus()
    return
  }
  if (!paged.value) return
  if (event.key === ' ' && event.target?.closest?.('button, a, [role="button"]')) return
  if (event.key === 'ArrowLeft' || event.key === 'PageUp') {
    event.preventDefault()
    previousPage()
  } else if (event.key === 'ArrowRight' || event.key === 'PageDown' || event.key === ' ') {
    event.preventDefault()
    nextPage()
  }
}
const handleVisibility = () => {
  if (document.visibilityState === 'hidden') {
    collectActiveTime()
    pageActive = false
    if (chapter.value) saveState()
  } else {
    pageActive = true
    activeSince = Date.now()
  }
}

watch(settings, scheduleSave, { deep: true })
watch(
  [() => settings.reading_mode, () => settings.font_size, () => settings.line_height,
    () => settings.page_width, () => settings.font_family],
  async ([mode], [previousMode]) => {
    if (!chapter.value || chapterLoading.value) return
    const position = readingPosition(previousMode)
    const atChapterTop = previousMode === 'scroll' && !scrollContainer.value?.scrollTop
    await nextTick()
    if (mode === 'paged') repaginate({ ...position, pageIndex: pageIndex.value })
    else scrollToPosition(atChapterTop ? {} : position)
    updateScrollProgress()
    if (selectionTool.value) queueSelection()
  },
)
watch(focusMode, (focused) => { if (focused) closePanel() })

function queueLayoutUpdate() {
  cancelAnimationFrame(layoutFrame)
  layoutFrame = requestAnimationFrame(() => {
    if (readerDisposed || chapterLoading.value) return
    if (paged.value && chapter.value) {
      repaginate({ ...readingPosition('paged'), pageIndex: pageIndex.value })
      scheduleSave()
    }
    if (selectionTool.value) queueSelection()
  })
}

onMounted(() => {
  layoutObserver = new ResizeObserver(queueLayoutUpdate)
  if (scrollContainer.value) layoutObserver.observe(scrollContainer.value)
  document.fonts?.addEventListener('loadingdone', queueLayoutUpdate)
  wideScreen.addEventListener('change', syncPanelLayout)
  window.addEventListener('keydown', handleKey)
  document.addEventListener('selectionchange', queueSelection)
  document.addEventListener('visibilitychange', handleVisibility)
  activityTimer = setInterval(() => pageActive && chapter.value && saveState(), 30000)
  activeSince = Date.now()
  initialize()
})
onBeforeUnmount(() => {
  readerDisposed = true
  layoutObserver?.disconnect()
  cancelAnimationFrame(layoutFrame)
  cancelAnimationFrame(selectionFrame)
  document.fonts?.removeEventListener('loadingdone', queueLayoutUpdate)
  wideScreen.removeEventListener('change', syncPanelLayout)
  window.removeEventListener('keydown', handleKey)
  document.removeEventListener('selectionchange', queueSelection)
  document.removeEventListener('visibilitychange', handleVisibility)
  clearTimeout(saveTimer)
  clearTimeout(searchTimer)
  searchRequest.cancel()
  clearTimeout(searchHitTimer)
  clearTimeout(noteSaveTimer)
  clearInterval(activityTimer)
  collectActiveTime()
  pageActive = false
  stopSpeech()
  if (chapter.value) saveState()
})
</script>

<template>
  <div class="reader-shell flex h-dvh flex-col overflow-hidden bg-base-100">
    <header class="reader-header relative z-40 flex h-15 shrink-0 items-center border-b border-base-300 bg-base-100 px-2 sm:px-5">
      <div class="hidden sm:block"><BrandMark compact /></div>
      <RouterLink :to="{ name: 'book', params: { id: bookId } }" class="btn btn-ghost btn-circle btn-sm sm:ml-3" aria-label="退出阅读"><ArrowLeft :size="18" /></RouterLink>
      <div class="mx-2 h-5 w-px bg-base-300"></div>
      <div class="min-w-0 flex-1"><p class="truncate font-serif text-sm font-semibold">{{ manifest?.title || '正在载入…' }}</p><p class="truncate text-[10px] text-base-content/40">{{ chapter?.title || '准备阅读' }}</p></div>
      <div class="ml-auto flex shrink-0 items-center sm:gap-1">
        <button class="btn btn-ghost btn-circle btn-sm" :disabled="favoriteBusy || !manifest" :aria-pressed="!!manifest?.favorite"
          :aria-label="manifest?.favorite ? '取消收藏' : '收藏本书'" @click="toggleFavorite">
          <Heart :size="17" :class="{ 'text-rose-600': manifest?.favorite }" :fill="manifest?.favorite ? 'currentColor' : 'none'" />
        </button>
        <button class="btn btn-ghost btn-circle btn-sm" aria-label="书内搜索" @click="searchOpen = true"><Search :size="17" /></button>
        <button v-if="!focusMode" class="btn btn-ghost btn-circle btn-sm" :class="{ 'btn-active': activePanel === 'toc' }" aria-label="目录" :aria-expanded="activePanel === 'toc'" @click="togglePanel('toc')"><List :size="17" /></button>
        <div class="dropdown dropdown-end">
          <button tabindex="0" class="btn btn-ghost btn-circle btn-sm" aria-label="阅读设置"><Settings2 :size="17" /></button>
          <div tabindex="0" class="dropdown-content z-50 mt-2 w-72 rounded-2xl border border-base-300 bg-base-100 p-5 shadow-xl">
            <label class="block"><span class="mb-2 flex justify-between text-sm">正文字号 <span class="font-mono text-xs opacity-45">{{ settings.font_size }} px</span></span><input v-model.number="settings.font_size" type="range" min="14" max="32" class="range range-primary range-xs" /></label>
            <label class="mt-5 block"><span class="mb-2 flex justify-between text-sm">行距 <span class="font-mono text-xs opacity-45">{{ settings.line_height.toFixed(1) }}</span></span><input v-model.number="settings.line_height" type="range" min="1.4" max="3" step="0.1" class="range range-primary range-xs" /></label>
            <label class="mt-5 block"><span class="mb-2 flex justify-between text-sm">页面宽度 <span class="font-mono text-xs opacity-45">{{ settings.page_width }} px</span></span><input v-model.number="settings.page_width" type="range" min="520" max="1100" step="20" class="range range-primary range-xs" /></label>
            <label class="mt-5 block text-sm">字体<select v-model="settings.font_family" class="select select-sm mt-2 w-full"><option value="serif">宋体 / 衬线</option><option value="sans">黑体 / 无衬线</option><option value="system">系统字体</option></select></label>
            <label v-if="speechSupported" class="mt-5 block"><span class="mb-2 flex justify-between text-sm">朗读速度 <span class="font-mono text-xs opacity-45">{{ settings.speech_rate.toFixed(1) }}×</span></span><input v-model.number="settings.speech_rate" type="range" min="0.5" max="2" step="0.1" class="range range-primary range-xs" /></label>
            <div class="mt-5 flex items-center justify-between"><span class="text-sm">分页阅读</span><input :checked="settings.reading_mode === 'paged'" type="checkbox" class="toggle toggle-primary toggle-sm" @change="settings.reading_mode = $event.target.checked ? 'paged' : 'scroll'" /></div>
            <div class="mt-4 flex items-center justify-between"><span class="text-sm">专注模式</span><input v-model="focusMode" type="checkbox" class="toggle toggle-primary toggle-sm" /></div>
            <div class="mt-5 grid grid-cols-2 gap-2 sm:hidden"><button class="btn btn-sm rounded-full" @click="emit('toggle-theme')"><Sun v-if="theme === 'booknight'" :size="15" /><Moon v-else :size="15" />切换主题</button><button class="btn btn-sm rounded-full" :disabled="!speechSupported" @click="toggleSpeech"><Pause v-if="speaking" :size="15" /><Play v-else :size="15" />{{ speaking ? '停止' : '朗读' }}</button></div>
          </div>
        </div>
        <button class="btn btn-ghost btn-circle btn-sm hidden sm:inline-flex" aria-label="切换主题" @click="emit('toggle-theme')"><Sun v-if="theme === 'booknight'" :size="17" /><Moon v-else :size="17" /></button>
        <button class="btn btn-ghost btn-circle btn-sm hidden sm:inline-flex" :disabled="!speechSupported" :aria-label="speaking ? '停止朗读' : '朗读本页'" @click="toggleSpeech"><Pause v-if="speaking" :size="17" /><Volume2 v-else :size="17" /></button>
        <button v-if="!focusMode" class="btn btn-ghost btn-circle btn-sm" :class="{ 'btn-active': activePanel === 'notes' }" aria-label="章节笔记" :aria-expanded="activePanel === 'notes'" @click="togglePanel('notes')"><NotebookPen :size="16" /></button>
        <button v-if="!focusMode" class="btn btn-ghost btn-circle btn-sm text-primary" :class="{ 'btn-active': activePanel === 'ai' }" aria-label="AI 阅读助手" :aria-expanded="activePanel === 'ai'" @click="togglePanel('ai')"><Sparkles :size="16" /></button>
      </div>
    </header>
    <div v-if="remoteState" role="status" class="flex flex-wrap items-center justify-center gap-2 bg-base-200 px-3 py-2 text-sm">
      <span>其他设备已读到 {{ Math.round(remoteState.progress) }}%，当前页已暂停保存。</span>
      <button class="btn btn-primary btn-sm" :disabled="chapterLoading" @click="resolvePosition(true)">跳到同步位置</button>
      <button class="btn btn-ghost btn-sm" :disabled="chapterLoading" @click="resolvePosition(false)">保留当前位置</button>
    </div>

    <div class="reader-body flex min-h-0 min-w-0 flex-1">

      <main ref="scrollContainer" class="reader-scroll relative min-w-0 flex-1 bg-reading" :class="paged ? 'overflow-hidden' : 'overflow-y-auto overflow-x-hidden'" tabindex="0" @scroll.passive="handleScroll" @pointerup="queueSelection">
        <div v-if="loading || chapterLoading" class="absolute inset-0 z-20 grid place-items-center bg-base-100/65 backdrop-blur-sm"><span class="loading loading-ring loading-lg text-primary"></span></div>
        <div v-if="error" class="alert alert-error top-3 z-30 mx-auto mt-3 max-w-xl rounded-2xl" :class="paged ? 'absolute inset-x-3' : 'sticky'"><span>{{ error }}</span><button class="btn btn-ghost btn-xs" @click="error = ''"><X :size="14" /></button></div>
        <article v-if="chapter" class="reader-article mx-auto px-5 sm:px-12" :class="[fontClass, paged ? 'reader-paged-article py-4' : 'pb-24 pt-8 sm:pt-14']" :style="articleStyle">
          <div v-if="!paged" class="mb-8 text-center sm:mb-12"><p class="mb-3 text-xs tracking-[0.2em] text-primary">第 {{ chapter.order_index + 1 }} / {{ chapter.total_chapters }} 章</p><h1 class="font-serif text-2xl font-semibold tracking-[0.05em] wrap-break-word sm:text-5xl">{{ chapter.title }}</h1><div class="mx-auto mt-5 h-px w-10 bg-primary/50"></div></div>
          <div ref="readingViewport" :class="{ 'reader-column-viewport': paged }" @scroll.passive="handleColumnScroll">
            <div class="reading-copy text-base-content/88" :class="{ 'reader-columns': paged }">
              <component
                v-for="item in paragraphs"
                :key="item.id"
                :is="item.kind === 'heading' ? 'h2' : item.kind === 'quote' ? 'blockquote' : item.kind === 'list_item' ? 'li' : item.kind === 'preformatted' ? 'pre' : 'p'"
                :id="'paragraph-' + item.id"
                :data-paragraph-id="item.id"
                :class="{ 'reader-search-hit': searchHit === item.id }"
              >
                <template v-for="(segment, index) in paragraphSegments(item)" :key="index">
                  <mark
                    v-if="segment.highlight"
                    class="reader-highlight cursor-pointer rounded-sm text-inherit"
                    :class="'highlight-' + segment.highlight.color"
                    :title="segment.highlight.selected_text"
                    :tabindex="paged ? -1 : 0"
                    @click.stop="activateHighlight($event, segment.highlight, item.id)"
                    @keyup.enter="activateHighlight($event, segment.highlight, item.id)"
                  >{{ segment.text }}</mark><template v-else>{{ segment.text }}</template>
                </template>
              </component>
            </div>
          </div>
          <div class="flex items-center justify-between border-t border-base-300" :class="paged ? 'mt-3 shrink-0 pt-2' : 'mt-14 pt-7'">
            <button class="btn btn-ghost max-w-[36%] rounded-full" :disabled="paged ? !previousChapter && pageIndex === 0 : !previousChapter" @click="previousPage"><ChevronLeft :size="17" /><span class="truncate">{{ paged && pageIndex > 0 ? '上一页' : previousChapter?.title || '已经是第一章' }}</span></button>
            <span class="text-xs text-base-content/35">{{ paged ? `第 ${pageIndex + 1} / ${pageCount} 页` : `第 ${chapter.order_index + 1} / ${chapter.total_chapters} 章` }}</span>
            <button class="btn btn-ghost max-w-[36%] rounded-full" :disabled="paged ? !nextChapter && pageIndex === pageCount - 1 : !nextChapter" @click="nextPage"><span class="truncate">{{ paged && pageIndex < pageCount - 1 ? '下一页' : nextChapter?.title || '已经是最后一章' }}</span><ChevronRight :size="17" /></button>
          </div>
        </article>

        <div
          v-if="selectionTool"
          ref="selectionToolbar"
          role="group"
          aria-label="选中文字操作"
          class="fixed z-[60] flex max-w-[calc(100vw-1rem)] flex-wrap items-center justify-center gap-1 rounded-2xl border border-base-300 bg-neutral p-2 text-neutral-content shadow-2xl"
          :style="selectionPosition ? { left: selectionPosition.left + 'px', top: selectionPosition.top + 'px' } : { visibility: 'hidden' }"
          @pointerdown.prevent
        >
          <button class="btn btn-sm border-0 bg-transparent text-neutral-content hover:bg-white/10" @click="explainSelection"><Sparkles :size="15" /> 解释</button>
          <div class="flex items-center gap-1 px-1" aria-label="划线颜色">
            <button
              v-for="color in highlightColors"
              :key="color.value"
              class="grid size-7 place-items-center rounded-full hover:bg-white/10"
              :aria-label="color.label + '划线'"
              :disabled="annotationPending"
              @click="addHighlight(color.value)"
            ><span class="highlight-color-button" :class="'highlight-' + color.value"></span></button>
          </div>
          <button class="btn btn-sm border-0 bg-transparent text-neutral-content hover:bg-white/10" :disabled="annotationPending" @click="openNewNote"><NotebookPen :size="15" /> 写笔记</button>
          <LoaderCircle v-if="annotationPending" :size="15" class="mx-2 animate-spin" />
          <button class="btn btn-ghost btn-circle btn-sm text-neutral-content/70" aria-label="关闭选中文字操作" @click="clearSelection(true)"><X :size="15" /></button>
        </div>

        <div v-if="activeHighlight" class="fixed bottom-8 left-1/2 z-50 max-w-[calc(100vw-1.5rem)] -translate-x-1/2 rounded-2xl border border-base-300 bg-base-100 p-3 shadow-2xl"><div class="mb-2 max-w-sm truncate px-1 text-xs text-base-content/50">“{{ activeHighlight.selected_text }}”</div><div class="flex items-center gap-2"><button v-for="color in highlightColors" :key="color.value" class="highlight-color-button" :class="[`highlight-${color.value}`, { 'ring-2 ring-primary ring-offset-2': activeHighlight.color === color.value }]" :aria-label="`改为${color.label}`" :disabled="annotationPending" @click="recolorHighlight(color.value)"></button><button class="btn btn-ghost btn-sm ml-1" @click="openNewNote"><NotebookPen :size="15" /> 写笔记</button><button class="btn btn-ghost btn-sm text-error" :disabled="annotationPending" @click="removeHighlight"><Trash2 :size="15" /> 删除</button><button class="btn btn-ghost btn-circle btn-xs" @click="activeHighlight = null"><X :size="14" /></button></div></div>
      </main>

      <aside v-show="dockPanel && activePanel" class="min-h-0 shrink-0 border-base-300 bg-base-100" :class="activePanel === 'toc' ? 'order-first w-68 border-r' : 'w-96 border-l'" :aria-label="panelLabels[activePanel]">
        <Teleport v-if="drawerTarget" :to="drawerTarget" :disabled="dockPanel">
          <div class="flex h-full min-h-0 min-w-0 flex-col">
            <div v-show="activePanel === 'toc'" class="flex min-h-0 flex-1 flex-col">
              <div class="flex items-center gap-2 border-b border-base-300 px-5 py-3">
                <h2 class="text-sm font-semibold">目录</h2>
                <button class="btn btn-ghost btn-circle btn-sm ml-auto" aria-label="关闭目录" @click="closePanel"><X :size="17" /></button>
              </div>
              <nav class="reader-scroll flex-1 overflow-y-auto px-3 py-3" aria-label="章节">
                <button v-for="item in chapters" :key="item.id" class="w-full rounded-xl px-3 py-2.5 text-left text-sm wrap-break-word transition hover:bg-base-200" :class="item.id === chapter?.id ? 'bg-primary/10 font-medium text-primary' : 'text-base-content/70'" :aria-current="item.id === chapter?.id ? 'location' : undefined" @click="loadChapter(item.id)">
                  {{ item.title }}
                  <span v-if="item.id === chapter?.id" class="mt-2 block h-0.5 overflow-hidden rounded-full bg-primary/15"><span class="block h-full bg-primary" :style="{ width: `${chapterProgress * 100}%` }"></span></span>
                </button>
              </nav>
              <div class="border-t border-base-300 px-5 py-4 text-xs text-base-content/65">全书阅读进度 {{ Math.round(wholeProgress) }}%</div>
            </div>
            <ChapterNotePanel v-if="openedPanels.notes" v-show="activePanel === 'notes'" :book-id="bookId" :chapter-id="chapter?.id || ''" :chapter-title="chapter?.title || ''" closable @close="closePanel" />
            <AiReadingPanel v-if="openedPanels.ai" v-show="activePanel === 'ai'" :book-id="bookId" :chapter-id="chapter?.id" :chapter-title="chapter?.title || ''" :paragraph-id="aiSelection?.paragraphId || firstVisibleParagraphId()" :selected-text="aiSelection?.selectedText || ''" closable @close="closePanel" @open-citation="openAiCitation" />
          </div>
        </Teleport>
      </aside>
    </div>

    <BooklightDialog :open="searchOpen" aria-label="书内搜索" @dismiss="searchOpen = false">
      <div class="modal-box max-w-2xl rounded-3xl border border-base-300 p-0">
        <div class="flex items-center gap-3 border-b border-base-300 p-4 sm:p-5">
          <Search :size="18" class="text-primary" />
          <input v-model="searchQuery" autofocus class="input min-w-0 flex-1 border-0 bg-transparent shadow-none focus:outline-none" aria-label="搜索全书正文" placeholder="搜索全书正文…" />
          <span v-if="searchLoading" class="loading loading-spinner loading-sm" role="status" aria-label="搜索中"></span>
          <button class="btn btn-ghost btn-circle btn-sm" aria-label="关闭搜索" @click="searchOpen = false"><X :size="18" /></button>
        </div>
        <div class="reader-scroll max-h-[60vh] overflow-y-auto p-3">
          <div v-if="searchError" class="flex items-center gap-3 p-3 text-sm text-error">
            <p role="alert" class="flex-1">{{ searchError }}</p>
            <button class="btn btn-ghost btn-sm" @click="runSearch">重试</button>
          </div>
          <p v-else-if="!searchQuery.trim()" class="p-6 text-center text-sm text-base-content/65">输入关键词搜索全书</p>
          <p v-else-if="!searchLoading && !searchResults.length" class="p-6 text-center text-sm text-base-content/65">没有找到相关正文</p>
          <section v-for="group in searchGroups" :key="group.id" class="mb-3 last:mb-0">
            <h2 class="px-3 py-2 text-xs font-semibold wrap-break-word text-primary">{{ group.title }}</h2>
            <ul class="divide-y divide-base-300 overflow-hidden rounded-xl border border-base-300">
              <li v-for="result in group.items" :key="result.paragraph_id">
                <button class="block w-full px-3 py-3 text-left text-sm leading-6 wrap-break-word hover:bg-base-200" :disabled="chapterLoading" @click="openSearchResult(result)">
                  <template v-for="(part, index) in highlightExcerpt(result.excerpt, searchQuery.trim())" :key="index">
                    <mark v-if="part.match" class="rounded bg-warning/35 px-0.5 text-inherit">{{ part.text }}</mark>
                    <template v-else>{{ part.text }}</template>
                  </template>
                </button>
              </li>
            </ul>
          </section>
          <p v-if="moreSearchResults" class="p-3 text-xs text-base-content/65">已显示前 40 个匹配段落</p>
        </div>
      </div>
    </BooklightDialog>

    <BooklightDialog :open="noteOpen" @dismiss="saveNoteDraft(); noteOpen = false" aria-label="写笔记"><div class="modal-box max-w-xl rounded-3xl border border-base-300"><div class="flex items-start gap-3"><div><h2 class="font-serif text-2xl font-semibold">写笔记</h2><p class="mt-1 text-xs text-base-content/45">笔记与当前原文和章节关联，支持 Markdown。</p></div><button class="btn btn-ghost btn-circle btn-sm ml-auto" @click="saveNoteDraft(); noteOpen = false"><X :size="18" /></button></div><blockquote class="mt-5 rounded-2xl border-l-4 border-primary/50 bg-base-200/65 p-4 text-sm leading-6 text-base-content/65">{{ activeHighlight?.selected_text }}</blockquote><label class="mt-5 block"><span class="mb-2 block text-xs text-base-content/50">标题（可选）</span><input v-model="noteDraft.title" class="input w-full" maxlength="300" placeholder="给这条笔记起个名字" /></label><div class="mt-4 flex items-center"><span class="text-xs text-base-content/50">内容</span><div class="join ml-auto"><button class="btn btn-xs join-item" :class="noteMode === 'write' ? 'btn-active' : ''" @click="noteMode = 'write'"><Pencil :size="13" /> 编辑</button><button class="btn btn-xs join-item" :class="noteMode === 'preview' ? 'btn-active' : ''" @click="noteMode = 'preview'"><Eye :size="13" /> 预览</button></div></div><textarea v-if="noteMode === 'write'" v-model="noteDraft.content" autofocus class="textarea mt-2 min-h-48 w-full resize-y leading-6" maxlength="100000" placeholder="记录你的理解、疑问或联想…"></textarea><div v-else class="markdown-body mt-2 min-h-48 rounded-xl border border-base-300 p-4" v-html="notePreview"></div><div class="mt-3 flex items-center"><span class="text-xs" :class="noteStatus === '保存失败' ? 'text-error' : 'text-base-content/40'">{{ noteStatus }}</span><button class="btn btn-primary btn-sm ml-auto" :disabled="!noteDraft.content.trim()" @click="saveNoteDraft"><Save :size="15" /> 保存</button></div></div></BooklightDialog>

    <BooklightDialog class="reader-drawer" :open="!dockPanel && Boolean(activePanel)" :aria-label="panelLabels[activePanel]" @dismiss="closePanel">
      <div ref="drawerTarget" class="modal-box reader-drawer-panel"></div>
    </BooklightDialog>
  </div>
</template>

<style scoped>
.reader-paged-article {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.reader-column-viewport {
  flex: 1;
  min-height: 0;
  width: min(100%, var(--reader-page-width));
  margin-inline: auto;
  overflow: hidden;
}

.reader-columns {
  height: 100%;
  column-count: 1;
  column-gap: 0;
  column-fill: auto;
  overflow-wrap: anywhere;
}

.reader-columns pre {
  white-space: pre-wrap;
}

.reader-search-hit {
  background: color-mix(in oklab, var(--color-warning) 25%, var(--color-base-100));
  box-shadow: 0 0 0 4px color-mix(in oklab, var(--color-warning) 25%, var(--color-base-100));
  border-radius: 0.3rem;
}

.reader-drawer-panel {
  --booklight-dialog-max-height: 100dvh;
  align-self: stretch;
  justify-self: end;
  width: min(92vw, 26rem);
  border-radius: 0;
  padding: 0;
}
</style>
