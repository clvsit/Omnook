<template>
  <section ref="workspaceEl" class="article-workspace" :class="['theme-' + readerTheme, { 'is-reading': readerOpen }]">
    <div v-if="syncError" class="reading-sync-error" role="alert">
      {{ syncError }} <button type="button" @click="refreshReading">重试</button>
    </div>
    <div class="reader-layout">
      <aside v-show="!readerOpen" class="library-panel">
        <ArticleCategoryManager v-if="categoryManagerOpen" :categories="categories" :articles="articles" @updated="syncCategories" @browse="browseCategory" @close="closeCategoryManager" />
        <ArticleLibrary v-show="!categoryManagerOpen" ref="libraryRef" :articles="libraryArticles" :all-articles="articles" :categories="categories" :filters="libraryFilters" v-model:active-filter="activeFilter" v-model:active-category="activeCategory" v-model:query="searchQuery" v-model:sort="sortMode" :progress="getProgress" :favorite="isFavorite" :continue-article="continueArticle" :loading="isLibraryLoading" :error="libraryError" @read="selectArticle" @random="selectRandomArticle" @upload="openArticleUpload" @categories="openCategoryManager" @reload="loadArticles" @reset="resetFilters" @favorite="toggleFavorite" @entry="applyEntry" @mark-read="markArticlesRead" />
      </aside>

      <main v-show="readerOpen" @focusin="setChrome(true)" class="reader-shell relative min-w-0 overflow-hidden rounded-3xl border border-white/80 shadow-xl shadow-amber-100/60" :class="[{ 'is-translating': translationOpen }, readerShellClass, fontFamily === 'sans' && 'font-sans', !chromeVisible && 'chrome-hidden']">
        <template v-if="currentArticle">
          <div class="absolute inset-x-0 top-0 z-30 h-1 bg-black/5">
            <div class="h-full bg-[#54754b] transition-[width] duration-150" :style="{ width: `${currentProgress}%` }"></div>
          </div>

          <div class="reader-toolbar relative z-20 flex min-h-16 flex-wrap items-center justify-between gap-2 border-b px-4 py-3 backdrop-blur-xl md:px-5" :class="toolbarClass">
            <div class="flex min-w-0 items-center gap-2">
              <button type="button" class="toolbar-button" title="返回文章列表" @click="closeReader">
                <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m15 18-6-6 6-6" /></svg>
                <span>文章库</span>
              </button>
              <div class="hidden min-w-0 sm:block">
                <p class="max-w-xs truncate text-sm font-semibold">{{ currentArticle.title }}</p>
                <p class="text-[11px] opacity-50">{{ currentProgressLabel }} · 约 {{ remainingMinutes }} 分钟读完</p>
              </div>
            </div>

            <div class="flex items-center gap-1.5">
              <button type="button" class="toolbar-button" :class="{ 'is-active': translationOpen }" :disabled="isArticleLoading || !!articleLoadError" :title="translationTitle" @click="onTranslationClick">
                <span class="sm:hidden">{{ translationShortLabel }}</span>
                <span class="hidden sm:inline">{{ translationLabel }}</span>
              </button>
              <button v-if="articleOutline.length" type="button" class="toolbar-button" :aria-pressed="outlineOpen" @click="outlineOpen = !outlineOpen">目录</button>
              <button v-if="currentArticle.imageUrl" type="button" class="toolbar-button" :class="{ 'is-active': coverPinned }" title="悬浮查看封面" @click="toggleCoverPin">
                <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="8.5" cy="10" r="1.5" /><path stroke-linecap="round" stroke-linejoin="round" d="m21 15-4.5-4.5L7 20" /></svg>
                <span class="hidden sm:inline">封面</span>
              </button>
              <div ref="voiceEl" class="relative">
                <button type="button" class="toolbar-button" :class="{ 'is-active': showVoice || voiceActive || isSpeaking }" :disabled="isArticleLoading || !!articleLoadError" title="系统朗读或本机模型音色" @click="toggleVoice">
                  <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z" /><path stroke-linecap="round" d="M6 11a6 6 0 0 0 12 0M12 17v4" /></svg>
                  <span>朗读</span>
                </button>
                <div v-if="showVoice" class="voice-popover" role="dialog" aria-label="语音朗读">
                  <p class="text-sm font-bold text-slate-800">朗读</p>
                  <label class="voice-mode-label" for="article-voice-mode">朗读方式</label>
                  <select id="article-voice-mode" v-model="speechMode" class="voice-select" :disabled="voiceActive || isSpeaking"><option value="system">系统朗读</option><option value="model">本机模型音色</option></select>
                  <div v-if="speechMode === 'system'" class="voice-actions"><button type="button" :disabled="isArticleLoading || !!articleLoadError" @click="toggleReadAloud">{{ speechButtonLabel }}</button><button v-if="isSpeaking" type="button" @click="stopReadAloud">停止</button></div>
                  <template v-else>
                  <label class="mt-3 block text-[11px] font-semibold uppercase tracking-wider text-slate-400" for="article-voice-speaker">说话人</label>
                  <select id="article-voice-speaker" v-model="voiceSpeakerId" class="voice-select" :disabled="voiceActive">
                    <option v-for="speaker in voiceSpeakers" :key="speaker.id" :value="speaker.id">{{ speaker.name }}</option>
                  </select>
                  <p class="mt-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">语气</p>
                  <div class="mt-2 flex flex-wrap gap-1.5">
                    <button v-for="preset in voiceInstructs" :key="preset" type="button" class="voice-chip" :class="{ 'is-on': voiceInstruct === preset }" :disabled="voiceActive" @click="voiceInstruct = preset">{{ preset }}</button>
                  </div>
                  <p class="voice-status" :class="{ 'is-error': voiceStatus === 'error' }">{{ voiceMessage || '用本机语音模型朗读当前正文。音频只在这次阅读里播放。' }}</p>
                  <div class="voice-actions">
                    <button type="button" :disabled="voiceBusy || isArticleLoading || !!articleLoadError" @click="onVoicePrimary">{{ voicePrimaryLabel }}</button>
                    <button v-if="voiceActive" type="button" @click="stopVoice">停止</button>
                  </div>
                  </template>
                </div>
              </div>
              <button type="button" class="toolbar-button" :class="{ 'is-active': isFavorite(currentArticle) }" title="收藏文章" @click="toggleFavorite(currentArticle)">
                <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" :fill="isFavorite(currentArticle) ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z" /></svg>
              </button>
              <div ref="appearanceEl" class="relative">
                <button type="button" class="toolbar-button" :class="{ 'is-active': showAppearance }" title="阅读设置" @click="toggleAppearance">
                  <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 7V4h16v3M9 20h6M12 4v16" /></svg>
                  <span class="hidden sm:inline">外观</span>
                </button>

                <div v-if="showAppearance" class="appearance-popover absolute right-0 top-12 z-40 w-72 rounded-2xl border border-slate-200 bg-white p-4 text-slate-700 shadow-2xl">
                  <div class="flex items-center justify-between">
                    <p class="text-sm font-bold">阅读外观</p>
                    <span class="text-xs text-slate-400">{{ fontSize }}px</span>
                  </div>
                  <div class="mt-3 flex items-center gap-3">
                    <span class="font-serif text-sm">A</span>
                    <input v-model.number="fontSize" class="accent-[#34563e] flex-1" type="range" min="15" max="24" step="1" />
                    <span class="font-serif text-xl">A</span>
                  </div>

                  <p class="mt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400">主题</p>
                  <div class="mt-2 grid grid-cols-3 gap-2">
                    <button v-for="option in themeOptions" :key="option.value" type="button" class="rounded-xl border p-2 text-xs font-semibold transition" :class="readerTheme === option.value ? 'border-[#54754b] ring-2 ring-[#dfe6d6]' : 'border-slate-200'" :style="{ background: option.background, color: option.color }" @click="readerTheme = option.value">{{ option.label }}</button>
                  </div>

                  <p class="mt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400">字体</p>
                  <div class="mt-2 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
                    <button v-for="option in fontOptions" :key="option.value" type="button" class="rounded-lg px-2 py-1.5 text-xs font-semibold transition" :class="fontFamily === option.value ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-400'" @click="fontFamily = option.value">{{ option.label }}</button>
                  </div>

                  <p class="mt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400">版心宽度</p>
                  <div class="mt-2 grid grid-cols-3 rounded-xl bg-slate-100 p-1">
                    <button v-for="option in widthOptions" :key="option.value" type="button" class="rounded-lg px-2 py-1.5 text-xs font-semibold transition" :class="contentWidth === option.value ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-400'" @click="contentWidth = option.value">{{ option.label }}</button>
                  </div>

                  <label class="mt-4 flex items-center justify-between gap-4 border-t border-slate-100 pt-4 text-xs font-semibold">
                    <span>舒展行距</span>
                    <input v-model="relaxedSpacing" type="checkbox" class="peer sr-only" />
                    <span class="relative h-5 w-9 rounded-full bg-slate-200 transition peer-checked:bg-[#54754b] after:absolute after:left-0.5 after:top-0.5 after:h-4 after:w-4 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-4"></span>
                  </label>
                </div>
              </div>
              <div ref="moreMenuEl" class="relative">
                <button type="button" class="toolbar-button" :class="{ 'is-active': showMoreMenu }" title="更多操作" aria-haspopup="menu" :aria-expanded="showMoreMenu" @click="toggleMoreMenu">
                  <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.6" /><circle cx="12" cy="12" r="1.6" /><circle cx="19" cy="12" r="1.6" /></svg>
                </button>
                <div v-if="showMoreMenu" class="more-menu" role="menu">
                  <div class="more-menu-field">
                    <CategorySelect variant="menu" label="分类" :model-value="currentArticle.categoryId || ''" :options="articleCategoryOptions" :disabled="mutationBusy" @change="onCategoryChange" />
                  </div>
                  <button type="button" role="menuitem" :disabled="mutationBusy" @click="openCurrentArticleInfo">编辑文章信息</button>
                  <button type="button" role="menuitem" :disabled="mutationBusy" @click="createCategory">新建分类</button>
                  <button type="button" role="menuitem" :disabled="mutationBusy || decisionPending" @click="openCategoryManager">类目管理</button>

                  <button type="button" role="menuitem" :disabled="isArticleLoading || !!articleLoadError || mutationBusy" @click="openEditor">修改正文</button>
                  <button type="button" role="menuitem" class="danger" :disabled="mutationBusy" @click="deleteCurrentArticle">删除文章</button>
                </div>
              </div>
            </div>
          </div>

          <div class="reader-stage" :class="{ 'has-outline': articleOutline.length && outlineOpen && !translationOpen, 'is-comparing': translationOpen }">
          <nav v-if="articleOutline.length && outlineOpen && !translationOpen" class="reader-outline" aria-label="本文目录"><header><h2>本文目录</h2><button type="button" @click="outlineOpen = false">收起</button></header><button v-for="item in articleOutline" :key="item.index" type="button" :class="{ 'outline-subheading': item.level === 3 }" @click="jumpToHeading(item.index)">{{ item.title }}</button></nav>
          <div ref="readerScroll" class="reader-scroll relative overflow-y-auto" @scroll="onReaderScroll" @click="onReaderClick">
            <article>
              <div class="article-body px-6 pb-20 pt-10 md:px-12 md:pb-28 md:pt-14" :class="{ 'has-no-cover': !currentArticle.imageUrl }">
                <div class="reader-measure" :class="measureClass" :style="{ fontSize: `${fontSize}px` }">
                <div class="mb-10 border-b pb-8" :class="articleBorderClass">
                  <h1 class="reader-display-title text-3xl font-bold leading-tight tracking-tight md:text-5xl">{{ currentArticle.title }}</h1>
                </div>

                <div class="reader-article-meta mb-9 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs">
                  <span class="flex items-center gap-1.5">
                    <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 7v5l3 2" /></svg>
                    约 {{ currentArticle.readingMinutes }} 分钟
                  </span>
                  <span>{{ currentArticle.statsEstimated ? '约 ' : '' }}{{ currentArticle.wordCount.toLocaleString() }} 字符</span>
                  <span v-if="currentArticle.author">{{ currentArticle.author }}</span>
                  <span v-if="currentArticle.categoryName">{{ currentArticle.categoryName }}</span>
                  <span>{{ currentArticle.name }}</span>
                </div>

                <div v-if="isArticleLoading" class="flex min-h-48 items-center justify-center gap-3 text-sm opacity-50">
                  <span class="h-5 w-5 animate-spin rounded-full border-2 border-current border-r-transparent"></span>
                  正在加载正文
                </div>
                <div v-else-if="articleLoadError" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-600">
                  {{ articleLoadError }}
                </div>
                <div
                  v-else
                  class="reading-content"
                  :class="{ 'relaxed-spacing': relaxedSpacing, 'is-cjk': isCjkArticle }"
                  v-html="renderedContent"
                ></div>

                <div v-if="!isArticleLoading && !articleLoadError" class="mt-16 border-t pt-10 text-center" :class="articleBorderClass">
                  <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-amber-100 text-[#456b43]">
                    <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg>
                  </span>
                  <p class="mt-4 font-serif text-xl font-semibold">已读完这篇文章</p>
                  <p class="mt-1 text-sm opacity-50">继续保持阅读的节奏</p>
                  <div class="mt-6 flex items-center justify-center gap-3">
                    <button type="button" class="rounded-xl border px-4 py-2 text-sm font-semibold transition hover:-translate-y-0.5" :class="articleBorderClass" @click="toggleFavorite(currentArticle)">{{ isFavorite(currentArticle) ? '取消收藏' : '收藏文章' }}</button>
                    <button type="button" class="reader-mark-done" @click="markArticlesRead([currentArticle.path])">标记已读</button>
                    <button v-if="hasNextArticle" type="button" class="rounded-xl bg-[#e9ede2] px-4 py-2 text-sm font-semibold text-[#294a34] shadow-lg shadow-amber-200 transition hover:-translate-y-0.5 hover:bg-[#dfe6d6]" @click="nextArticle">阅读下一篇</button>
                  </div>
                </div>
                </div>
              </div>
            </article>
          </div>
          <ArticleTranslationPanel v-if="translationOpen && currentArticle" :key="currentArticle.path" ref="translationPanel" :article-path="currentArticle.path" :target-lang="translationLang" @close="finishCloseTranslation" />
          </div>

          <div class="reader-footer relative z-20 flex items-center justify-between border-t px-4 py-3 text-xs md:px-5" :class="toolbarClass">
            <button type="button" class="nav-button" :disabled="!hasPrevArticle" @click="prevArticle">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m15 18-6-6 6-6" /></svg>
              <span class="hidden sm:inline">上一篇</span>
            </button>
            <button type="button" class="group flex min-w-16 flex-1 items-center justify-center px-4" title="点击回到顶部" @click="scrollToTop">
              <span class="font-semibold tabular-nums opacity-60">{{ currentProgressLabel }} · 阅读位置自动保存</span>
            </button>
            <button type="button" class="nav-button" :disabled="!hasNextArticle" @click="nextArticle">
              <span class="hidden sm:inline">下一篇</span>
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m9 18 6-6-6-6" /></svg>
            </button>
          </div>
        </template>

        <div v-else class="flex h-full min-h-[620px] flex-col items-center justify-center p-10 text-center text-slate-700">
          <span class="relative flex h-28 w-28 items-center justify-center rounded-full bg-[#e4e8dc] text-[#456b43]">
            <span class="absolute inset-3 rounded-full border border-amber-200"></span>
            <svg class="relative h-12 w-12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path stroke-linecap="round" stroke-linejoin="round" d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20M4 19.5A2.5 2.5 0 0 0 6.5 22H20V2H6.5A2.5 2.5 0 0 0 4 4.5v15Z" /></svg>
          </span>
          <h2 class="mt-6 font-serif text-2xl font-bold">挑一篇文章，开始阅读</h2>
          <p class="mt-2 max-w-sm text-sm leading-6 text-slate-400">阅读位置会自动保存在这台设备上，下次打开可以从上次的位置继续。</p>
          <button v-if="articles.length" type="button" class="mt-6 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-lg transition hover:-translate-y-0.5" @click="selectRandomArticle">随便读一篇</button>
        </div>
      </main>
    </div>
    <ArticleUploadDialog v-if="uploadDialogOpen" :categories="categories" :articles="articles" @close="uploadDialogOpen = false" @uploaded="loadArticles" />
    <Teleport to="body">
      <div v-if="editingArticle" class="article-edit-mask" @keydown.esc.stop="closeEditor">
        <form class="article-edit-dialog" role="dialog" aria-modal="true" aria-labelledby="article-edit-title" @submit.prevent="saveArticleEdit">
          <h2 id="article-edit-title">修改正文 · {{ editingArticle.title }}</h2>
          <p>支持 TXT / Markdown，保存后更新原文件。</p>
          <textarea ref="editorInput" v-model="editContent" :disabled="mutationBusy" aria-label="文章正文"></textarea>
          <p v-if="mutationError" role="alert">{{ mutationError }}</p>
          <div><button type="button" :disabled="mutationBusy || decisionPending" @click="closeEditor">取消</button><button type="submit" :disabled="mutationBusy || decisionPending">{{ mutationBusy ? '保存中…' : '保存修改' }}</button></div>
        </form>
      </div>
    </Teleport>
    <Teleport to="body">
      <div v-if="coverPinned && currentArticle?.imageUrl" class="cover-float" :style="coverFloatStyle">
        <header class="cover-float-bar" @pointerdown="startCoverDrag">
          <span>封面</span>
          <button type="button" @pointerdown.stop @click="coverPinned = false">关闭</button>
        </header>
        <img :src="currentArticle.imageUrl" :alt="`${currentArticle.title} 的封面`" draggable="false" />
        <span class="cover-float-resize" title="调整大小" @pointerdown.stop="startCoverResize"></span>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { createLatestRequest } from '../composables/latestRequest.js'
import { createArticleCache } from '../composables/articleCache.js'
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter, onBeforeRouteLeave } from 'vue-router'
import MarkdownIt from 'markdown-it'
import { anchorFromFraction, locateAnchor, readingRatio } from '../composables/articleAnchor.js'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'
import { useArticleReading } from '../composables/useArticleReading.js'
import { MEDIA_API_BASE } from '../api/client.js'
import CategorySelect from './CategorySelect.vue'
import ArticleCategoryManager from './ArticleCategoryManager.vue'
import ArticleLibrary from './ArticleLibrary.vue'
import { articleReaderOpen } from '../composables/articleWorkspace.js'
import ArticleUploadDialog from './ArticleUploadDialog.vue'
import { alertDialog, confirmDialog, promptDialog } from '../composables/appDialog.js'
import { createArticleVoice } from '../composables/articleVoice.js'

const ArticleTranslationPanel = defineAsyncComponent(() => import('./ArticleTranslationPanel.vue'))

const workspaceEl = ref(null)
useVisualHeight(workspaceEl)

const STORAGE_KEYS = { preferences: 'trave-map:reader-preferences' }

const md = new MarkdownIt({ html: false, breaks: true, linkify: true, typographer: true })
const API_BASE = MEDIA_API_BASE
const articles = ref([])
const categories = ref([])
const categoryManagerOpen = ref(false)
const libraryRef = ref(null)

function closeCategoryManager() {
  categoryManagerOpen.value = false
  nextTick(() => libraryRef.value?.focusSearch())
}

async function openCategoryManager() {
  closeReaderMenus()
  if (readerOpen.value && !await closeReader()) return
  categoryManagerOpen.value = true
}

function browseCategory(id) {
  activeCategory.value = id
  activeFilter.value = 'all'
  searchQuery.value = ''
  closeCategoryManager()
}

function refreshArticleSearch(article) {
  article.searchText = [article.title, article.name, article.path, article.folder, article.categoryName, article.author].filter(Boolean).join(' ').toLocaleLowerCase()
}

function syncCategories(nextCategories) {
  categories.value = nextCategories
  const names = new Map(nextCategories.map(item => [item.id, item.name]))
  for (const article of [...articles.value, ...(currentArticle.value ? [currentArticle.value] : [])]) {
    if (!names.has(article.categoryId)) article.categoryId = ''
    article.categoryName = names.get(article.categoryId) || ''
    refreshArticleSearch(article)
  }
  if (activeCategory.value && activeCategory.value !== '__none__' && !names.has(activeCategory.value)) activeCategory.value = ''
  contentMatches.value = {}
  refreshLibrarySearch()
}
const activeCategory = ref('')
const articleCategoryOptions = computed(() => [
  { value: '', label: '未分类' },
  ...categories.value.map((category) => ({ value: category.id, label: category.name }))
])
const currentArticle = ref(null)
const isLibraryLoading = ref(false)
const libraryError = ref('')
const uploadDialogOpen = ref(false)
const isArticleLoading = ref(false)
const articleLoadError = ref('')
const searchQuery = ref('')
const route = applyRouteQuery(searchQuery)
const router = useRouter()
const activeFilter = ref('all')
const sortMode = ref('recent')
const { progressByPath, favorites, recentPaths, syncError, refreshReading,
  queueReading, saveProgress, startReadingSync, stopReadingSync } = useArticleReading()
const readerTheme = ref('paper')
const fontSize = ref(18)
const fontFamily = ref('serif')
const contentWidth = ref('medium')
const relaxedSpacing = ref(true)
const readerOpen = articleReaderOpen
const chromeVisible = ref(true)
const liveRatio = ref(0)
const contentMatches = ref({})
const showAppearance = ref(false)
const showMoreMenu = ref(false)
const appearanceEl = ref(null)
const moreMenuEl = ref(null)
const readerScroll = ref(null)
const coverPinned = ref(false)
const coverFrame = ref({ x: 24, y: 88, width: 280, height: 420 })
const coverFloatStyle = computed(() => ({
  left: `${coverFrame.value.x}px`,
  top: `${coverFrame.value.y}px`,
  width: `${coverFrame.value.width}px`,
  height: `${coverFrame.value.height}px`
}))
const isSpeaking = ref(false)
const isSpeechPaused = ref(false)
const showVoice = ref(false)
const voiceEl = ref(null)
const {
  status: voiceStatus,
  message: voiceMessage,
  speakerId: voiceSpeakerId,
  instruct: voiceInstruct,
  speakers: voiceSpeakers,
  instructs: voiceInstructs,
  start: startVoiceSession,
  pause: pauseVoice,
  resume: resumeVoice,
  stop: stopVoice,
  reportError: reportVoiceError,
  loadSpeakers: loadVoiceSpeakers,
} = createArticleVoice()
const voiceActive = computed(() => ['loading', 'generating', 'playing', 'paused'].includes(voiceStatus.value))
const voiceBusy = computed(() => voiceStatus.value === 'loading' || voiceStatus.value === 'generating')
const voicePrimaryLabel = computed(() => {
  if (voiceStatus.value === 'playing') return '暂停'
  if (voiceStatus.value === 'paused') return '继续'
  if (voiceStatus.value === 'error') return '重试'
  return '开始'
})


let searchTimer = null
let searchAbort = null
let restoreLock = false
let chromeLockUntil = 0
let lastScrollTop = 0
let userAdjusted = false
let speechChunks = []
let speechChunkIndex = 0
let articleSelectionId = 0
let articleDisposed = false
const articleRequests = createLatestRequest()
const catalogController = new AbortController()
const bodyCache = createArticleCache()
const articleBody = ref('')
const translationOpen = ref(false)
const translationPanel = ref(null)
const translationMeta = ref({ suggestedLang: 'zh', targetLang: 'zh' })

const filters = [
  { value: 'all', label: '全部' },
  { value: 'reading', label: '在读' },
  { value: 'favorites', label: '收藏' },
  { value: 'finished', label: '已读' }
]
const themeOptions = [
  { value: 'light', label: '明亮', background: '#ffffff', color: '#334155' },
  { value: 'paper', label: '纸张', background: '#faf9f4', color: '#354032' },
  { value: 'dark', label: '夜间', background: '#172033', color: '#dbe4f0' }
]
const widthOptions = [
  { value: 'narrow', label: '窄' },
  { value: 'medium', label: '适中' },
  { value: 'wide', label: '宽' }
]
const fontOptions = [
  { value: 'serif', label: '宋体' },
  { value: 'sans', label: '黑体' }
]

function matchesCategory(article) {
  if (!activeCategory.value) return true
  if (activeCategory.value === '__none__') return !article.categoryId
  return article.categoryId === activeCategory.value
}

const visibleBaseArticles = computed(() => {
  const scoped = articles.value.filter(matchesCategory)
  if (activeFilter.value === 'favorites') return scoped.filter(isFavorite)
  if (activeFilter.value === 'reading') return scoped.filter(article => getProgress(article) > 0 && getProgress(article) < 95)
  if (activeFilter.value === 'finished') return scoped.filter(article => getProgress(article) >= 95)
  return scoped
})

const filteredArticles = computed(() => {
  const query = searchQuery.value.trim().toLocaleLowerCase()
  const matches = contentMatches.value
  const list = query
    ? visibleBaseArticles.value.filter(article => article.searchText.includes(query) || Object.prototype.hasOwnProperty.call(matches, article.path))
    : [...visibleBaseArticles.value]

  if (sortMode.value === 'title') return list.sort((a, b) => (a.folder || '').localeCompare(b.folder || '', 'zh') || a.title.localeCompare(b.title, 'zh'))
  if (sortMode.value === 'category') return list.sort((a, b) => categorySortKey(a).localeCompare(categorySortKey(b), 'zh') || a.title.localeCompare(b.title, 'zh'))
  if (sortMode.value === 'newest') return list.sort((a, b) => (b.mtime || 0) - (a.mtime || 0) || a.title.localeCompare(b.title, 'zh'))
  if (sortMode.value === 'progress') return list.sort((a, b) => getProgress(b) - getProgress(a))
  return list.sort((a, b) => recentRank(a) - recentRank(b) || a.title.localeCompare(b.title, 'zh'))
})

const continueArticle = computed(() => {
  if (searchQuery.value.trim()) return null
  return visibleBaseArticles.value
    .filter(article => getProgress(article) > 0 && getProgress(article) < 95)
    .sort((a, b) => recentRank(a) - recentRank(b))[0] || null
})

function categorySortKey(article) {
  return article.categoryName || '\uffff'
}

const readingQueue = ref([])
const currentArticleIndex = computed(() => readingQueue.value.findIndex(article => article.path === currentArticle.value?.path))
const hasPrevArticle = computed(() => currentArticleIndex.value > 0)
const hasNextArticle = computed(() => currentArticleIndex.value >= 0 && currentArticleIndex.value < readingQueue.value.length - 1)
const currentProgress = computed(() => liveRatio.value)
const currentProgressLabel = computed(() => `${Math.round(currentProgress.value)}%`)
const remainingMinutes = computed(() => {
  if (!currentArticle.value) return 0
  return Math.max(1, Math.ceil(currentArticle.value.readingMinutes * (1 - currentProgress.value / 100)))
})
const renderedContent = ref('')
const readerShellClass = computed(() => ({
  light: 'bg-white text-slate-800',
  paper: 'bg-[#faf9f4] text-[#354032]',
  dark: 'bg-[#172033] text-slate-200'
})[readerTheme.value])
const toolbarClass = computed(() => readerTheme.value === 'dark' ? 'border-white/10 bg-[#172033]/90' : 'border-black/5 bg-white/75')
const articleBorderClass = computed(() => readerTheme.value === 'dark' ? 'border-white/10' : 'border-black/10')
const measureClass = computed(() => ({ narrow: 'measure-narrow', medium: 'measure-medium', wide: 'measure-wide' })[contentWidth.value] || 'measure-medium')
const displayBody = computed(() => articleBody.value)
const isCjkArticle = computed(() => {
  const text = displayBody.value
  if (!text) return false
  const cjkCount = (text.match(/[\u3400-\u9fff]/g) || []).length
  return cjkCount >= 20 && cjkCount / text.length >= 0.15
})
const translationLang = computed(() => {
  const meta = translationMeta.value
  if (meta.status === 'ready' || meta.status === 'partial' || meta.status === 'running') return meta.targetLang || meta.suggestedLang || 'zh'
  return meta.suggestedLang || 'zh'
})
const translationLabel = computed(() => translationOpen.value ? '关闭对照' : translationLang.value === 'en' ? '译成英文' : '译成中文')
const translationShortLabel = computed(() => translationOpen.value ? '关闭对照' : '翻译')
const translationTitle = computed(() => translationOpen.value ? '关闭对照翻译' : '打开原文与译文对照编辑')

const speechButtonLabel = computed(() => isSpeaking.value && !isSpeechPaused.value ? '暂停' : isSpeechPaused.value ? '继续' : '朗读')
const speechButtonTitle = computed(() => `${speechButtonLabel.value}文章`)

const editingArticle = ref(null)
const editContent = ref('')
const editorInput = ref(null)
const mutationBusy = ref(false)
const decisionPending = ref(false)
function claimDecision() {
  if (decisionPending.value || mutationBusy.value) return false
  decisionPending.value = true
  return true
}
const mutationError = ref('')
function measureArticle(content) {
  const wordCount = content.replace(/\s/g, '').length
  const cjkCount = (content.match(/[\u3400-\u9fff]/g) || []).length
  const otherWords = (content.replace(/[\u3400-\u9fff]/g, ' ').match(/[A-Za-z0-9]+/g) || []).length
  const readingMinutes = Math.max(1, Math.floor((cjkCount + 399) / 400) + Math.floor((otherWords + 219) / 220))
  return { wordCount, readingMinutes, statsEstimated: false }
}

function applyExactStats(path, content) {
  const stats = measureArticle(content)
  const article = articles.value.find(item => item.path === path)
  if (article) Object.assign(article, stats)
  if (currentArticle.value?.path === path) Object.assign(currentArticle.value, stats)
}

function toggleAppearance() {
  showAppearance.value = !showAppearance.value
  if (showAppearance.value) {
    showMoreMenu.value = false
    showVoice.value = false
  }
}

function toggleMoreMenu() {
  showMoreMenu.value = !showMoreMenu.value
  if (showMoreMenu.value) {
    showAppearance.value = false
    showVoice.value = false
  }
}

function toggleVoice() {
  showVoice.value = !showVoice.value
  if (showVoice.value) {
    showAppearance.value = false
    showMoreMenu.value = false
    loadVoiceSpeakers()
  }
}

function startArticleVoice() {
  if (!currentArticle.value || isArticleLoading.value || articleLoadError.value) return
  stopReadAloud()
  const fileName = String(currentArticle.value.path || '').split(/[/\\]/).pop()
  if (fileName === 'Sea it, Say it, Sorted.txt') {
    reportVoiceError('这篇文章不能生成语音。')
    return
  }
  startVoiceSession(displayBody.value)
}

function onVoicePrimary() {
  if (voiceStatus.value === 'playing') pauseVoice()
  else if (voiceStatus.value === 'paused') resumeVoice()
  else startArticleVoice()
}

function closeReaderMenus() {
  showAppearance.value = false
  showMoreMenu.value = false
  showVoice.value = false
}

async function openEditor() {
  if (translationOpen.value && !await translationPanel.value?.requestClose()) return
  translationOpen.value = false
  closeReaderMenus()
  stopReadAloud()
  stopVoice()
  editingArticle.value = currentArticle.value
  editContent.value = articleBody.value
  mutationError.value = ''
  nextTick(() => editorInput.value?.focus())
}
async function closeEditor() {
  if (!claimDecision()) return
  try {
    if (editContent.value !== articleBody.value) {
      const accepted = await confirmDialog({
        title: '放弃修改',
        message: '正文尚未保存。关闭后，这次修改会丢失。',
        confirmText: '放弃修改',
        cancelText: '继续编辑',
        tone: 'danger'
      })
      if (!accepted) return
    }
    editingArticle.value = null
  } finally {
    decisionPending.value = false
  }
}
async function mutateArticle(path, method, content) {
  const response = await fetch(`${API_BASE}/api/articles/library/content/${encodeResourcePath(path)}`, {
    method, headers: { 'Content-Type': 'application/json' },
    ...(method === 'PUT' ? { body: JSON.stringify({ content }) } : {})
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || '操作失败，请重试')
}
async function saveArticleEdit() {
  if (!editingArticle.value || !claimDecision()) return
  const target = editingArticle.value
  try {
    const accepted = await confirmDialog({
      title: '保存修改',
      message: `将「${target.title}」的正文写回原文件。`,
      confirmText: '保存',
      cancelText: '取消'
    })
    if (!accepted || editingArticle.value?.path !== target.path) return
    mutationBusy.value = true
    mutationError.value = ''
    try {
      await mutateArticle(target.path, 'PUT', editContent.value)
      bodyCache.clear()
      articleBody.value = editContent.value
      renderedContent.value = md.render(editContent.value)
      editingArticle.value = null
      await loadArticles()
      currentArticle.value = articles.value.find(item => item.path === target.path) || target
      applyExactStats(target.path, editContent.value)
    } catch (error) { mutationError.value = error.message }
    finally { mutationBusy.value = false }
  } finally {
    decisionPending.value = false
  }
}
async function deleteCurrentArticle() {
  const target = currentArticle.value
  closeReaderMenus()
  if (!target || !claimDecision()) return
  try {
  const accepted = await confirmDialog({
    title: '删除文章',
    message: `永久删除「${target.title}」的文章文件、对应封面和译文。此操作不可撤销。`,
    confirmText: '删除',
    cancelText: '取消',
    tone: 'danger'
  })
  if (!accepted || currentArticle.value?.path !== target.path) return
  mutationBusy.value = true
  stopReadAloud()
  stopVoice()
  try {
    await mutateArticle(target.path, 'DELETE')
    translationOpen.value = false
    try { localStorage.removeItem('myhome:translation-draft:' + target.path) } catch { /* The article has already been deleted. */ }
    articleRequests.cancel()
    articleSelectionId++
    bodyCache.clear()
    articles.value = articles.value.filter(item => item.path !== target.path)
    currentArticle.value = null
    articleBody.value = renderedContent.value = ''
    isArticleLoading.value = false
    delete progressByPath.value[target.path]
    favorites.value = favorites.value.filter(path => path !== target.path)
    recentPaths.value = recentPaths.value.filter(path => path !== target.path)
    refreshReading()
    readerOpen.value = false
  } catch (error) {
    await alertDialog({ title: '删除失败', message: error.message })
  } finally { mutationBusy.value = false }
  } finally {
    decisionPending.value = false
  }
}

function applyEntry(path, entry) {
  const category = categories.value.find(item => item.id === (entry.categoryId || ''))
  const patch = {
    categoryId: entry.categoryId || '',
    categoryName: category?.name || '',
    title: entry.title || undefined
  }
  const article = articles.value.find(item => item.path === path)
  if (article) {
    article.categoryId = patch.categoryId
    article.categoryName = patch.categoryName
    if (entry.title) article.title = entry.title
    if (entry.author !== undefined) article.author = entry.author
    refreshArticleSearch(article)
  }
  if (currentArticle.value?.path === path) {
    currentArticle.value.categoryId = patch.categoryId
    currentArticle.value.categoryName = patch.categoryName
    if (entry.title) currentArticle.value.title = entry.title
    if (entry.author !== undefined) currentArticle.value.author = entry.author
    refreshArticleSearch(currentArticle.value)
  }
  refreshLibrarySearch()
}

function refreshLibrarySearch() {
  window.clearTimeout(searchTimer)
  searchAbort?.abort()
  contentMatches.value = {}
  const query = searchQuery.value.trim()
  if (query) searchTimer = window.setTimeout(() => runContentSearch(query), 300)
}

async function assignCategory(path, categoryId) {
  const response = await fetch(`${API_BASE}/api/articles/library/entry/${encodeResourcePath(path)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ categoryId })
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok || !data.success) throw new Error(data.detail || '分类保存失败')
  applyEntry(path, data.entry)
}

async function onCategoryChange(nextId) {
  const target = currentArticle.value
  if (!target) return
  const previous = target.categoryId || ''
  if (nextId === previous) return
  if (!claimDecision()) return
  closeReaderMenus()
  try {
    const nextName = categories.value.find((item) => item.id === nextId)?.name || '未分类'
    const accepted = await confirmDialog({
      title: '修改分类',
      message: `将「${target.title}」归入「${nextName}」。文件仍留在原处。`,
      confirmText: '保存分类',
      cancelText: '取消'
    })
    if (!accepted || currentArticle.value?.path !== target.path) return
    mutationBusy.value = true
    try {
      await assignCategory(target.path, nextId)
    } catch (error) {
      await alertDialog({ title: '分类保存失败', message: error.message })
    } finally {
      mutationBusy.value = false
    }
  } finally {
    decisionPending.value = false
  }
}

async function createCategory() {
  const target = currentArticle.value
  if (!claimDecision()) return
  closeReaderMenus()
  try {
  const name = await promptDialog({
    title: '新建分类',
    message: target ? `创建后会把「${target.title}」归入这个分类。文件仍留在原处。` : '分类只做逻辑归类，不会移动文件。',
    inputLabel: '分类名称',
    placeholder: '例如：随笔',
    confirmText: '创建',
    cancelText: '取消',
    maxLength: 40
  })
  if (!name) return
  mutationBusy.value = true
  try {
    const response = await fetch(`${API_BASE}/api/articles/library/categories`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name })
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok || !data.success) throw new Error(data.detail || '新建分类失败')
    categories.value = data.categories || []
    if (target && data.category?.id) {
      try {
        await assignCategory(target.path, data.category.id)
      } catch (error) {
        await alertDialog({ title: '分类已创建', message: `「${name}」已经保存，但这篇文章还没有归入该分类。${error.message}` })
      }
    }
  } catch (error) {
    await alertDialog({ title: '新建分类失败', message: error.message })
  } finally {
    mutationBusy.value = false
  }
  } finally {
    decisionPending.value = false
  }
}

const speechMode = ref('system')
const outlineOpen = ref(window.matchMedia('(min-width: 761px)').matches)
const articleOutline = computed(() => {
  if (!renderedContent.value) return []
  const doc = new DOMParser().parseFromString(renderedContent.value, 'text/html')
  return [...doc.querySelectorAll('h1,h2,h3')].map((el, index) => ({ index, level: Number(el.tagName.slice(1)), title: el.textContent }))
})
function jumpToHeading(index) {
  const container = readerScroll.value
  const target = container?.querySelectorAll('.reading-content :is(h1,h2,h3)')[index]
  if (!target || !container) return
  container.scrollTo({ top: target.getBoundingClientRect().top - container.getBoundingClientRect().top + container.scrollTop - 24, behavior: 'auto' })
  setChrome(true)
  if (window.innerWidth <= 760) outlineOpen.value = false
}
const libraryArticles = computed(() => filteredArticles.value.map(a => ({ ...a, snippet: contentMatches.value[a.path] || '' })))
const libraryFilters = computed(() => filters.map(f => ({ ...f, label: f.value === 'all' ? '全部文章' : f.label, count: filterCount(f.value) })))
function markArticlesRead(paths) {
  for (const path of paths) {
    const saved = progressByPath.value[path]
    progressByPath.value[path] = { ...(saved && typeof saved === 'object' ? saved : {}), furthest: 100, position: saved?.position || 0 }
  }
  queueReading({ finished: paths })
}
async function openCurrentArticleInfo() {
  const article = currentArticle.value
  if (!await closeReader()) return
  categoryManagerOpen.value = false
  await nextTick()
  libraryRef.value?.openInfo(article)
}

function encodeResourcePath(path) {
  return path.split('/').map(encodeURIComponent).join('/')
}

async function loadArticles() {
  if (isLibraryLoading.value) return
  isLibraryLoading.value = true
  libraryError.value = ''
  try {
    const response = await fetch(`${API_BASE}/api/articles/library/catalog`, { signal: catalogController.signal })
    const data = await response.json()
    if (!response.ok || !data.success) throw new Error(data.detail || '文章库加载失败')
    if (articleDisposed) return
    categories.value = data.categories || []
    articles.value = (data.articles || []).map(article => ({
      ...article,
      categoryId: article.categoryId || '',
      categoryName: article.categoryName || '',
      statsEstimated: article.statsEstimated === true,
      imageUrl: article.imagePath
        ? `${API_BASE}/api/articles/library/media/${encodeResourcePath(article.imagePath)}`
        : null
    }))
  } catch (error) {
    if (articleDisposed || error.name === 'AbortError') return
    articles.value = []
    libraryError.value = `无法读取文章库：${error.message}`
  } finally {
    isLibraryLoading.value = false
  }
}

async function selectArticle(article) {
  if (translationOpen.value && !await translationPanel.value?.requestClose()) return
  translationOpen.value = false
  if (!article || articleDisposed) return
  if (!readerOpen.value) {
    readingQueue.value = filteredArticles.value.length ? [...filteredArticles.value] : [...articles.value]
    if (!readingQueue.value.some(a => a.path === article.path)) readingQueue.value.unshift(article)
  }
  const request = articleRequests.start()
  const selectionId = ++articleSelectionId
  restoreLock = true
  stopReadAloud()
  stopVoice()
  currentArticle.value = article
  articleLoadError.value = ''
  closeReaderMenus()
  readerOpen.value = true
  chromeVisible.value = true
  if (!article.imageUrl) coverPinned.value = false
  userAdjusted = false
  lastScrollTop = 0
  liveRatio.value = getProgress(article)
  saveProgress()

  articleBody.value = ''
  renderedContent.value = ''
  translationMeta.value = { status: 'missing', suggestedLang: 'zh', targetLang: 'zh', done: 0, total: 0, error: '' }
  const cached = bodyCache.get(article.path)
  isArticleLoading.value = !cached
  try {
    let body = cached
    if (!body) {
      const response = await fetch(`${API_BASE}/api/articles/library/content/${encodeResourcePath(article.path)}`, { signal: request.signal })
      const data = await response.json()
      if (!request.isCurrent() || articleDisposed) return
      if (!response.ok || !data.success) throw new Error(data.detail || '正文加载失败')
      const content = data.content || ''
      body = { content, html: md.render(content) }
      bodyCache.set(article.path, body)
    }
    if (!request.isCurrent() || articleDisposed) return
    articleBody.value = body.content
    renderedContent.value = body.html
    applyExactStats(article.path, body.content)
    const suggestedLang = suggestedTranslationTarget(body.content)
    translationMeta.value = { ...translationMeta.value, suggestedLang, targetLang: suggestedLang }
  } catch (error) {
    if (request.isCurrent() && !articleDisposed && error.name !== 'AbortError') articleLoadError.value = `无法读取正文：${error.message}`
  } finally {
    if (request.isCurrent() && !articleDisposed) isArticleLoading.value = false
  }

  if (selectionId !== articleSelectionId) return
  if (articleLoadError.value) {
    restoreLock = false
    return
  }

  await nextTick()
  requestAnimationFrame(() => {
    if (articleDisposed || selectionId !== articleSelectionId) return
    if (!readerOpen.value) return
    restorePosition(article)
    recentPaths.value = [article.path, ...recentPaths.value.filter(path => path !== article.path)].slice(0, 100)
    const short = readerScroll.value && readerScroll.value.scrollHeight - readerScroll.value.clientHeight <= 8
    queueReading({ recent: [article.path], finished: short ? [article.path] : [] })
  })
}

function selectRandomArticle() {
  const pool = filteredArticles.value.length ? filteredArticles.value : articles.value
  if (!pool.length) return
  const alternatives = currentArticle.value && pool.length > 1 ? pool.filter(article => article.path !== currentArticle.value.path) : pool
  selectArticle(alternatives[Math.floor(Math.random() * alternatives.length)])
}

function prevArticle() {
  if (hasPrevArticle.value) selectArticle(readingQueue.value[currentArticleIndex.value - 1])
}

function nextArticle() {
  if (hasNextArticle.value) selectArticle(readingQueue.value[currentArticleIndex.value + 1])
}

const BLOCK_SELECTOR = 'p, h1, h2, h3, h4, h5, h6, li, pre, blockquote'

function suggestedTranslationTarget(text) {
  const cjk = (text.match(/[\u3400-\u9fff]/g) || []).length
  const latin = (text.match(/[A-Za-z]/g) || []).length
  if ((cjk >= 20 && cjk >= latin) || (cjk > latin && cjk > 0)) return 'en'
  return 'zh'
}

function captureLocated() {
  const { blocks } = measureBlocks()
  if (!blocks.length) return { index: 0, fraction: 0 }
  return locateAnchor(blocks, anchorAtScroll())
}

function scrollToLocated(located) {
  const container = readerScroll.value
  const { blocks } = measureBlocks()
  if (!container || !blocks.length || !located) return
  const chosen = blocks[Math.min(located.index, blocks.length - 1)]
  const rect = chosen.element.getBoundingClientRect()
  const containerRect = container.getBoundingClientRect()
  const top = rect.top - containerRect.top + container.scrollTop + (located.fraction || 0) * rect.height - 12
  container.scrollTop = Math.max(0, top)
}

async function onTranslationClick() {
  if (isArticleLoading.value || articleLoadError.value) return
  if (translationOpen.value) {
    if (await translationPanel.value?.requestClose()) await finishCloseTranslation()
  } else {
    const located = captureLocated()
    restoreLock = true
    closeReaderMenus()
    translationOpen.value = true
    setChrome(true)
    await nextTick()
    requestAnimationFrame(() => { scrollToLocated(located); restoreLock = false })
  }
}

async function finishCloseTranslation() {
  const located = captureLocated()
  restoreLock = true
  translationOpen.value = false
  await nextTick()
  requestAnimationFrame(() => { scrollToLocated(located); restoreLock = false })
}

function readingBlocks() {
  const root = readerScroll.value?.querySelector('.reading-content')
  if (!root) return []
  return [...root.querySelectorAll(BLOCK_SELECTOR)].filter(element => !element.querySelector(BLOCK_SELECTOR))
}

function measureBlocks() {
  const elements = readingBlocks()
  let offset = 0
  const blocks = elements.map(element => {
    const cached = Number(element.dataset.anchorLength)
    const length = cached > 0 ? cached : Math.max(1, (element.textContent || '').replace(/\s+/g, '').length || 1)
    if (!cached) {
      element.dataset.anchor = String(offset)
      element.dataset.anchorLength = String(length)
    }
    const start = Number(element.dataset.anchor)
    offset = start + length
    return { element, start, length }
  })
  return { blocks, total: offset }
}

function anchorAtScroll() {
  const container = readerScroll.value
  const { blocks } = measureBlocks()
  if (!container || !blocks.length) return 0
  const limit = container.getBoundingClientRect().top + 12
  let chosen = blocks[0]
  for (const block of blocks) {
    if (block.element.getBoundingClientRect().top <= limit) chosen = block
    else break
  }
  const rect = chosen.element.getBoundingClientRect()
  const fraction = rect.height > 0 ? Math.min(1, Math.max(0, (limit - rect.top) / rect.height)) : 0
  return anchorFromFraction(chosen.start, chosen.length, fraction)
}

function scrollToAnchor(anchor) {
  const container = readerScroll.value
  const { blocks } = measureBlocks()
  const located = locateAnchor(blocks, anchor)
  if (!container || !located) return
  const chosen = blocks[located.index]
  const rect = chosen.element.getBoundingClientRect()
  const containerRect = container.getBoundingClientRect()
  const top = rect.top - containerRect.top + container.scrollTop + located.fraction * rect.height - 12
  container.scrollTop = Math.max(0, top)
}

function commitProgress(path, anchor, furthestAnchor) {
  const { total } = measureBlocks()
  const container = readerScroll.value
  const maxScroll = container ? container.scrollHeight - container.clientHeight : 0
  const safeFurthest = Math.max(anchor, furthestAnchor || 0)
  const atEnd = maxScroll <= 8
  const furthest = Math.max(getProgress({ path }), atEnd ? 100 : readingRatio(safeFurthest, total))
  const position = atEnd ? 100 : readingRatio(anchor, total)
  progressByPath.value[path] = {
    anchor,
    furthestAnchor: atEnd ? Math.max(safeFurthest, total) : safeFurthest,
    furthest: Number(furthest.toFixed(1)),
    position: Number(position.toFixed(1))
  }
  if (currentArticle.value?.path === path) liveRatio.value = position
}

function restorePosition(article) {
  const container = readerScroll.value
  if (!container || !article) {
    restoreLock = false
    return
  }
  const saved = progressByPath.value[article.path]
  restoreLock = true
  chromeLockUntil = performance.now() + 280
  if (saved && Number.isFinite(saved.anchor)) {
    scrollToAnchor(saved.anchor)
    liveRatio.value = readingRatio(saved.anchor, measureBlocks().total)
  } else {
    const ratio = typeof saved === 'number' ? saved : saved?.position || 0
    const furthest = typeof saved === 'number' ? saved : saved?.furthest || ratio
    const maxScroll = Math.max(0, container.scrollHeight - container.clientHeight)
    container.scrollTop = maxScroll * (furthest / 100)
    const furthestAnchor = anchorAtScroll()
    container.scrollTop = maxScroll * (ratio / 100)
    commitProgress(article.path, anchorAtScroll(), furthestAnchor)
  }
  lastScrollTop = container.scrollTop
  requestAnimationFrame(() => { restoreLock = false })
}

function clampCover(value, min, max) {
  return Math.min(Math.max(value, min), Math.max(min, max))
}

function placeCoverFrame() {
  const width = 280
  const height = Math.min(460, Math.max(220, Math.round(window.innerHeight * 0.62)))
  coverFrame.value = {
    width,
    height,
    x: Math.max(8, window.innerWidth - width - 28),
    y: 88
  }
}

let coverFramePlaced = false

function toggleCoverPin() {
  if (!coverPinned.value && !coverFramePlaced) {
    placeCoverFrame()
    coverFramePlaced = true
  }
  coverPinned.value = !coverPinned.value
}

function startCoverDrag(event) {
  if (event.button !== 0 || event.target.closest('button')) return
  event.preventDefault()
  const pointerId = event.pointerId
  const handle = event.currentTarget
  handle.setPointerCapture(pointerId)
  const originX = coverFrame.value.x
  const originY = coverFrame.value.y
  const startX = event.clientX
  const startY = event.clientY
  const move = (pointer) => {
    if (pointer.pointerId !== pointerId) return
    const { width, height } = coverFrame.value
    coverFrame.value = {
      ...coverFrame.value,
      x: clampCover(originX + pointer.clientX - startX, 8, window.innerWidth - width - 8),
      y: clampCover(originY + pointer.clientY - startY, 8, window.innerHeight - Math.min(height, 48) - 8)
    }
  }
  const stop = (pointer) => {
    if (pointer.pointerId !== pointerId) return
    handle.removeEventListener('pointermove', move)
    handle.removeEventListener('pointerup', stop)
    handle.removeEventListener('pointercancel', stop)
  }
  handle.addEventListener('pointermove', move)
  handle.addEventListener('pointerup', stop)
  handle.addEventListener('pointercancel', stop)
}

function startCoverResize(event) {
  if (event.button !== 0) return
  event.preventDefault()
  const pointerId = event.pointerId
  const handle = event.currentTarget
  handle.setPointerCapture(pointerId)
  const origin = { ...coverFrame.value }
  const startX = event.clientX
  const startY = event.clientY
  const move = (pointer) => {
    if (pointer.pointerId !== pointerId) return
    coverFrame.value = {
      ...origin,
      width: clampCover(origin.width + pointer.clientX - startX, 180, window.innerWidth - origin.x - 8),
      height: clampCover(origin.height + pointer.clientY - startY, 160, window.innerHeight - origin.y - 8)
    }
  }
  const stop = (pointer) => {
    if (pointer.pointerId !== pointerId) return
    handle.removeEventListener('pointermove', move)
    handle.removeEventListener('pointerup', stop)
    handle.removeEventListener('pointercancel', stop)
  }
  handle.addEventListener('pointermove', move)
  handle.addEventListener('pointerup', stop)
  handle.addEventListener('pointercancel', stop)
}

function onCoverLoad() {
  const saved = progressByPath.value[currentArticle.value?.path]
  if (userAdjusted || !saved || !Number.isFinite(saved.anchor)) return
  restorePosition(currentArticle.value)
}

function setChrome(visible) {
  if (chromeVisible.value === visible) return
  chromeVisible.value = visible
  chromeLockUntil = performance.now() + 220
}

function onReaderScroll(event) {
  const target = event.target
  const delta = target.scrollTop - lastScrollTop
  if (!restoreLock && performance.now() > chromeLockUntil && Math.abs(delta) > 8) {
    userAdjusted = true
    if (translationOpen.value || showAppearance.value || showMoreMenu.value) setChrome(true)
    else if (delta > 0 && target.scrollTop > 48) setChrome(false)
    else if (delta < 0) setChrome(true)
  }
  lastScrollTop = target.scrollTop
  if (restoreLock || !currentArticle.value) return
  const previous = progressByPath.value[currentArticle.value.path]
  commitProgress(currentArticle.value.path, anchorAtScroll(), previous?.furthestAnchor || 0)
  const path = currentArticle.value.path
  queueReading({ progress: { [path]: progressByPath.value[path] }, recent: [path] }, 500)
}

function onReaderClick(event) {
  if (translationOpen.value) return
  if (event.target.closest('a, button, input, textarea, label, summary')) return
  if (window.getSelection?.()?.toString()) return
  setChrome(!chromeVisible.value)
}

function scrollToTop() {
  readerScroll.value?.scrollTo({ top: 0, behavior: 'smooth' })
}

function getProgress(article) {
  const saved = progressByPath.value[article.path]
  return typeof saved === 'number' ? saved : saved?.furthest || 0
}


function isFavorite(article) {
  return Boolean(article && favorites.value.includes(article.path))
}

function toggleFavorite(article) {
  if (!article) return
  favorites.value = isFavorite(article)
    ? favorites.value.filter(path => path !== article.path)
    : [article.path, ...favorites.value]
  queueReading({ favorites: { [article.path]: isFavorite(article) } })
}

function filterCount(filter) {
  if (filter === 'favorites') return articles.value.filter(isFavorite).length
  if (filter === 'reading') return articles.value.filter(article => getProgress(article) > 0 && getProgress(article) < 95).length
  if (filter === 'finished') return articles.value.filter(article => getProgress(article) >= 95).length
  return articles.value.length
}

function recentRank(article) {
  const index = recentPaths.value.indexOf(article.path)
  return index === -1 ? Number.MAX_SAFE_INTEGER : index
}

function openArticleUpload() {
  if (isLibraryLoading.value) return
  uploadDialogOpen.value = true
}

function resetFilters() {
  activeCategory.value = ''
  searchQuery.value = ''
  activeFilter.value = 'all'
}

function parseStored(key, fallback) {
  try {
    const value = JSON.parse(localStorage.getItem(key))
    return value ?? fallback
  } catch {
    return fallback
  }
}

function buildSpeechChunks(text) {
  const parts = text.split(/(?<=[。！？.!?])|\n+/).map(part => part.trim()).filter(Boolean)
  const chunks = []
  let buffer = ''
  for (const part of parts) {
    if (`${buffer}${part}`.length > 700 && buffer) {
      chunks.push(buffer)
      buffer = part
    } else {
      buffer += part
    }
  }
  if (buffer) chunks.push(buffer)
  return chunks
}

function toggleReadAloud() {
  if (!('speechSynthesis' in window) || !currentArticle.value) return
  stopVoice()
  if (isSpeaking.value) {
    if (isSpeechPaused.value) {
      window.speechSynthesis.resume()
      isSpeechPaused.value = false
    } else {
      window.speechSynthesis.pause()
      isSpeechPaused.value = true
    }
    return
  }

  speechChunks = buildSpeechChunks(displayBody.value)
  speechChunkIndex = 0
  isSpeaking.value = true
  isSpeechPaused.value = false
  speakNextChunk()
}

function speakNextChunk() {
  if (!isSpeaking.value || speechChunkIndex >= speechChunks.length) {
    stopReadAloud()
    return
  }
  const utterance = new SpeechSynthesisUtterance(speechChunks[speechChunkIndex])
  utterance.lang = /[\u3400-\u9fff]/.test(speechChunks[speechChunkIndex]) ? 'zh-CN' : 'en-US'
  utterance.rate = 1
  utterance.onend = () => {
    speechChunkIndex += 1
    speakNextChunk()
  }
  utterance.onerror = stopReadAloud
  window.speechSynthesis.speak(utterance)
}

function stopReadAloud() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  isSpeaking.value = false
  isSpeechPaused.value = false
  speechChunks = []
  speechChunkIndex = 0
}

async function closeReader() {
  if (translationOpen.value && !await translationPanel.value?.requestClose()) return false
  translationOpen.value = false
  stopReadAloud()
  stopVoice()
  closeReaderMenus()
  coverPinned.value = false
  saveProgress()
  readerOpen.value = false
  if (typeof route.query.path === 'string') {
    const query = { ...route.query }
    delete query.path
    router.replace({ query })
  }
  return true
}

async function onKeydown(event) {
  if (editingArticle.value || uploadDialogOpen.value || document.querySelector('.article-info-panel')?.getClientRects().length) return
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    if (!await closeReader()) return
    categoryManagerOpen.value = false
    nextTick(() => libraryRef.value?.focusSearch())
  }
  if (event.key === 'Escape') {
    if (translationOpen.value) {
      if (document.activeElement?.closest('.translation-panel')) return
      await onTranslationClick()
      return
    }
    if (coverPinned.value) {
      coverPinned.value = false
      return
    }
    if (showMoreMenu.value || showAppearance.value || showVoice.value) {
      closeReaderMenus()
      return
    }
    if (readerOpen.value) closeReader()
  }
}

function onDocumentPointerDown(event) {
  if (showMoreMenu.value && moreMenuEl.value && !moreMenuEl.value.contains(event.target)) showMoreMenu.value = false
  if (showAppearance.value && appearanceEl.value && !appearanceEl.value.contains(event.target)) showAppearance.value = false
  if (showVoice.value && voiceEl.value && !voiceEl.value.contains(event.target)) showVoice.value = false
}

watch([readerTheme, fontSize, fontFamily, contentWidth, relaxedSpacing], async () => {
  localStorage.setItem(STORAGE_KEYS.preferences, JSON.stringify({
    theme: readerTheme.value,
    fontSize: fontSize.value,
    fontFamily: fontFamily.value,
    width: contentWidth.value,
    relaxedSpacing: relaxedSpacing.value
  }))
})

watch([fontSize, fontFamily, contentWidth, relaxedSpacing], async () => {
  const article = currentArticle.value
  const anchor = progressByPath.value[article?.path]?.anchor
  if (!article || !Number.isFinite(anchor)) return
  await nextTick()
  restoreLock = true
  chromeLockUntil = performance.now() + 280
  requestAnimationFrame(() => {
    scrollToAnchor(anchor)
    lastScrollTop = readerScroll.value?.scrollTop || 0
    requestAnimationFrame(() => { restoreLock = false })
  })
})

watch(() => route.query.path, (path) => {
  if (typeof path !== 'string' || !path) return
  const article = articles.value.find(item => item.path === path)
  if (article && currentArticle.value?.path !== path) selectArticle(article)
})

watch(searchQuery, (value) => {
  window.clearTimeout(searchTimer)
  const query = value.trim()
  if (!query) {
    searchAbort?.abort()
    contentMatches.value = {}
    return
  }
  searchTimer = window.setTimeout(() => { runContentSearch(query) }, 300)
})

async function runContentSearch(query) {
  searchAbort?.abort()
  const controller = new AbortController()
  searchAbort = controller
  try {
    const response = await fetch(`${API_BASE}/api/articles/library/search?q=${encodeURIComponent(query)}`, { signal: controller.signal })
    const data = await response.json()
    if (controller.signal.aborted || searchQuery.value.trim() !== query) return
    if (!response.ok || !data.success) return
    contentMatches.value = Object.fromEntries((data.matches || []).map(match => [match.path, match.snippet || '']))
  } catch (error) {
    if (error.name !== 'AbortError') contentMatches.value = {}
  }
}

onBeforeRouteLeave(async () => !translationOpen.value || await translationPanel.value?.requestClose())

onMounted(async () => {
  const preferences = parseStored(STORAGE_KEYS.preferences, {})
  readerTheme.value = preferences.theme || 'paper'
  fontSize.value = preferences.fontSize || 18
  fontFamily.value = preferences.fontFamily === 'sans' ? 'sans' : 'serif'
  contentWidth.value = preferences.width || 'medium'
  relaxedSpacing.value = preferences.relaxedSpacing ?? true

  await startReadingSync()
  if (articleDisposed) return
  await loadArticles()
  if (articleDisposed) return
  const requestedPath = typeof route.query.path === 'string' ? route.query.path : ''
  const requested = articles.value.find((article) => article.path === requestedPath)
  if (requested) await selectArticle(requested)
  if (!articleDisposed) {
    window.addEventListener('keydown', onKeydown)
    document.addEventListener('pointerdown', onDocumentPointerDown)
  }
})

onBeforeUnmount(() => {
  readerOpen.value = false
  articleDisposed = true
  articleSelectionId++
  articleRequests.cancel()
  catalogController.abort()
  bodyCache.clear()
  articleBody.value = ''
  renderedContent.value = '' 
  window.clearTimeout(searchTimer)
  searchAbort?.abort()
  stopReadingSync()
  stopReadAloud()
  stopVoice()
  window.removeEventListener('keydown', onKeydown)
  document.removeEventListener('pointerdown', onDocumentPointerDown)
})
</script>

<style scoped>
.category-manage-button { min-height: 34px; padding: 4px 10px; border: 1px solid #cbd5c1; border-radius: 6px; color: #34563e; font-size: 12px; font-weight: 600; background: #faf9f4; }
.category-manage-button:hover:not(:disabled) { background: #e7eee0; }
.category-manage-button:focus-visible { outline: 2px solid #54754b; outline-offset: 3px; }
.category-manage-button:disabled { opacity: .5; cursor: not-allowed; }
.reading-sync-error { position: fixed; z-index: 1000; bottom: 16px; left: 50%; transform: translateX(-50%); width: max-content; max-width: 92vw; padding: 10px 16px; background: #fff6ed; color: #842e16; border: 1px solid #e9b79c; border-radius: 8px; font-size: 14px; }
.reading-sync-error button { margin-left: 8px; text-decoration: underline; }
.article-workspace {
  --chrome: 3.25rem;
  display: flex;
  flex-direction: column;
  min-height: 580px;
  height: max(580px, var(--visual-height, 100dvh));
  background: transparent;
}


.reader-layout,
.library-panel,
.reader-shell {
  min-height: 0;
}

.reader-layout {
  display: flex;
  flex: 1 1 auto;
  height: 100%;
  min-height: 0;
}

.library-panel,
.reader-shell {
  flex: 1 1 auto;
  width: 100%;
  height: 100%;
}

@media (min-width: 1024px) {
  .reader-layout,
  .library-panel,
  .reader-shell {
    height: 100%;
    max-height: none;
  }
}

.is-focus-mode .reader-layout,
.is-focus-mode .reader-shell {
  height: calc(var(--visual-height, 100dvh) - 2rem);
  max-height: none;
}

.article-workspace.is-focus-mode {
  position: fixed;
  inset: 0;
  z-index: 60;
  overflow: hidden;
  background: #f4f5f2;
  padding: 1rem;
}

.article-workspace.is-focus-mode.theme-paper {
  background: #f2f1eb;
}

.article-workspace.is-focus-mode.theme-dark {
  background: #101820;
}

.reader-shell {
  --reader-font: ui-serif, Georgia, Cambria, "Times New Roman", "Noto Serif SC", "Songti SC", "SimSun", serif;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
}

.reader-shell.chrome-hidden .reader-toolbar,
.reader-shell.chrome-hidden .reader-footer {
  height: 0;
  min-height: 0;
  padding-top: 0;
  padding-bottom: 0;
  border-width: 0;
  opacity: 0;
  overflow: hidden;
  pointer-events: none;
}

.reader-shell.font-sans {
  --reader-font: ui-sans-serif, "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", "Microsoft YaHei", sans-serif;
}

.reader-stage {
  position: relative;
  min-height: 0;
  min-width: 0;
}

.reader-stage .reader-scroll {
  height: 100%;
}

.cover-float {
  position: fixed;
  z-index: 80;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid #d5dccb;
  border-radius: 10px;
  background: #f7f6f1;
  box-shadow: 0 18px 40px rgb(24 37 27 / 22%);
}

.cover-float-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 36px;
  padding: 0 8px 0 12px;
  cursor: grab;
  touch-action: none;
  user-select: none;
  color: #294a34;
  font-size: 12px;
  font-weight: 700;
}

.cover-float-bar:active { cursor: grabbing; }

.cover-float-bar button {
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #54754b;
  padding: 4px 8px;
  font-size: 12px;
  font-weight: 650;
}

.cover-float-bar button:hover { background: #e7eee0; }

.cover-float img {
  min-height: 0;
  flex: 1;
  width: 100%;
  object-fit: contain;
  background: #e4e8dc;
}

.cover-float-resize {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 18px;
  height: 18px;
  cursor: nwse-resize;
  touch-action: none;
}

.cover-float-resize::before {
  content: "";
  position: absolute;
  right: 4px;
  bottom: 4px;
  width: 8px;
  height: 8px;
  border-right: 2px solid #54754b;
  border-bottom: 2px solid #54754b;
}

.reader-scroll {
  min-height: 0;
}

.cover-wrap {
  height: clamp(280px, 42vh, 480px);
}

.icon-button,
.toolbar-button,
.nav-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
  border-radius: 0.75rem;
  color: inherit;
  font-size: 0.75rem;
  font-weight: 650;
  transition: background-color 160ms ease, color 160ms ease, opacity 160ms ease;
}

.icon-button {
  height: 2.625rem;
  width: 2.625rem;
  border: 1px solid #e2e8f0;
  color: #64748b;
}

.upload-button {
  width: auto;
  padding: 0 0.75rem;
}

.icon-button:disabled {
  opacity: 0.45;
  cursor: default;
}

.icon-button:hover {
  border-color: #fcd34d;
  background: #fffbeb;
  color: #d97706;
}

.toolbar-button {
  min-height: 2.25rem;
  padding: 0.45rem 0.65rem;
  opacity: 0.64;
}

.toolbar-button:hover,
.toolbar-button.is-active {
  background: rgb(245 158 11 / 0.12);
  color: #d97706;
  opacity: 1;
}

.nav-button {
  min-height: 2rem;
  padding: 0.35rem 0.65rem;
  opacity: 0.65;
}

.nav-button:hover:not(:disabled) {
  background: rgb(245 158 11 / 0.12);
  color: #d97706;
  opacity: 1;
}

.nav-button:disabled {
  cursor: not-allowed;
  opacity: 0.25;
}

.reader-measure {
  width: min(100%, 36em);
  margin-inline: auto;
}

.reader-measure.measure-narrow { width: min(100%, 28em); }
.reader-measure.measure-wide { width: min(100%, 46em); }

.reader-display-title,
.reading-content,
.reading-content :deep(h1),
.reading-content :deep(h2),
.reading-content :deep(h3) {
  font-family: var(--reader-font);
}

.reading-content {
  line-height: 1.85;
  letter-spacing: 0.012em;
  overflow-wrap: anywhere;
}

.reading-content.relaxed-spacing {
  line-height: 2.05;
  letter-spacing: 0.025em;
}

.reading-content :deep(p) {
  margin: 0 0 1.4em;
}

.reading-content :deep(h1),
.reading-content :deep(h2),
.reading-content :deep(h3) {
  margin: 1.8em 0 0.75em;
  font-weight: 750;
  line-height: 1.35;
}

.reading-content :deep(h1) { font-size: 1.8em; }
.reading-content :deep(h2) { font-size: 1.45em; }
.reading-content :deep(h3) { font-size: 1.2em; }

.reading-content.is-cjk :deep(p) {
  text-indent: 2em;
}

.reading-content.is-cjk :deep(li p),
.reading-content.is-cjk :deep(blockquote p),
.reading-content.is-cjk :deep(p:has(img)) {
  text-indent: 0;
}

.reading-content :deep(blockquote) {
  margin: 1.8em 0;
  border-left: 3px solid #54754b;
  padding: 0.25em 0 0.25em 1.25em;
  font-style: italic;
  opacity: 0.9;
}

.theme-dark .reading-content :deep(blockquote) {
  border-left-color: #8eae86;
}

.reading-content :deep(a) {
  color: #2f6b45;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.theme-dark .reading-content :deep(a) {
  color: #c5d7bf;
}

.reading-content :deep(strong) {
  font-weight: 750;
}

.reading-content :deep(ul),
.reading-content :deep(ol) {
  margin: 1.2em 0;
  padding-left: 1.6em;
}

.reading-content :deep(ul) { list-style: disc; }
.reading-content :deep(ol) { list-style: decimal; }

.reading-content :deep(code) {
  border-radius: 0.35em;
  background: rgb(148 163 184 / 0.16);
  padding: 0.12em 0.35em;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.88em;
}

.reading-content :deep(pre) {
  margin: 1.6em 0;
  overflow-x: auto;
  border-radius: 1rem;
  background: #111827;
  padding: 1.25rem;
  color: #e5e7eb;
  line-height: 1.65;
}

.reading-content :deep(pre code) {
  background: transparent;
  padding: 0;
}

.article-list,
.reader-scroll {
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.article-list::-webkit-scrollbar,
.reader-scroll::-webkit-scrollbar {
  width: 6px;
}

.article-list::-webkit-scrollbar-track,
.reader-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.article-list::-webkit-scrollbar-thumb,
.reader-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: #cbd5e1;
}

@media (max-width: 1023px) {
  .article-workspace {
    min-height: 0;
    height: calc(var(--visual-height, 100dvh) - 4rem);
  }

  .library-panel,
  .reader-shell {
    height: 100%;
    max-height: none;
    min-height: 0;
  }
}

@media (max-width: 639px) {
  .appearance-popover,
  .voice-popover,
  .more-menu {
    position: fixed;
    left: 1rem;
    right: 1rem;
    top: auto;
    bottom: 1rem;
    width: auto;
  }
}

.more-menu {
  position: absolute;
  right: 0;
  top: 3rem;
  z-index: 40;
  width: 11rem;
  padding: 6px;
  border: 1px solid #dce0d2;
  border-radius: 10px;
  background: #fffef9;
  box-shadow: 0 16px 40px rgb(24 37 27 / 12%);
}

.more-menu button {
  display: flex;
  width: 100%;
  padding: 8px 10px;
  border-radius: 6px;
  text-align: left;
  font-size: 13px;
  font-weight: 600;
  color: #294a34;
}

.more-menu button:hover:not(:disabled) {
  background: #e9ece1;
}

.more-menu button.danger {
  color: #9f3a32;
}

.more-menu-field {
  padding: 4px;
}

.more-menu button:disabled {
  opacity: 0.4;
}

.continue-card {
  display: grid;
  width: 100%;
  grid-template-columns: 1fr auto;
  gap: 2px 12px;
  margin: 0;
  padding: 12px;
  border: 1px solid #d1dcc6;
  border-radius: 8px;
  background: #e7eee0;
  text-align: left;
}

.continue-card span,
.folder-label {
  color: #54754b;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.continue-card strong {
  grid-column: 1;
  color: #294a34;
  font-size: 14px;
  line-height: 1.4;
}

.continue-card em {
  grid-row: 1 / span 2;
  grid-column: 2;
  align-self: center;
  color: #34563e;
  font-style: normal;
  font-weight: 700;
}

.folder-label {
  padding: 10px 12px 2px;
}

@media (max-width: 639px) {
  .more-menu {
    position: fixed;
    left: 1rem;
    right: 1rem;
    top: auto;
    bottom: 1rem;
    width: auto;
  }
}

/* Quiet library chrome; reader theme controls still own the article surface. */
.reader-layout { gap: 0; }
.library-panel { border: 0; border-radius: 0; background: #f2f1eb; box-shadow: none; backdrop-filter: none; }
.library-panel > div { width: 100%; }
.library-panel > div:first-child { border-color: #e1e3d8; padding: 22px 16px 14px; }
.library-panel input[type='search'] { border-radius: 7px; background: #faf9f4; border-color: #d9ddcf; }
.library-panel input[type='search']:focus { border-color: #54754b; box-shadow: 0 0 0 3px #34563e12; }
.reader-shell { border: 0; border-radius: 0; box-shadow: none; }
.reader-toolbar { min-height: 62px; backdrop-filter: none; }
.icon-button, .toolbar-button, .nav-button { border-radius: 6px; font-size: 13px; }
.icon-button:hover, .toolbar-button:hover, .toolbar-button.is-active { background: #54754b18; color: #54754b; border-color: #a0b392; }
.appearance-popover,
.voice-popover { border-radius: 10px; background: #fffef9; border-color: #dce0d2; }
.voice-popover {
  position: absolute;
  right: 0;
  top: 3rem;
  z-index: 40;
  width: 18rem;
  padding: 1rem;
  border: 1px solid #dce0d2;
  box-shadow: 0 18px 40px rgb(24 37 27 / 0.12);
}
.voice-select {
  width: 100%;
  margin-top: 0.4rem;
  border: 1px solid #d5dccb;
  border-radius: 0.7rem;
  background: white;
  padding: 0.45rem 0.7rem;
  color: #334155;
  font-size: 0.8rem;
}
.voice-chip {
  border-radius: 999px;
  background: #eef1e8;
  padding: 0.3rem 0.65rem;
  color: #5d6b60;
  font-size: 0.7rem;
  font-weight: 650;
}
.voice-chip.is-on { background: #34563e; color: white; }
.voice-chip:disabled,
.voice-select:disabled { opacity: 0.55; }
.voice-status { margin-top: 0.8rem; color: #66756a; font-size: 0.75rem; line-height: 1.5; }
.voice-status.is-error { color: #9f3a32; }
.voice-actions { display: flex; gap: 0.5rem; margin-top: 0.85rem; }
.voice-actions button {
  border: 1px solid #c5d0bc;
  border-radius: 0.7rem;
  padding: 0.4rem 0.8rem;
  color: #34563e;
  font-size: 0.75rem;
  font-weight: 700;
}
.voice-actions button:first-child { background: #34563e; color: white; }
.voice-actions button:disabled { opacity: 0.45; }
.cover-wrap { height: clamp(220px, 32vh, 360px); }
.article-workspace :is(button, select, input):focus-visible { outline: 2px solid #54754b; outline-offset: 3px; }
@media (min-width: 1024px) {
  .reader-layout, .library-panel, .reader-shell { min-height: 0; }
}
@media (max-width: 1023px) {
  .article-workspace { height: calc(var(--visual-height, 100dvh) - 4rem); min-height: 0; }
  .reader-layout, .reader-shell, .library-panel { height: 100%; min-height: 0; max-height: none; }
}
.article-edit-mask { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; padding: 20px; background: #18251b70; }
.article-edit-dialog { display: flex; flex-direction: column; gap: 14px; width: min(880px, 100%); height: min(760px, 90dvh); padding: 24px; border-radius: 12px; background: #faf9f4; color: #294a34; }
.article-edit-dialog h2 { font-size: 18px; font-weight: 600; }
.article-edit-dialog p { font-size: 13px; }
.article-edit-dialog textarea { flex: 1; min-height: 0; padding: 14px; border: 1px solid #cbd5c1; border-radius: 6px; background: white; color: #26342a; font: 15px/1.8 monospace; resize: none; }
.article-edit-dialog > div { display: flex; justify-content: flex-end; gap: 12px; }
.article-edit-dialog button { padding: 8px 16px; border: 1px solid #a8b69b; border-radius: 6px; }
.article-edit-dialog button[type=submit] { background: #34563e; color: white; }
.article-edit-dialog button:disabled { opacity: .5; }
.article-body :deep(img) { display: block; max-width: 100%; height: auto; }

/* Approved article workspace: quiet library, independent reading surface. */
.library-panel { display: flex; flex-direction: column; min-width: 0; overflow: hidden; }
.article-workspace { min-height: 0; height: var(--visual-height, 100dvh); }
.article-workspace.is-reading { height: 100dvh; }
.reader-shell { --reader-bg: #faf9f4; border: 0; border-radius: 0; box-shadow: none; }
.theme-light .reader-shell { --reader-bg: #fff; }
.theme-dark .reader-shell { --reader-bg: #172033; }
.reader-toolbar { background: var(--reader-bg); min-height: 68px; backdrop-filter: none; padding: 12px 24px; }
.reader-toolbar > div:last-child { flex-wrap: wrap; }
.reader-stage.has-outline { display: grid; grid-template-columns: 210px minmax(0,1fr); }
.reader-outline { min-height: 0; overflow-y: auto; padding: 28px 18px; border-right: 1px solid #7f8c792e; background: var(--reader-bg); }
.reader-outline header { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 18px; }
.reader-outline h2 { font-size: 13px; font-weight: 600; }
.reader-outline button { display: block; padding: 9px 4px; width: 100%; text-align: left; font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; border-radius: 5px; }
.reader-outline header button { width: auto; font-size: 12px; }
.reader-outline button:hover { background: #7f8c791c; }
.reader-outline .outline-subheading { padding-left: 16px; }
.reader-stage .reader-scroll { min-width: 0; }
.reader-display-title { font-family: var(--reader-font); font-size: clamp(30px, 3.2vw, 44px); line-height: 1.5; font-weight: 600; letter-spacing: -.02em; }
.article-body { padding: 48px 40px 80px; }
.reader-measure { width: min(100%, 42rem); }
.reader-measure.measure-narrow { width: min(100%, 32rem); }
.reader-measure.measure-wide { width: min(100%, 50rem); }
.reader-footer { background: var(--reader-bg); }
.reader-article-meta { color: #63705e; }
.theme-dark .reader-article-meta { color: #b6c2b1; }
.reader-mark-done { border: 1px solid #a8b69b; padding: 8px 16px; border-radius: 6px; font-size: 14px; }
.voice-mode-label { display: block; font-size: 12px; margin: 12px 0 6px; }
@media (max-width: 760px) {
  .reader-toolbar { padding: 10px 12px; gap: 10px; }
  .reader-toolbar > div:last-child { gap: 5px; }
  .reader-stage.has-outline { display: block; }
  .reader-outline { position: absolute; z-index: 20; inset: 0 auto 0 0; width: min(280px, 86%); border-right: 1px solid #a8b69b; }
  .article-body { padding: 32px 20px 60px; }
  .reader-display-title { font-size: 30px; }
  .voice-popover, .appearance-popover { position: fixed; left: 12px; right: 12px; top: auto; bottom: 16px; width: auto; max-height: 70dvh; overflow: auto; }
}
@media (prefers-reduced-motion: reduce) { .article-workspace *, .cover-float { scroll-behavior: auto !important; transition: none !important; animation: none !important; } }

/* Keep the original reading DOM mounted while the independent translation editor opens. */
.reader-stage.is-comparing { display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); }
.reader-stage.is-comparing .article-body { padding: 32px 28px 60px; }
.reader-stage.is-comparing .reader-display-title { font-size: 30px; }
.reader-stage.is-comparing .reader-scroll { border-right: 0; }
.reader-stage.is-comparing .reader-scroll::before { content: '原文'; display: block; position: sticky; top: 0; z-index: 5; padding: 14px 28px; border-bottom: 1px solid #7f8c7930; background: var(--reader-bg); font-size: 14px; font-weight: 600; }
@media (max-width:760px) {
  .reader-stage.is-comparing { grid-template-columns: minmax(0,1fr); grid-template-rows: minmax(0,1fr) minmax(0,1.2fr); }
  .reader-stage.is-comparing .article-body { padding: 24px 20px 40px; }
  .reader-stage.is-comparing .reader-scroll::before { padding: 10px 20px; }
}
</style>
