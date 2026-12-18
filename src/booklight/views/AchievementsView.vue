<script setup>
import { computed, onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import {
  ArrowLeft, BookCheck, Bookmark, Check, Clock3, Compass, Download, Flame,
  History, Library, Lock, MessageCircle, Moon, Network, NotebookPen, Quote,
  RefreshCw, RotateCcw, Sparkles, Sun, Trophy,
} from '@lucide/vue'
import AppHeader from '../components/AppHeader.vue'
import { useAchievementsStore } from '../stores/achievements'

defineProps({ theme: String })
const emit = defineEmits(['toggle-theme'])
const achievements = useAchievementsStore()
const { summary, loading, error } = storeToRefs(achievements)
const category = ref('all')
const sort = ref('catalog')

const categories = [
  ['all', '全部'], ['start', '启程'], ['consistency', '坚持'], ['finish', '完读'],
  ['notes', '批注'], ['inquiry', '问书'], ['explore', '探索'], ['hidden', '隐藏'],
]
const thresholds = [0, 100, 300, 700, 1500]
const iconMap = {
  sparkles: Sparkles,
  bookmark: Bookmark,
  'book-check': BookCheck,
  library: Library,
  flame: Flame,
  moon: Moon,
  sun: Sun,
  clock: Clock3,
  notebook: NotebookPen,
  quote: Quote,
  network: Network,
  history: History,
  download: Download,
  message: MessageCircle,
  compass: Compass,
  rotate: RotateCcw,
}

const levelProgress = computed(() => {
  if (!summary.value?.next_level_points) return 100
  const start = thresholds[summary.value.level_index] || 0
  return Math.max(0, Math.min(100,
    ((summary.value.total_points - start) / (summary.value.next_level_points - start)) * 100,
  ))
})
const items = computed(() => {
  let result = [...(summary.value?.items || [])]
  if (category.value !== 'all') result = result.filter((item) => item.category === category.value)
  if (sort.value === 'recent') {
    result.sort((a, b) => {
      if (!a.unlocked_at) return 1
      if (!b.unlocked_at) return -1
      return new Date(b.unlocked_at) - new Date(a.unlocked_at)
    })
  } else if (sort.value === 'near') {
    result.sort((a, b) => {
      if (a.unlocked !== b.unlocked) return a.unlocked ? 1 : -1
      return b.progress - a.progress
    })
  }
  return result
})

const formatDate = (value) => value
  ? new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'short', day: 'numeric' }).format(new Date(value))
  : ''

onMounted(() => achievements.load().catch(() => {}))
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <AppHeader :theme="theme" :show-upload="false" @toggle-theme="emit('toggle-theme')" />
    <main class="mx-auto max-w-[1240px] px-5 pb-24 pt-8 lg:px-10 lg:pt-12">
      <RouterLink :to="{ name: 'library' }" class="btn btn-ghost btn-sm -ml-3 mb-6 rounded-full text-base-content/55"><ArrowLeft :size="15" /> 返回书房</RouterLink>

      <div v-if="loading && !summary" class="grid min-h-[55vh] place-items-center"><span class="loading loading-ring loading-lg text-primary"></span></div>
      <div v-else-if="error && !summary" class="alert mx-auto mt-16 max-w-xl rounded-2xl border border-error/20 bg-error/8"><span>{{ error }}</span><button class="btn btn-sm ml-auto rounded-full" @click="achievements.load({ force: true })"><RefreshCw :size="14" /> 重试</button></div>

      <template v-else-if="summary">
        <section class="relative overflow-hidden rounded-[2rem] border border-primary/15 bg-gradient-to-br from-primary/13 via-base-100 to-secondary/10 p-7 sm:p-10">
          <div class="pointer-events-none absolute -right-16 -top-20 size-64 rounded-full bg-primary/10 blur-3xl"></div>
          <div class="relative grid gap-8 lg:grid-cols-[1fr_360px] lg:items-end">
            <div>
              <p class="flex items-center gap-2 text-xs font-semibold tracking-[0.18em] text-primary"><Sparkles :size="14" /> 微光成就</p>
              <h1 class="mt-4 font-serif text-4xl font-semibold tracking-tight sm:text-5xl">你的阅读，已抵达「{{ summary.level }}」</h1>
              <p class="mt-4 max-w-2xl text-sm leading-7 text-base-content/55">这里收藏每一次认真阅读、回到原文与写下思考的痕迹。光点只用于纪念，不会成为阅读的门槛。</p>
              <div class="mt-7 flex flex-wrap gap-3">
                <span class="rounded-full bg-base-100/75 px-4 py-2 text-sm shadow-sm"><strong class="text-primary">{{ summary.total_points }}</strong> 光点</span>
                <span class="rounded-full bg-base-100/75 px-4 py-2 text-sm shadow-sm"><strong>{{ summary.unlocked_count }}</strong> / {{ summary.total_count }} 已点亮</span>
                <span class="rounded-full bg-base-100/75 px-4 py-2 text-sm shadow-sm">连续 <strong>{{ summary.current_streak }}</strong> 天</span>
              </div>
            </div>
            <div class="rounded-3xl border border-base-300/60 bg-base-100/75 p-6 shadow-sm backdrop-blur">
              <div class="flex items-center gap-4">
                <span class="grid size-14 place-items-center rounded-2xl bg-primary text-primary-content shadow-lg shadow-primary/20"><Trophy :size="26" /></span>
                <div><p class="text-xs text-base-content/45">当前光阶</p><strong class="font-serif text-2xl">{{ summary.level }}</strong></div>
                <span v-if="summary.next_level" class="ml-auto text-xs text-base-content/45">下一阶 · {{ summary.next_level }}</span>
              </div>
              <progress class="progress progress-primary mt-6 h-2 w-full" :value="levelProgress" max="100"></progress>
              <p class="mt-2 text-right text-[11px] text-base-content/40">{{ summary.next_level_points ? `还差 ${Math.max(0, summary.next_level_points - summary.total_points)} 光点` : '已抵达最高光阶' }}</p>
            </div>
          </div>
        </section>

        <section v-if="summary.recent_unlocks.length" class="mt-10">
          <div class="mb-4 flex items-end"><div><p class="text-xs font-semibold tracking-[0.15em] text-primary">RECENT LIGHTS</p><h2 class="mt-1 font-serif text-2xl font-semibold">最近获得</h2></div></div>
          <div class="flex gap-3 overflow-x-auto pb-2">
            <article v-for="item in summary.recent_unlocks" :key="item.key" class="min-w-[250px] rounded-2xl border border-primary/15 bg-primary/6 p-5">
              <div class="flex items-center gap-3"><span class="grid size-10 place-items-center rounded-xl bg-primary/12 text-primary"><component :is="iconMap[item.icon] || Trophy" :size="19" /></span><div class="min-w-0"><h3 class="truncate font-serif font-semibold">{{ item.name }}</h3><p class="text-[11px] text-base-content/40">{{ formatDate(item.unlocked_at) }}</p></div></div>
            </article>
          </div>
        </section>

        <section class="mt-12">
          <div class="flex flex-wrap items-end gap-3">
            <div class="mr-auto"><h2 class="font-serif text-2xl font-semibold">全部微光</h2><p class="mt-1 text-sm text-base-content/45">非隐藏项目会显示当前进度，已经获得的成就不会撤销。</p></div>
            <select v-model="sort" class="select select-sm rounded-full border-base-300" aria-label="成就排序">
              <option value="catalog">目录顺序</option><option value="recent">最近获得</option><option value="near">接近完成</option>
            </select>
            <button class="btn btn-ghost btn-sm rounded-full" :disabled="loading" @click="achievements.recalculate"><RefreshCw :size="14" :class="{ 'animate-spin': loading }" /> 重算进度</button>
          </div>
          <div class="mt-6 flex gap-2 overflow-x-auto pb-2">
            <button v-for="item in categories" :key="item[0]" class="btn btn-sm shrink-0 rounded-full" :class="category === item[0] ? 'btn-primary' : 'btn-ghost bg-base-200/60'" @click="category = item[0]">{{ item[1] }}</button>
          </div>

          <div class="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <article v-for="item in items" :key="item.key" class="group relative overflow-hidden rounded-[1.45rem] border p-5 transition" :class="item.unlocked ? (item.seen_at ? 'border-primary/20 bg-primary/5 hover:-translate-y-0.5 hover:shadow-lg' : 'border-primary/50 bg-primary/8 ring-1 ring-primary/20') : 'border-base-300 bg-base-200/35'">
              <div class="flex items-start gap-4">
                <span class="grid size-12 shrink-0 place-items-center rounded-2xl" :class="item.unlocked ? 'bg-primary text-primary-content shadow-md shadow-primary/20' : 'bg-base-300/70 text-base-content/35'">
                  <component :is="item.hidden && !item.unlocked ? Lock : (iconMap[item.icon] || Trophy)" :size="21" />
                </span>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center gap-2"><h3 class="font-serif text-lg font-semibold">{{ item.name }}</h3><Check v-if="item.unlocked" :size="15" class="text-primary" /><span v-if="item.unlocked && !item.seen_at" class="badge badge-primary badge-sm ml-auto text-[10px]">刚点亮</span></div>
                  <p class="mt-1 text-xs text-base-content/42">{{ item.category_label }} · {{ item.points }} 光点</p>
                </div>
              </div>
              <p class="mt-4 min-h-10 text-sm leading-5 text-base-content/58">{{ item.description }}</p>
              <div v-if="item.unlocked" class="mt-5 flex items-center border-t border-primary/12 pt-4 text-xs text-primary"><Sparkles :size="13" class="mr-2" /> 已于 {{ formatDate(item.unlocked_at) }} 点亮</div>
              <div v-else-if="!item.hidden" class="mt-5">
                <div class="mb-2 flex text-[11px] text-base-content/45"><span>当前进度</span><span class="ml-auto font-mono">{{ item.current_value }} / {{ item.target_value }}</span></div>
                <progress class="progress progress-primary h-1.5 w-full" :value="item.progress" max="100"></progress>
              </div>
              <div v-else class="mt-5 flex items-center border-t border-base-300 pt-4 text-xs text-base-content/35"><Lock :size="13" class="mr-2" /> 尚未偶遇</div>
            </article>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>
