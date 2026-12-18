<template>
  <div
    class="shell"
    :class="{
      'shell--collapsed': collapsed,
      'shell--quest': isQuest,
      'shell--booklight': isBooklight,
      'shell--novel': isNovel,
      'shell--prompts': route.name === 'prompts',
      'shell--compact-nav': ['rss', 'prompts', 'choiceWheel'].includes(route.name),
      'shell--images': route.name === 'images' || route.name === 'comics',
      'shell--links': route.path.startsWith('/links'),
      'shell--video': ['video', 'videoQuizPuzzle', 'spotDifferences', 'waterSort', 'brainQuiz', 'guoxueQuiz', 'memoryMatch'].includes(route.name),
      'shell--articles': route.path === '/articles',
      'shell--immersive': isBooklightReader || (route.name === 'articles' && articleReaderOpen),
      'shell--audio-bar': currentAudio && route.name !== 'audio',
    }"
  >
    <aside class="shell-sidebar">
      <div class="shell-brand">
        <RouterLink to="/home" class="shell-brand-home" title="回家">
          <span class="shell-brand-mark">T</span>
          <div v-show="!collapsed" class="shell-brand-copy">
            <strong>{{ brandTitle }}</strong>
            <small>{{ brandSubtitle }}</small>
          </div>
        </RouterLink>
        <button
          type="button"
          class="shell-collapse-btn"
          :title="collapsed ? '展开菜单' : '收起菜单'"
          :aria-pressed="collapsed"
          @click="toggleCollapsed"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2">
            <path v-if="collapsed" stroke-linecap="round" d="M9 6l6 6-6 6" />
            <path v-else stroke-linecap="round" d="M15 6l-6 6 6 6" />
          </svg>
        </button>
      </div>

      <button
        type="button"
        class="shell-search-btn"
        :title="`全局搜索（${searchShortcut}）`"
        aria-label="全局搜索"
        aria-haspopup="dialog"
        @click="searchOpen = true"
      >
        <Search :size="16" :stroke-width="1.9" />
        <span v-show="!collapsed">搜索</span>
        <kbd v-show="!collapsed">{{ searchShortcut }}</kbd>
      </button>

      <nav class="shell-nav" aria-label="主导航">
        <RouterLink
          v-if="isQuest || isBooklight || isNovel || isTools"
          to="/home"
          class="shell-nav-link shell-back-link"
          title="返回工作台"
        >
          <ArrowLeft :size="18" :stroke-width="1.85" class="shell-nav-icon" />
          <span v-show="!collapsed" class="shell-nav-label">返回工作台</span>
        </RouterLink>

        <template v-if="isQuest">
          <RouterLink
            v-for="item in questNavItems"
            :key="item.to"
            :to="item.to"
            class="shell-nav-link"
            :class="{ active: route.path === item.to || (item.to === '/links' && route.path.startsWith('/links/')) || (['/video-quiz', '/brain-quiz'].includes(item.to) && route.path.startsWith(item.to + '/')) }"
            :title="item.label"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">{{ item.label }}</span>
          </RouterLink>
        </template>
        <template v-else-if="isBooklight">
          <RouterLink
            v-for="item in booklightNavItems"
            :key="item.to"
            :to="item.to"
            class="shell-nav-link"
            :class="{ active: item.match(route.path) }"
            :title="item.label"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">{{ item.label }}</span>
          </RouterLink>
        </template>
        <template v-else-if="isNovel">
          <RouterLink
            v-for="item in novelNavItems"
            :key="item.label"
            :to="item.to || '/novel'"
            class="shell-nav-link"
            :class="{ active: item.active, 'is-disabled': item.disabled }"
            :title="item.label"
            :aria-disabled="item.disabled ? 'true' : undefined"
            :tabindex="item.disabled ? -1 : undefined"
            @click="onNovelNavClick(item, $event)"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">{{ item.label }}</span>
          </RouterLink>
        </template>
        <template v-else-if="isTools">
          <RouterLink
            v-for="item in toolsNavItems"
            :key="item.to"
            :to="item.to"
            class="shell-nav-link"
            :class="{ active: route.path === item.to }"
            :title="item.label"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">{{ item.label }}</span>
          </RouterLink>
        </template>
        <template v-else>
          <RouterLink
            v-for="item in mediaNavItems"
            :key="item.to"
            :to="item.to"
            class="shell-nav-link"
            :class="{ active: route.path === item.to || (item.to === '/links' && route.path.startsWith('/links/')) || (['/video-quiz', '/brain-quiz'].includes(item.to) && route.path.startsWith(item.to + '/')) }"
            :title="item.label"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">{{ item.label }}</span>
          </RouterLink>
          <div class="shell-nav-divider" role="separator"></div>
          <RouterLink
            to="/tools"
            class="shell-nav-link"
            :class="{ active: isTools }"
            title="工具台"
          >
            <Wrench :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">工具台</span>
          </RouterLink>
          <RouterLink
            to="/plan-todo"
            class="shell-nav-link"
            :class="{ active: route.path.startsWith('/plan-todo') }"
            title="planTodo"
          >
            <ListTodo :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">planTodo</span>
          </RouterLink>
          <RouterLink
            to="/booklight"
            class="shell-nav-link"
            :class="{ active: route.path.startsWith('/booklight') }"
            title="Booklight"
          >
            <LibraryBig :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">Booklight</span>
          </RouterLink>
          <RouterLink
            v-if="novelEnabled"
            to="/novel"
            class="shell-nav-link"
            :class="{ active: route.path.startsWith('/novel') }"
            title="写小说"
          >
            <PenLine :size="18" :stroke-width="1.85" class="shell-nav-icon" />
            <span v-show="!collapsed" class="shell-nav-label">写小说</span>
          </RouterLink>
        </template>
      </nav>

      <div v-if="isQuest && !collapsed" class="shell-quest-card">
        <div class="shell-quest-avatar">🧙</div>
        <div class="min-w-0">
          <p class="truncate text-xs font-bold text-slate-800">{{ game.player.nickname }}</p>
          <p class="truncate text-[10px] text-slate-500">
            Lv.{{ game.progress.level }} · {{ levelTitle(game.progress.level) }}
          </p>
        </div>
        <div class="shell-quest-xp"><span :style="{ width: `${game.progress.percentage}%` }"></span></div>
      </div>
    </aside>

    <div class="shell-main">
      <header v-if="isQuest" class="shell-topbar">
        <div class="shell-topbar-title">{{ route.meta.title || 'QuestDay' }}</div>
        <div class="shell-topbar-spacer"></div>
        <div class="shell-pill shell-pill--gold">
          <Coins :size="15" />
          <strong>{{ game.player.coins }}</strong>
          <span>金币</span>
        </div>
        <div class="shell-pill shell-pill--level">
          <span>LV.</span>
          <strong>{{ game.progress.level }}</strong>
        </div>
      </header>

      <main
        class="shell-content"
        :class="{ 'quest-scope': isQuest, 'booklight-content': isBooklight, 'novel-content': isNovel }"
        :data-theme="isQuest ? 'questday' : undefined"
      >
        <RouterView v-slot="{ Component }">
          <Transition name="shell-page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>
    <GlobalSearch v-model="searchOpen" />
    <GlobalAudioPlayer />
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowLeft,
  AudioLines,
  BookOpen,
  CalendarCheck2,
  CheckCheck,
  ClipboardList,
  Coins,
  Disc3,
  FileText,
  Gift,
  Headphones,
  House,
  Images,
  Library,
  LibraryBig,
  Lightbulb,
  Link,
  ListTodo,
  NotebookPen,
  PenLine,
  Rss,
  Search,
  Settings,
  Sparkles,
  Trophy,
  Video,
  Wrench,
} from '@lucide/vue'

import { mediaJson } from '../api/client.js'
import GlobalSearch from '../components/GlobalSearch.vue'
import { articleReaderOpen } from '../composables/articleWorkspace.js'
import GlobalAudioPlayer from '../components/GlobalAudioPlayer.vue'
import { useAudioPlayback } from '../composables/useAudioPlayback.js'
import { connectBackend } from '../quest/api/sync'
import { levelTitle } from '../quest/constants/game'
import { useGameStore } from '../quest/stores/game'
import '../quest/quest.css'

const STORAGE_KEY = 'trave-map:sidebar-collapsed'
const route = useRoute()
const { currentAudio } = useAudioPlayback()
const game = useGameStore()
const globalCollapsed = ref(localStorage.getItem(STORAGE_KEY) === '1')
const imageSidebarCollapsed = ref(localStorage.getItem(`${STORAGE_KEY}:images`) !== '0')
const collapsed = computed({
  get: () => route.name === 'images' ? imageSidebarCollapsed.value : globalCollapsed.value,
  set: value => { if (route.name === 'images') imageSidebarCollapsed.value = value; else globalCollapsed.value = value },
})
const searchOpen = ref(false)
const searchShortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
let questBootstrapped = false

const mediaNavItems = [
  { to: '/home', label: '回家', icon: House },
  { to: '/video', label: '视频播放', icon: Video },
  { to: '/images', label: '图片管理', icon: Images },
  { to: '/audio', label: '音频播放', icon: Headphones },
  { to: '/video-quiz', label: '游戏大厅', icon: Sparkles },
  { to: '/brain-quiz', label: '智力问答', icon: Lightbulb },
  { to: '/media', label: '音频与媒体', icon: AudioLines },
  { to: '/rss', label: '信息聚合', icon: Rss },
  { to: '/articles', label: '文章阅读', icon: BookOpen },
  { to: '/prompts', label: 'Prompt 管理', icon: FileText },
  { to: '/links', label: '链接', icon: Link },
]

const toolsNavItems = [
  { to: '/tools/choice-wheel', label: '选择转盘', icon: Disc3 },
]

const questNavItems = [
  { to: '/plan-todo/today', label: '今日冒险', icon: CalendarCheck2 },
  { to: '/plan-todo/tasks', label: '全部任务', icon: ClipboardList },
  { to: '/plan-todo/history', label: '完成记录', icon: CheckCheck },
  { to: '/plan-todo/rewards', label: '奖惩中心', icon: Gift },
  { to: '/plan-todo/review', label: '每日复盘', icon: NotebookPen },
  { to: '/plan-todo/settings', label: '设置与数据', icon: Settings },
]

const booklightNavItems = [
  {
    to: '/booklight',
    label: '我的书房',
    icon: LibraryBig,
    match: (path) =>
      path === '/booklight' || path.startsWith('/booklight/book') || path.startsWith('/booklight/read'),
  },
  {
    to: '/booklight/achievements',
    label: '微光档案',
    icon: Trophy,
    match: (path) => path.startsWith('/booklight/achievements'),
  },
]

const novelEnabled = ref(true)
const isQuest = computed(() => route.meta?.section === 'quest')
const isBooklight = computed(() => route.meta?.section === 'booklight')
const isNovel = computed(() => route.meta?.section === 'novel')
const isTools = computed(() => route.meta?.section === 'tools')
const isBooklightReader = computed(() => isBooklight.value && route.name === 'reader')
const novelProjectId = computed(() => (typeof route.params.id === 'string' ? route.params.id : ''))
const novelChapterId = computed(() => (typeof route.params.chapterId === 'string' ? route.params.chapterId : ''))
const novelLastChapterId = ref('')
const novelFirstChapterId = ref('')
const novelWriteChapterId = computed(
  () => novelChapterId.value || novelLastChapterId.value || novelFirstChapterId.value,
)
const novelNavItems = computed(() => {
  const projectId = novelProjectId.value
  const chapterId = novelWriteChapterId.value
  return [
    {
      label: '全部小说',
      to: '/novel',
      icon: Library,
      disabled: false,
      active: route.name === 'novel-list' || route.path === '/novel',
    },
    {
      label: '当前书设定',
      to: projectId ? `/novel/${projectId}` : '',
      icon: NotebookPen,
      disabled: !projectId,
      active: route.name === 'novel-studio',
    },
    {
      label: '写作台',
      to: projectId && chapterId ? `/novel/${projectId}/write/${chapterId}` : '',
      icon: PenLine,
      disabled: !(projectId && chapterId),
      active: route.name === 'novel-write',
    },
  ]
})

async function loadNovelProjectNav() {
  novelLastChapterId.value = ''
  novelFirstChapterId.value = ''
  if (!novelProjectId.value) return
  try {
    const data = await mediaJson(`/api/novels/projects/${novelProjectId.value}`)
    const project = data.project || {}
    novelLastChapterId.value = project.lastChapterId || ''
    novelFirstChapterId.value = project.firstChapterId || ''
  } catch {
    novelLastChapterId.value = ''
    novelFirstChapterId.value = ''
  }
}
const brandTitle = computed(() => {
  if (isTools.value) return '工具台'
  if (isQuest.value) return 'planTodo'
  if (isBooklight.value) return 'Booklight'
  if (isNovel.value) return 'Novel Studio'
  return 'Omnook'
})
const brandSubtitle = computed(() => {
  if (isTools.value) return 'TOOLS'
  if (isQuest.value) return 'QUESTDAY'
  if (isBooklight.value) return 'PRIVATE LIBRARY'
  if (isNovel.value) return 'LOCAL WRITER'
  return 'LOCAL WORKSPACE'
})

function onNovelNavClick(item, event) {
  if (item.disabled) event.preventDefault()
}

async function loadNovelStatus() {
  try {
    const data = await mediaJson('/api/novels/status')
    novelEnabled.value = data.enabled !== false
  } catch {
    novelEnabled.value = true
  }
}

function toggleCollapsed() {
  collapsed.value = !collapsed.value
  localStorage.setItem(route.name === 'images' ? `${STORAGE_KEY}:images` : STORAGE_KEY, collapsed.value ? '1' : '0')
}

async function ensureQuestBackend() {
  if (questBootstrapped) return
  questBootstrapped = true
  await connectBackend(game)
}

watch(
  isQuest,
  (quest) => {
    if (quest) ensureQuestBackend()
  },
  { immediate: true },
)

watch(novelProjectId, () => {
  loadNovelProjectNav()
}, { immediate: true })

onMounted(() => {
  if (isQuest.value) ensureQuestBackend()
  loadNovelStatus()
})
</script>

<style scoped>
.shell {
  --shell-width: 248px;
  --shell-collapsed: 76px;
  display: grid;
  grid-template-columns: var(--shell-width) minmax(0, 1fr);
  min-height: 100vh;
  background: linear-gradient(135deg, #eef2ff 0%, #faf5ff 48%, #fdf2f8 100%);
}

.shell--collapsed {
  grid-template-columns: var(--shell-collapsed) minmax(0, 1fr);
}

.shell { --audio-bar-left: var(--shell-width); }
.shell--collapsed { --audio-bar-left: var(--shell-collapsed); }
.shell--immersive { --audio-bar-left: 0px; }
.shell--audio-bar .shell-main { padding-bottom: calc(86px + env(safe-area-inset-bottom)); }
@media (max-width: 900px) { .shell { --audio-bar-left: 0px; } }
@media (max-width: 600px) { .shell--audio-bar .shell-main { padding-bottom: calc(150px + env(safe-area-inset-bottom)); } }

.shell--quest {
  background: #f4f1e9;
}

.shell--booklight {
  background: var(--color-base-200, #f4eee4);
}

.shell--novel {
  background: linear-gradient(160deg, #faf6f1 0%, #f5efe6 48%, #f8f1e8 100%);
}

.shell--immersive,
.shell--immersive.shell--collapsed {
  grid-template-columns: minmax(0, 1fr);
}

.shell--immersive .shell-sidebar {
  display: none;
}

.shell-sidebar {
  position: sticky;
  top: 0;
  z-index: 40;
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 18px 12px;
  background: rgba(255, 255, 255, 0.88);
  border-right: 1px solid rgba(148, 163, 184, 0.25);
  backdrop-filter: blur(16px);
}

.shell--quest .shell-sidebar {
  background: rgba(250, 248, 242, 0.94);
  border-right-color: #deddd5;
}

.shell--booklight .shell-sidebar {
  background: color-mix(in oklab, var(--color-base-100) 88%, transparent);
  border-right-color: color-mix(in oklab, var(--color-base-300) 80%, transparent);
}

.shell--booklight .shell-brand-mark {
  background: linear-gradient(135deg, #3d7a64, #c4a15a);
  box-shadow: 0 7px 16px rgba(61, 122, 100, 0.22);
}

.shell--booklight .shell-nav-link.active {
  color: var(--color-primary);
  background: color-mix(in oklab, var(--color-primary) 12%, transparent);
}

.shell--novel .shell-sidebar {
  background: rgba(255, 251, 245, 0.92);
  border-right-color: #eadfd0;
}

.shell--novel .shell-brand-mark {
  background: linear-gradient(135deg, #9a3412, #d97706);
  box-shadow: 0 7px 16px rgba(154, 52, 18, 0.22);
}

.shell--novel .shell-nav-link.active {
  color: #9a3412;
  background: #ffedd5;
}

.shell-nav-link.is-disabled {
  opacity: 0.42;
  pointer-events: none;
  cursor: default;
}

.shell-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
  padding: 4px 6px 14px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.18);
}

.shell-brand-home {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex: 1;
  color: inherit;
  text-decoration: none;
}

.shell-brand-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  flex: none;
  border-radius: 12px;
  color: #fff;
  font: 700 18px Georgia, serif;
  background: linear-gradient(135deg, #6366f1, #a855f7);
  box-shadow: 0 8px 18px rgba(99, 102, 241, 0.28);
}

.shell--quest .shell-brand-mark {
  background: #236a54;
  box-shadow: 0 7px 16px rgba(35, 106, 84, 0.18);
}

.shell-brand-copy {
  min-width: 0;
  flex: 1;
  display: grid;
  gap: 2px;
}

.shell-brand-copy strong {
  font-size: 15px;
  letter-spacing: -0.3px;
  color: #0f172a;
}

.shell-brand-copy small {
  color: #94a3b8;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 1.2px;
}

.shell-collapse-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  margin-left: auto;
  border: 0;
  border-radius: 8px;
  color: #64748b;
  background: transparent;
  cursor: pointer;
}

.shell-collapse-btn:hover {
  background: #f1f5f9;
  color: #334155;
}

.shell-search-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  margin: 0 0 12px;
  min-height: 38px;
  padding: 0 12px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.72);
  color: #64748b;
  font-size: 13px;
  font-weight: 650;
  cursor: pointer;
}
.shell-search-btn:hover {
  color: #0f172a;
  border-color: #c7d2fe;
  background: #eef2ff;
}
.shell-search-btn kbd {
  margin-left: auto;
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 6px;
  padding: 1px 5px;
  font-size: 10px;
  color: #94a3b8;
}
.shell--collapsed .shell-search-btn {
  justify-content: center;
  padding: 0;
}
.shell--quest .shell-search-btn:hover {
  color: #154b3a;
  background: #dfece5;
  border-color: #c6ded1;
}

.shell-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
  overflow-y: auto;
  padding-right: 2px;
}

.shell-nav-link {
  display: grid;
  grid-template-columns: 22px 1fr;
  align-items: center;
  gap: 10px;
  min-height: 42px;
  padding: 0 12px;
  border-radius: 12px;
  color: #64748b;
  font-size: 13px;
  font-weight: 650;
  text-decoration: none;
  transition: 0.15s ease;
}

.shell--collapsed .shell-nav-link {
  grid-template-columns: 22px;
  justify-content: center;
  justify-items: center;
  padding: 0;
}

.shell--collapsed .shell-brand {
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 4px 0 14px;
}

.shell--collapsed .shell-brand-home {
  flex: none;
}

.shell--collapsed .shell-collapse-btn {
  margin-left: 0;
}

.shell--collapsed .shell-nav {
  padding-right: 0;
}

.shell-nav-divider {
  height: 1px;
  margin: 10px 8px;
  background: rgba(148, 163, 184, 0.28);
}

.shell--collapsed .shell-nav-divider {
  margin-inline: 4px;
}

.shell-back-link {
  margin-bottom: 8px;
  color: #64748b;
  background: transparent;
  border: 1px solid rgba(148, 163, 184, 0.28);
}

.shell-back-link:hover {
  color: #0f172a;
  background: rgba(241, 245, 249, 0.95);
}

.shell--quest .shell-back-link {
  color: #5c6d67;
  border-color: #d5d4cc;
}

.shell--quest .shell-back-link:hover {
  color: #154b3a;
  background: #efede6;
}

.shell-nav-link:hover {
  color: #0f172a;
  background: rgba(241, 245, 249, 0.95);
}

.shell-nav-link.active {
  color: #4338ca;
  background: #e0e7ff;
}

.shell--quest .shell-nav-link.active {
  color: #154b3a;
  background: #dfece5;
}

.shell-nav-icon {
  justify-self: center;
}

.shell-quest-card {
  position: relative;
  display: grid;
  grid-template-columns: 36px 1fr;
  gap: 10px;
  align-items: center;
  margin-top: 12px;
  padding: 12px;
  overflow: hidden;
  background: #fffdf8;
  border: 1px solid #deddd5;
  border-radius: 14px;
}

.shell-quest-avatar {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  background: #dfece5;
  font-size: 20px;
}

.shell-quest-xp {
  position: absolute;
  inset: auto 0 0;
  height: 3px;
  background: #e1e4df;
}

.shell-quest-xp span {
  display: block;
  height: 100%;
  background: #236a54;
}

.shell-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.shell-topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 64px;
  padding: 0 28px;
  background: rgba(244, 241, 233, 0.9);
  border-bottom: 1px solid rgba(222, 221, 213, 0.8);
  backdrop-filter: blur(14px);
}

.shell-topbar-title {
  font-size: 15px;
  font-weight: 700;
  color: #1d2c27;
}

.shell-topbar-spacer {
  flex: 1;
}

.shell-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 12px;
}

.shell-pill--gold {
  color: #936716;
  background: #fff8e6;
  border: 1px solid #ead8aa;
}

.shell-pill--level {
  color: #236a54;
  background: #dfece5;
  border: 1px solid #c6ded1;
}

.shell-content {
  flex: 1;
  min-width: 0;
  padding: 20px 24px 32px;
}

.shell-content.quest-scope {
  padding: 28px clamp(20px, 3.5vw, 48px) 64px;
}

.shell-content.booklight-content {
  padding: 0;
}

.shell-page-enter-active,
.shell-page-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}

.shell-page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.shell-page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 900px) {
  .shell,
  .shell--collapsed {
    grid-template-columns: 1fr;
  }

  .shell-sidebar {
    position: sticky;
    top: 0;
    height: auto;
    max-height: none;
    border-right: 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.25);
  }

  .shell-nav {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: max-content;
    overflow-x: auto;
    padding-bottom: 4px;
  }

  .shell-nav-link {
    min-width: max-content;
  }

  .shell-quest-card,
  .shell-collapse-btn {
    display: none;
  }
}
/* Media workspaces retain their full-height layout and shared shell background. */
.shell--images .shell-content, .shell--articles .shell-content, .shell--links .shell-content { padding: 0; }
.shell--video, .shell--prompts { background: #f7f8fc; }
.shell--video .shell-content { padding: 24px 28px 40px; }
@media (max-width: 900px) {
  .shell--articles .shell-sidebar { display: flex; flex-direction: row; align-items: center; gap: 8px; height: 64px; padding: 8px 12px; overflow: hidden; }
  .shell--articles .shell-brand { flex: 0 0 36px; padding: 0; margin: 0; border: 0; }
  .shell--articles .shell-brand-copy, .shell--articles .shell-nav-label, .shell--articles .shell-nav-divider, .shell--articles .shell-search-btn span, .shell--articles .shell-search-btn kbd { display: none; }
  .shell--articles .shell-search-btn { flex: 0 0 36px; width: 36px; margin: 0; padding: 8px; }
  .shell--articles .shell-nav { display: flex; flex-direction: row; flex: 1; min-width: 0; height: 46px; margin: 0; padding: 0; gap: 4px; overflow-x: auto; overflow-y: hidden; }
  .shell--articles .shell-nav-link { flex: 0 0 36px; padding: 8px; justify-content: center; }
  .shell--video:has(.banks) { align-content: start; }
  :is(.shell--video, .shell--compact-nav) .shell-content { padding: 20px 16px 32px; }
  :is(.shell--video, .shell--compact-nav) .shell-sidebar { display: flex; flex-direction: row; align-items: center; gap: 8px; height: 64px; padding: 8px 12px; overflow: hidden; }
  :is(.shell--video, .shell--compact-nav) .shell-brand { flex: 0 0 36px; padding: 0; margin: 0; border: 0; }
  :is(.shell--video, .shell--compact-nav) .shell-brand-copy, :is(.shell--video, .shell--compact-nav) .shell-nav-label, :is(.shell--video, .shell--compact-nav) .shell-nav-divider, :is(.shell--video, .shell--compact-nav) .shell-search-btn span, :is(.shell--video, .shell--compact-nav) .shell-search-btn kbd { display: none; }
  :is(.shell--video, .shell--compact-nav) .shell-search-btn { flex: 0 0 36px; width: 36px; margin: 0; padding: 8px; }
  :is(.shell--video, .shell--compact-nav) .shell-nav { display: flex; flex-direction: row; flex: 1; min-width: 0; height: 46px; margin: 0; padding: 0; gap: 4px; overflow-x: auto; overflow-y: hidden; }
  :is(.shell--video, .shell--compact-nav) .shell-nav-link { flex: 0 0 36px; padding: 8px; justify-content: center; }
  .shell--images .shell-sidebar, .shell--links .shell-sidebar { display: flex; flex-direction: row; align-items: center; gap: 8px; height: 64px; padding: 8px 12px; overflow: hidden; }
  .shell--images .shell-brand, .shell--links .shell-brand { flex: 0 0 36px; padding: 0; margin: 0; border: 0; }
  .shell--images .shell-brand-copy, .shell--links .shell-brand-copy, .shell--images .shell-nav-label, .shell--links .shell-nav-label, .shell--images .shell-nav-divider, .shell--links .shell-nav-divider, .shell--images .shell-search-btn span, .shell--links .shell-search-btn span, .shell--images .shell-search-btn kbd, .shell--links .shell-search-btn kbd { display: none; }
  .shell--images .shell-search-btn, .shell--links .shell-search-btn { flex: 0 0 36px; width: 36px; margin: 0; padding: 8px; }
  .shell--images .shell-nav, .shell--links .shell-nav { display: flex; flex-direction: row; flex: 1; min-width: 0; height: 46px; margin: 0; padding: 0; gap: 4px; overflow-x: auto; overflow-y: hidden; }
  .shell--images .shell-nav-link, .shell--links .shell-nav-link { flex: 0 0 36px; padding: 8px; justify-content: center; }
  .shell--articles.shell--immersive .shell-sidebar { display: none; }
}
</style>
