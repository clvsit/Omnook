<template>
  <section class="home">
    <header class="home-hero">
      <p>HOME</p>
      <div class="home-hero-row">
        <div>
          <h1>{{ greeting }}，{{ nickname }}</h1>
          <p>{{ todayLabel }}</p>
        </div>
        <button type="button" class="home-refresh" :disabled="loading" @click="loadHome">
          {{ loading ? '正在整理客厅…' : '刷新' }}
        </button>
      </div>
      <blockquote v-if="quest?.tomorrowFocus" class="home-quote">
        <span>昨天留给今晚的那件事</span>
        <p>{{ quest.tomorrowFocus }}</p>
      </blockquote>
      <div class="home-metrics">
        <span><strong>{{ quest?.stats?.rate ?? 0 }}%</strong>今日进度</span>
        <span><strong>{{ quest?.streak ?? 0 }}</strong>连胜</span>
        <span><strong>{{ rss.unread }}</strong>未读</span>
        <span><strong>{{ quest?.coins ?? 0 }}</strong>金币</span>
      </div>
    </header>

    <p v-if="error" class="home-notice">{{ error }}</p>

    <div class="home-grid home-grid--continue">
      <article class="home-card home-card--video">
        <header>
          <p>继续观看</p>
          <RouterLink to="/video">视频库</RouterLink>
        </header>
        <template v-if="video">
          <RouterLink :to="video.href" class="home-media">
            <div class="home-poster" :class="video.orientation === 'portrait' ? 'is-portrait' : ''">
              <video v-if="video.previewUrl" :src="mediaUrl(video.previewUrl)" muted preload="metadata" playsinline></video>
              <span v-else>▶</span>
            </div>
            <div>
              <h2>{{ video.title }}</h2>
              <p>{{ video.author || '本地视频' }} · {{ relativeTime(video.lastPlayed) }}</p>
              <div class="home-progress">
                <i :style="{ width: `${videoPercent}%` }"></i>
              </div>
              <small>{{ videoProgressLabel }}</small>
            </div>
          </RouterLink>
          <RouterLink :to="video.href" class="home-cta">{{ videoPercent >= 95 ? '再看一次' : '接着看' }}</RouterLink>
        </template>
        <div v-else class="home-empty">
          <h2>还没有看到一半的片子</h2>
          <p>从视频库挑一部，进度会记在这里。</p>
          <RouterLink to="/video" class="home-cta">打开视频库</RouterLink>
        </div>
      </article>

      <div class="home-stack">
        <article class="home-card home-card--audio">
          <header>
            <p>继续收听</p>
            <RouterLink to="/audio">音频库</RouterLink>
          </header>
          <template v-if="audio">
            <RouterLink :to="audio.href" class="home-row">
              <span class="home-glyph">♪</span>
              <div>
                <h2>{{ audio.title }}</h2>
                <p>{{ audio.author || '本地音频' }} · {{ relativeTime(audio.lastPlayed) }}</p>
                <div class="home-progress"><i :style="{ width: `${audioPercent}%` }"></i></div>
              </div>
            </RouterLink>
            <RouterLink :to="audio.href" class="home-cta home-cta--ghost">{{ audioPercent >= 95 ? '再听一次' : '接着听' }}</RouterLink>
          </template>
          <div v-else class="home-empty home-empty--compact">
            <p>最近没有在听的声音。</p>
            <RouterLink to="/audio">打开音频库</RouterLink>
          </div>
        </article>

        <article class="home-card home-card--article">
          <header>
            <p>继续阅读</p>
            <RouterLink to="/articles">文章</RouterLink>
          </header>
          <template v-if="article">
            <RouterLink :to="article.href" class="home-row">
              <span class="home-glyph">文</span>
              <div>
                <h2>{{ article.title }}</h2>
                <p>{{ article.progress >= 95 ? '已经读完' : `读到 ${article.progress}%` }}</p>
                <div class="home-progress"><i :style="{ width: `${article.progress}%` }"></i></div>
              </div>
            </RouterLink>
          </template>
          <div v-else class="home-empty home-empty--compact">
            <p>阅读空间还是安静的。</p>
            <RouterLink to="/articles">打开文章</RouterLink>
          </div>
        </article>
      </div>
    </div>

    <div class="home-grid">
      <article class="home-card home-card--quest">
        <header>
          <p>今日冒险</p>
          <RouterLink to="/plan-todo/today">进入 QuestDay</RouterLink>
        </header>
        <template v-if="quest">
          <div class="home-quest-status">
            <div>
              <strong>Lv.{{ quest.level }}</strong>
              <span>{{ quest.levelTitle }} · {{ quest.streak }} 天连胜</span>
            </div>
            <div class="home-progress home-progress--lg"><i :style="{ width: `${quest.stats?.rate || 0}%` }"></i></div>
            <small>{{ quest.stats?.completed || 0 }} 次行动 · {{ quest.taskCount }} 项计划 · {{ quest.stats?.rate || 0 }}%</small>
          </div>
          <ul v-if="quest.focusTasks.length" class="home-focus">
            <li v-for="task in quest.focusTasks" :key="task.id" :class="{ done: task.done }">
              <span>{{ task.done ? '✓' : '○' }}</span>
              <div>
                <strong>{{ task.title }}</strong>
                <small v-if="task.note">{{ task.note }}</small>
              </div>
            </li>
          </ul>
          <p v-else class="home-quiet">今天还没有选出重点。去冒险页写下一件小事即可。</p>
          <p v-if="quest.pendingPenalties" class="home-penalty">
            还有 {{ quest.pendingPenalties }} 项待完成惩罚
            <template v-if="quest.pendingPenaltyTitle"> · {{ quest.pendingPenaltyTitle }}</template>
          </p>
          <RouterLink to="/plan-todo/today" class="home-cta">继续冒险</RouterLink>
        </template>
        <div v-else class="home-empty">
          <h2>冒险日志暂时离线</h2>
          <p>QuestDay 连上之后，进度和连胜会出现在这里。</p>
          <RouterLink to="/plan-todo/today" class="home-cta">打开今日冒险</RouterLink>
        </div>
      </article>

      <div class="home-stack">
        <article class="home-card home-card--book">
          <header>
            <p>正在读的书</p>
            <RouterLink to="/booklight">书房</RouterLink>
          </header>
          <template v-if="book">
            <RouterLink :to="book.href" class="home-book">
              <img v-if="book.coverUrl" :src="mediaUrl(book.coverUrl)" :alt="book.title" />
              <div v-else class="home-cover-fallback">{{ book.title.slice(0, 1) }}</div>
              <div>
                <h2>{{ book.title }}</h2>
                <p>{{ book.author || '未知作者' }}</p>
                <p v-if="book.currentChapter">读到 {{ book.currentChapter }}</p>
                <p>{{ closedAgo(book.lastReadAt) }}</p>
                <div class="home-progress"><i :style="{ width: `${Math.min(100, book.progress || 0)}%` }"></i></div>
                <small>{{ Math.round(book.progress || 0) }}%</small>
              </div>
            </RouterLink>
            <RouterLink :to="book.href" class="home-cta">接着读</RouterLink>
          </template>
          <div v-else class="home-empty">
            <h2>书桌上还是空的</h2>
            <p>放进一本 EPUB，合上时会把进度留在客厅。</p>
            <RouterLink to="/booklight" class="home-cta">打开书房</RouterLink>
          </div>
        </article>

        <article class="home-card home-card--novel">
          <header>
            <p>继续写</p>
            <RouterLink to="/novel">写小说</RouterLink>
          </header>
          <template v-if="writing">
            <RouterLink :to="writing.href" class="home-row">
              <span class="home-glyph">笔</span>
              <div>
                <h2>{{ writing.title }}</h2>
                <p>
                  {{ writing.chapterTitle ? `${writing.orderIndex + 1}. ${writing.chapterTitle}` : '打开设定继续' }}
                  <template v-if="writing.charCount"> · {{ writing.charCount }} 字</template>
                </p>
                <p>{{ writingStatus }} · {{ relativeTime(writing.lastOpenedAt) }}</p>
              </div>
            </RouterLink>
            <RouterLink :to="writing.href" class="home-cta home-cta--ghost">接着写</RouterLink>
          </template>
          <div v-else class="home-empty home-empty--compact">
            <p>还没有打开过写作台。</p>
            <RouterLink to="/novel">打开写小说</RouterLink>
          </div>
        </article>
      </div>
    </div>

    <article class="home-card home-card--rss">
      <header>
        <p>信息聚合</p>
        <div class="home-rss-links">
          <RouterLink :to="rss.href || '/rss'">未读 {{ rss.unread }}</RouterLink>
          <RouterLink :to="rss.laterHref || '/rss?status=later'">稍后 {{ rss.later }}</RouterLink>
        </div>
      </header>
      <div v-if="rss.unreadItems.length || rss.laterItems.length" class="home-rss">
        <section>
          <h3>未读</h3>
          <RouterLink v-for="item in rss.unreadItems" :key="item.id" :to="item.href" class="home-rss-item">
            <strong>{{ item.title }}</strong>
            <span>{{ item.feedName }} · {{ relativeTime(item.published) }}</span>
            <p v-if="item.summary">{{ item.summary }}</p>
          </RouterLink>
          <p v-if="!rss.unreadItems.length" class="home-quiet">收件箱是清的。</p>
        </section>
        <section>
          <h3>稍后阅读</h3>
          <RouterLink v-for="item in rss.laterItems" :key="item.id" :to="item.href" class="home-rss-item">
            <strong>{{ item.title }}</strong>
            <span>{{ item.feedName }} · {{ relativeTime(item.published) }}</span>
          </RouterLink>
          <p v-if="!rss.laterItems.length" class="home-quiet">没有留到以后的条目。</p>
        </section>
      </div>
      <div v-else class="home-empty home-empty--compact">
        <p>还没有新消息。订阅源会在后台刷新。</p>
        <RouterLink to="/rss">打开信息聚合</RouterLink>
      </div>
    </article>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { mediaJson, mediaUrl } from '../api/client.js'


const loading = ref(true)
const error = ref('')
const snapshot = ref(null)
const article = computed(() => snapshot.value?.continueWatching?.article || null)

const video = computed(() => snapshot.value?.continueWatching?.video || null)
const audio = computed(() => snapshot.value?.continueWatching?.audio || null)
const quest = computed(() => snapshot.value?.quest || null)
const book = computed(() => snapshot.value?.book || null)
const writing = computed(() => snapshot.value?.continueWriting || null)
const rss = computed(() => snapshot.value?.rss || {
  unread: 0,
  later: 0,
  unreadItems: [],
  laterItems: [],
  href: '/rss',
  laterHref: '/rss?status=later',
})
const nickname = computed(() => quest.value?.nickname || '旅人')
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})
const todayLabel = computed(() =>
  new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }).format(new Date()),
)

const videoPercent = computed(() => video.value?.resume?.progress || 0)
const audioPercent = computed(() => {
  const saved = audio.value?.resume
  if (!saved) return 0
  if (saved.duration > 0) return Math.min(100, Math.round((saved.time / saved.duration) * 100))
  return 0
})
const writingStatus = computed(() => {
  const status = writing.value?.chapterStatus
  return { empty: '空白', draft: '草稿', accepted: '已接受', generating: '生成中', failed: '失败' }[status] || (writing.value?.genre || '小说')
})

const videoProgressLabel = computed(() => {
  if (!video.value) return ''
  const saved = video.value.resume
  const time = saved?.time
  if (videoPercent.value >= 95) return '已经看完'
  if (time > 0 && video.value.duration) return `${formatClock(time)} / ${formatClock(video.value.duration)}`
  if (videoPercent.value > 0) return `看到 ${Math.round(videoPercent.value)}%`
  return '从上次停下的地方继续'
})

function formatClock(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours) return `${hours}:${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
  return `${minutes}:${String(rest).padStart(2, '0')}`
}

function parseDate(value) {
  if (!value) return null
  const text = String(value)
  const date = new Date(text.includes('T') ? text : text.replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? null : date
}

function relativeTime(value) {
  const date = parseDate(value)
  if (!date) return '尚未开始'
  const seconds = (Date.now() - date.getTime()) / 1000
  if (seconds < 60) return '刚刚'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分钟前`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} 小时前`
  if (seconds < 172800) return '昨天'
  if (seconds < 604800) return `${Math.floor(seconds / 86400)} 天前`
  return date.toLocaleDateString('zh-CN')
}

function closedAgo(value) {
  if (!parseDate(value)) return '还没有打开过'
  return `${relativeTime(value)}合上`
}

async function loadHome() {
  const start = performance.now()
  console.info(`[startup] home load begins +${start.toFixed(1)} ms since navigation`)
  loading.value = true
  error.value = ''
  try {
    const request = performance.now()
    try {
      snapshot.value = await mediaJson('/api/home')
    } finally {
      console.info(`[startup] /api/home request ${(performance.now() - request).toFixed(1)} ms`)
    }
  } catch (err) {
    error.value = err.message || '客厅暂时整理不出来'
  } finally {
    loading.value = false
    nextTick(() => {
      const end = performance.now()
      console.info(`[startup] home DOM updated (${error.value ? 'error' : 'ok'}) ${(end - start).toFixed(1)} ms, +${end.toFixed(1)} ms since navigation`)
    })
  }
}

onMounted(loadHome)
</script>

<style scoped>
.home {
  width: 100%;
}
.home-hero > p:first-child {
  margin: 0;
  color: #4f46e5;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.16em;
}
.home-hero-row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin: 8px 0 14px;
}
.home-hero h1 {
  margin: 0;
  font-size: clamp(28px, 4vw, 40px);
  letter-spacing: -0.04em;
  color: #172033;
}
.home-hero-row p {
  margin: 6px 0 0;
  color: #6d7585;
  font-size: 14px;
}
.home-refresh {
  border: 1px solid #dfe3eb;
  border-radius: 12px;
  padding: 9px 14px;
  background: #fff;
  color: #475569;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}
.home-refresh:disabled {
  opacity: 0.6;
  cursor: wait;
}
.home-quote {
  margin: 0 0 16px;
  padding: 16px 18px;
  border-left: 3px solid #6366f1;
  border-radius: 0 16px 16px 0;
  background: rgba(255, 255, 255, 0.72);
}
.home-quote span {
  color: #6366f1;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
}
.home-quote p {
  margin: 6px 0 0;
  color: #1e293b;
  font-size: 16px;
  line-height: 1.55;
}
.home-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 22px;
}
.home-metrics span {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  padding: 8px 12px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.72);
  color: #64748b;
  font-size: 12px;
}
.home-metrics strong {
  color: #0f172a;
  font-size: 16px;
}
.home-notice {
  margin: 0 0 16px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #fff0ed;
  color: #a43b28;
  font-size: 13px;
}
.home-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(280px, 0.85fr);
  gap: 16px;
  margin-bottom: 16px;
}
.home-grid--continue {
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, 0.8fr);
}
.home-stack {
  display: grid;
  gap: 16px;
}
.home-card {
  min-width: 0;
  padding: 18px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.82);
  box-shadow: 0 12px 32px rgba(79, 70, 229, 0.06);
}
.home-card header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.home-card header p {
  margin: 0;
  color: #64748b;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.12em;
}
.home-card header a,
.home-empty a,
.home-rss-links a {
  color: #4f46e5;
  font-size: 12px;
  font-weight: 700;
  text-decoration: none;
}
.home-card h2 {
  margin: 0;
  color: #172033;
  font-size: 18px;
  line-height: 1.35;
}
.home-media,
.home-row,
.home-book,
.home-rss-item {
  display: grid;
  gap: 12px;
  color: inherit;
  text-decoration: none;
}
.home-media {
  grid-template-columns: minmax(140px, 210px) minmax(0, 1fr);
  align-items: center;
  margin-bottom: 14px;
}
.home-poster {
  overflow: hidden;
  aspect-ratio: 16 / 9;
  border-radius: 16px;
  background: linear-gradient(135deg, #312e81, #4c1d95);
  color: #c7d2fe;
  display: grid;
  place-items: center;
  font-size: 28px;
}
.home-poster.is-portrait {
  aspect-ratio: 3 / 4;
}
.home-poster video {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.home-media p,
.home-row p,
.home-book p,
.home-quiet {
  margin: 4px 0 0;
  color: #6d7585;
  font-size: 13px;
}
.home-media small,
.home-book small,
.home-quest-status small {
  display: block;
  margin-top: 6px;
  color: #8a92a1;
  font-size: 12px;
}
.home-progress {
  overflow: hidden;
  height: 6px;
  margin-top: 10px;
  border-radius: 999px;
  background: #eef2ff;
}
.home-progress i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #6366f1, #a855f7);
}
.home-progress--lg {
  height: 8px;
  margin: 10px 0 4px;
}
.home-cta {
  display: inline-flex;
  margin-top: 14px;
  padding: 9px 14px;
  border-radius: 12px;
  background: #4f46e5;
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  text-decoration: none;
}
.home-cta--ghost {
  background: #eef2ff;
  color: #4338ca;
}
.home-row {
  grid-template-columns: 42px minmax(0, 1fr);
  align-items: center;
}
.home-glyph {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 14px;
  background: #ecfeff;
  color: #0f766e;
  font-weight: 800;
}
.home-card--article .home-glyph {
  background: #fff7ed;
  color: #c2410c;
}
.home-card--novel .home-glyph {
  background: #fff7ed;
  color: #9a3412;
}
.home-empty h2 {
  font-size: 16px;
}
.home-empty p,
.home-empty--compact p {
  margin: 6px 0 10px;
  color: #6d7585;
  font-size: 13px;
}
.home-quest-status strong {
  font-size: 22px;
  color: #154b3a;
}
.home-quest-status span {
  margin-left: 8px;
  color: #5c6d67;
  font-size: 13px;
}
.home-card--quest .home-progress i {
  background: #236a54;
}
.home-card--quest .home-progress {
  background: #e1e4df;
}
.home-focus {
  display: grid;
  gap: 8px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}
.home-focus li {
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr);
  gap: 8px;
  padding: 10px 12px;
  border-radius: 14px;
  background: #f7f6f1;
}
.home-focus li.done {
  opacity: 0.62;
}
.home-focus strong {
  display: block;
  font-size: 14px;
}
.home-focus small {
  color: #7b8490;
  font-size: 12px;
}
.home-penalty {
  margin: 12px 0 0;
  color: #a16207;
  font-size: 13px;
}
.home-book {
  grid-template-columns: 86px minmax(0, 1fr);
  align-items: start;
}
.home-book img,
.home-cover-fallback {
  width: 86px;
  height: 120px;
  object-fit: cover;
  border-radius: 12px;
  background: #efe7d6;
}
.home-cover-fallback {
  display: grid;
  place-items: center;
  color: #8a6a32;
  font-size: 28px;
  font-weight: 800;
}
.home-card--book .home-progress i {
  background: #c4a15a;
}
.home-card--book .home-progress {
  background: #f3ead6;
}
.home-card--novel header p {
  color: #9a3412;
}
.home-rss {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}
.home-rss h3 {
  margin: 0 0 10px;
  color: #334155;
  font-size: 13px;
}
.home-rss-item {
  margin-bottom: 10px;
  padding: 12px 13px;
  border: 1px solid #e7e9ee;
  border-radius: 14px;
  background: #fff;
}
.home-rss-item:hover {
  border-color: #fdba74;
}
.home-rss-item strong {
  color: #1e293b;
  font-size: 14px;
}
.home-rss-item span {
  color: #e85d24;
  font-size: 11px;
  font-weight: 700;
}
.home-rss-item p {
  margin: 6px 0 0;
  color: #6d7585;
  font-size: 12px;
  line-height: 1.5;
}
.home-rss-links {
  display: flex;
  gap: 12px;
}
.home-card--rss header p {
  color: #e85d24;
}

@media (max-width: 900px) {
  .home-grid,
  .home-grid--continue,
  .home-media,
  .home-rss,
  .home-book {
    grid-template-columns: 1fr;
  }
  .home-poster.is-portrait {
    max-width: 220px;
  }
}
</style>
