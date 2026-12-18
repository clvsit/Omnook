<template>
  <section class="video-quiz-page">
    <template v-if="route.name === 'videoQuiz'">
      <header class="mb-8 overflow-hidden rounded-3xl border border-white/80 bg-gradient-to-br from-violet-50 via-white to-cyan-50 p-6 shadow-sm md:p-10">
        <span class="mb-5 inline-flex items-center gap-2 rounded-full bg-white px-3 py-1.5 text-xs font-bold tracking-widest text-violet-600 shadow-sm">
          <Sparkles :size="15" /> VIDEO CHALLENGES
        </span>
        <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">游戏大厅</h1>
        <p class="mt-3 max-w-xl text-sm leading-7 text-slate-500 md:text-base">动脑推理、考验记忆，或专注观看。选个你感兴趣的挑战吧。</p>
        <div class="mt-6 flex flex-wrap items-center gap-2 text-xs font-semibold text-slate-500">
          <span class="rounded-full border border-violet-100 bg-white/80 px-3 py-1.5">{{ challenges.length }} 种挑战玩法</span>
          <span class="rounded-full border border-slate-100 bg-white/80 px-3 py-1.5">自由选择 · 独立进行</span>
        </div>
      </header>
      <div class="mb-4 flex items-center justify-between gap-3">
        <h2 class="text-lg font-bold text-slate-800">选择你的挑战</h2>
        <span class="text-xs text-slate-400">从这里开始</span>
      </div>
      <div class="grid gap-5 lg:grid-cols-2">
        <RouterLink
          v-for="challenge in challenges"
          :key="challenge.name"
          :to="{ name: challenge.name }"
          class="group flex flex-col overflow-hidden rounded-3xl border border-white/90 bg-white/90 p-6 shadow-lg shadow-slate-200/40 transition duration-200 hover:-translate-y-1 hover:shadow-xl focus-visible:outline-none focus-visible:ring-4 md:p-8"
          :class="challenge.cardClass"
        >
          <div class="flex items-center justify-between gap-4">
            <span class="flex h-16 w-16 items-center justify-center rounded-2xl" :class="challenge.iconClass">
              <component :is="challenge.icon" :size="30" :stroke-width="1.7" />
            </span>
            <span class="text-xs font-bold tracking-[0.16em] text-slate-400">{{ challenge.label }}</span>
          </div>
          <h3 class="mt-7 text-2xl font-bold text-slate-900">{{ challenge.title }}</h3>
          <p class="mt-3 flex-1 text-sm leading-7 text-slate-500">{{ challenge.description }}</p>
          <ul class="my-6 flex flex-wrap gap-2" aria-label="挑战特点">
            <li v-for="tag in challenge.tags" :key="tag" class="rounded-lg px-2.5 py-1.5 text-xs font-semibold" :class="challenge.tagClass">{{ tag }}</li>
          </ul>
          <div class="flex items-center justify-between border-t border-slate-100 pt-5 text-sm font-bold" :class="challenge.linkClass">
            <span>{{ challenge.action }}</span>
            <ArrowRight :size="20" class="transition-transform group-hover:translate-x-1" />
          </div>
        </RouterLink>
      </div>
    </template>
    <template v-else>
      <nav class="mb-6" aria-label="返回导航">
        <RouterLink :to="{ name: 'videoQuiz' }" class="inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-slate-500 transition hover:bg-white hover:text-violet-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-100">
          <ArrowLeft :size="17" /> 返回游戏大厅
        </RouterLink>
      </nav>
      <header v-if="route.name === 'videoQuizWatch'" class="mb-6">
        <p class="mb-2 text-sm font-bold tracking-widest text-cyan-600">WATCH CHALLENGE</p>
        <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">随机视频观看挑战</h1>
        <p class="mt-2 text-sm text-slate-500 md:text-base">随机抽取指定数量的视频，按顺序从头完整看完</p>
      </header>
      <RouterView />
    </template>
  </section>
</template>

<script setup>
import { ArrowLeft, ArrowRight, Brain, Droplets, Puzzle, Search, Shuffle, Sparkles } from '@lucide/vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const challenges = [
  {
    name: 'memoryMatch',
    title: '翻牌记忆',
    icon: Brain,
    description: '从指定图片目录随机抽图，记住位置后翻开成对的图片。支持三档难度、记忆预览与音频干扰。',
    tags: ['指定图片目录', '随机配对', '限时记忆'],
    action: '开始翻牌记忆',
    cardClass: 'hover:border-violet-200 focus-visible:ring-violet-100',
    iconClass: 'bg-violet-100 text-violet-600',
    tagClass: 'bg-violet-50 text-violet-600',
    linkClass: 'text-violet-600',
  },
  {
    name: 'waterSort',
    title: '倒水排序',
    icon: Droplets,
    description: '在试管之间倒水，把每种颜色各自归为一管。关卡保证可解，支持三档难度、撤销与限时挑战。',
    tags: ['同色归类', '可解关卡', '限时挑战'],
    action: '开始倒水排序',
    cardClass: 'hover:border-sky-200 focus-visible:ring-sky-100',
    iconClass: 'bg-sky-100 text-sky-600',
    tagClass: 'bg-sky-50 text-sky-600',
    linkClass: 'text-sky-600',
  },
  {
    name: 'spotDifferences',
    title: '图片找茬',
    icon: Search,
    description: '从图库或上传图片生成两幅画面，在限时内找到所有差异。支持随机图片、音频干扰和三档难度。',
    tags: ['自动生成差异', '双图对照', '限时找茬'],
    action: '开始图片找茬',
    cardClass: 'hover:border-emerald-200 focus-visible:ring-emerald-100',
    iconClass: 'bg-emerald-100 text-emerald-600',
    tagClass: 'bg-emerald-50 text-emerald-600',
    linkClass: 'text-emerald-600',
  },
  {
    name: 'videoQuizPuzzle',
    title: '画面拼图挑战',
    icon: Puzzle,
    description: '使用视频截帧、图片管理中的图片或自己上传的图片，选择难度并限时还原。超时后完整观看本轮视频，或转盘抽取惩罚退出。',
    tags: ['视频与图片', '三档难度', '限时还原'],
    action: '进入拼图挑战',
    cardClass: 'hover:border-indigo-200 focus-visible:ring-indigo-100',
    iconClass: 'bg-indigo-100 text-indigo-600',
    tagClass: 'bg-indigo-50 text-indigo-600',
    linkClass: 'text-indigo-600',
  },
  {
    name: 'videoQuizMemory',
    title: '人物服装记忆挑战',
    label: '01 / MEMORY',
    icon: Brain,
    description: '你还记得人物的穿搭吗？在随机视频的干扰下，凭记忆辨认服装、鞋袜、配色与造型细节。',
    tags: ['限时答题', '随机干扰', '递进式惩罚'],
    action: '进入记忆挑战',
    cardClass: 'hover:border-violet-200 focus-visible:ring-violet-100',
    iconClass: 'bg-violet-100 text-violet-600',
    tagClass: 'bg-violet-50 text-violet-600',
    linkClass: 'text-violet-600',
  },
  {
    name: 'videoQuizWatch',
    title: '随机视频观看挑战',
    label: '02 / WATCH',
    icon: Shuffle,
    description: '把下一条交给随机。设定本轮观看数量，无重复抽取视频，按顺序完整看完，完成你的观看目标。',
    tags: ['自选数量', '无重复抽取', '完整观看'],
    action: '进入观看挑战',
    cardClass: 'hover:border-cyan-200 focus-visible:ring-cyan-100',
    iconClass: 'bg-cyan-100 text-cyan-600',
    tagClass: 'bg-cyan-50 text-cyan-700',
    linkClass: 'text-cyan-700',
  },
]
</script>

