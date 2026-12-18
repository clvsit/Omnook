import { createRouter, createWebHistory } from 'vue-router'
import { useVideoPuzzleSession } from '../composables/useVideoPuzzleSession.js'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/home' },
    {
      path: '/links',
      component: () => import('../components/LinksHub.vue'),
      meta: { title: '链接', section: 'media' },
      children: [
        { path: '', name: 'quickLinks', component: () => import('../components/QuickLinks.vue'), meta: { title: '快速访问', section: 'media' } },
        { path: 'all', name: 'bookmarks', component: () => import('../components/BookmarkManager.vue'), meta: { title: '全部收藏', section: 'media' } },
      ],
    },
    { path: '/quick-links', redirect: '/links' },
    {
      path: '/home',
      name: 'home',
      component: () => import('../components/HomeDashboard.vue'),
      meta: { title: '回家', section: 'media' },
    },
    {
      path: '/video',
      name: 'video',
      component: () => import('../components/VideoPlayer.vue'),
      meta: { title: '视频播放', section: 'media' },
    },
    {
      path: '/images',
      name: 'images',
      component: () => import('../components/ImageViewer.vue'),
      meta: { title: '图片管理', section: 'media' },
    },
    {
      path: '/images/comics/:comicId?',
      name: 'comics',
      component: () => import('../comics/ComicLibrary.vue'),
      meta: { title: '漫画', section: 'media' },
    },
    {
      path: '/audio',
      name: 'audio',
      component: () => import('../components/AudioPlayer.vue'),
      meta: { title: '音频播放', section: 'media' },
    },
    {
      path: '/video-quiz',
      name: 'videoQuiz',
      component: () => import('../components/VideoQuiz.vue'),
      meta: { title: '游戏大厅', section: 'media' },
      children: [
        {
          path: 'memory',
          name: 'videoQuizMemory',
          component: () => import('../components/OutfitMemoryChallenge.vue'),
          meta: { title: '人物服装记忆挑战', section: 'media' },
        },
        {
          path: 'watch',
          name: 'videoQuizWatch',
          component: () => import('../components/RandomVideoWatchChallenge.vue'),
          meta: { title: '随机视频观看挑战', section: 'media' },
        },
        {
          path: 'puzzle',
          name: 'videoQuizPuzzle',
          component: () => import('../components/VideoPuzzleChallenge.vue'),
          meta: { title: '画面拼图挑战', section: 'media' },
        },
        {
          path: 'differences',
          name: 'spotDifferences',
          component: () => import('../components/SpotDifferenceChallenge.vue'),
          meta: { title: '图片找茬', section: 'media' },
        },
        {
          path: 'water-sort',
          name: 'waterSort',
          component: () => import('../components/WaterSortChallenge.vue'),
          meta: { title: '倒水排序', section: 'media' },
        },
        {
          path: 'memory-match',
          name: 'memoryMatch',
          component: () => import('../components/MemoryMatchChallenge.vue'),
          meta: { title: '翻牌记忆', section: 'media' },
        },
      ],
    },
    {
      path: '/brain-quiz',
      meta: { title: '智力问答', section: 'media' },
      children: [
        { path: '', name: 'brainQuiz', component: () => import('../components/BrainQuizHome.vue') },
        {
          path: 'guoxue',
          name: 'guoxueQuiz',
          component: () => import('../components/BrainQuiz.vue'),
          meta: { title: '中国国学 · 智力问答' },
        },
      ],
    },
    { path: '/video-quiz/brain-quiz', redirect: '/brain-quiz' },
    {
      path: '/tools',
      meta: { title: '工具台', section: 'tools' },
      children: [
        { path: '', redirect: '/tools/choice-wheel' },
        {
          path: 'choice-wheel',
          name: 'choiceWheel',
          component: () => import('../components/ChoiceWheel.vue'),
          meta: { title: '选择转盘', section: 'tools' },
        },
      ],
    },
    { path: '/choice-wheel', redirect: to => ({ path: '/tools/choice-wheel', query: to.query, hash: to.hash }) },
    {
      path: '/media',
      name: 'media',
      component: () => import('../components/MediaWorkspace.vue'),
      meta: { title: '音频与媒体', section: 'media' },
    },
    {
      path: '/articles',
      name: 'articles',
      component: () => import('../components/ArticleViewer.vue'),
      meta: { title: '文章阅读', section: 'media' },
    },
    {
      path: '/novel',
      component: () => import('../novel/NovelShell.vue'),
      meta: { title: '写小说', section: 'novel' },
      children: [
        {
          path: '',
          name: 'novel-list',
          component: () => import('../novel/views/ProjectListView.vue'),
          meta: { title: '写小说', section: 'novel' },
        },
        {
          path: ':id',
          name: 'novel-studio',
          component: () => import('../novel/views/ProjectStudioView.vue'),
          meta: { title: '小说设定', section: 'novel' },
        },
        {
          path: ':id/write/:chapterId',
          name: 'novel-write',
          component: () => import('../novel/views/ChapterWriteView.vue'),
          meta: { title: '写作台', section: 'novel' },
        },
      ],
    },
    {
      path: '/search',
      name: 'search',
      redirect: to => ({ path: '/home', query: { ...to.query, globalSearch: '1' } }),
    },
    {
      path: '/rss',
      name: 'rss',
      component: () => import('../components/RssAggregator.vue'),
      meta: { title: '信息聚合', section: 'media' },
    },
    {
      path: '/prompts',
      name: 'prompts',
      component: () => import('../components/PromptManager.vue'),
      meta: { title: 'Prompt 管理', section: 'media' },
    },
    {
      path: '/bookmarks',
      redirect: to => ({ path: '/links/all', query: to.query }),
    },
    { path: '/plan-todo', redirect: '/plan-todo/today' },
    {
      path: '/plan-todo/today',
      name: 'today',
      component: () => import('../quest/views/TodayView.vue'),
      meta: { title: '今日冒险', section: 'quest' },
    },
    {
      path: '/plan-todo/tasks',
      name: 'tasks',
      component: () => import('../quest/views/TasksView.vue'),
      meta: { title: '全部任务', section: 'quest' },
    },
    {
      path: '/plan-todo/history',
      name: 'history',
      component: () => import('../quest/views/HistoryView.vue'),
      meta: { title: '完成记录', section: 'quest' },
    },
    {
      path: '/plan-todo/rewards',
      name: 'rewards',
      component: () => import('../quest/views/RewardsView.vue'),
      meta: { title: '奖惩中心', section: 'quest' },
    },
    {
      path: '/plan-todo/review',
      name: 'review',
      component: () => import('../quest/views/ReviewView.vue'),
      meta: { title: '每日复盘', section: 'quest' },
    },
    {
      path: '/plan-todo/settings',
      name: 'settings',
      component: () => import('../quest/views/SettingsView.vue'),
      meta: { title: '设置与数据', section: 'quest' },
    },
    {
      path: '/booklight',
      component: () => import('../booklight/BooklightShell.vue'),
      meta: { title: '我的书房', section: 'booklight' },
      children: [
        {
          path: '',
          name: 'library',
          component: () => import('@booklight/views/LibraryView.vue'),
          meta: { title: '我的书房', section: 'booklight' },
        },
        { path: 'notes', name: 'booklight-notes', component: () => import('@booklight/views/StudyView.vue'), meta: { title: '笔记与复习', section: 'booklight' } },
        { path: 'topics', name: 'booklight-topics', component: () => import('@booklight/views/TopicsView.vue'), meta: { title: '专题阅读', section: 'booklight' } },
        { path: 'sources', name: 'booklight-sources', component: () => import('@booklight/views/SourcesView.vue'), meta: { title: '在线来源', section: 'booklight' } },
        {
          path: 'book/:id',
          name: 'book',
          component: () => import('@booklight/views/BookView.vue'),
          meta: { title: '书籍详情', section: 'booklight' },
        },
        {
          path: 'read/:id',
          name: 'reader',
          component: () => import('@booklight/views/ReaderView.vue'),
          meta: { title: '阅读', section: 'booklight' },
        },
        {
          path: 'achievements',
          name: 'achievements',
          component: () => import('@booklight/views/AchievementsView.vue'),
          meta: { title: '微光档案', section: 'booklight' },
        },
      ],
    },
    { path: '/today', redirect: '/plan-todo/today' },
    { path: '/tasks', redirect: '/plan-todo/tasks' },
    { path: '/history', redirect: '/plan-todo/history' },
    { path: '/rewards', redirect: '/plan-todo/rewards' },
    { path: '/review', redirect: '/plan-todo/review' },
    { path: '/settings', redirect: '/plan-todo/settings' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(to => {
  const challenge = useVideoPuzzleSession()
  challenge.checkDeadline()
  if (challenge.forcedWatch.value && to.name !== challenge.activeRoute.value) return { name: challenge.activeRoute.value, replace: true }
})

router.afterEach((to) => {
  const title = to.meta?.title
  document.title = title ? `${title} · Omnook` : 'Omnook'
})

export default router
