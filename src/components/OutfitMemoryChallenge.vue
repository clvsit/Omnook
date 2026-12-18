<template>
  <section class="outfit-memory-page">
    <header class="mb-6 flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
      <div>
        <div class="mb-2 flex items-center gap-2 text-sm font-bold tracking-[0.12em] text-violet-600">
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-violet-100">
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M9 11.5 11 14l4-5m6 3a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
          </span>
          OUTFIT MEMORY
        </div>
        <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">人物服装记忆挑战</h1>
        <p class="mt-2 text-sm text-slate-500 md:text-base">随机视频会持续播放作为干扰，请凭记忆辨认人物的服装、鞋袜、配色与造型细节</p>
      </div>

      <div v-if="catalog.length" class="grid min-w-0 gap-3 sm:grid-cols-[minmax(260px,1fr)_150px] xl:min-w-[520px]">
        <label class="block min-w-0">
          <span class="mb-1.5 block text-xs font-semibold text-slate-500">选择题库</span>
          <select v-model="selectedQuizId" class="w-full rounded-2xl border border-white bg-white/90 px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm outline-none transition focus:border-violet-300 focus:ring-4 focus:ring-violet-100" @change="loadQuiz(selectedQuizId)">
            <option v-for="item in catalog" :key="item.id" :value="item.id">
              {{ item.title }}（{{ item.questionCount }} 题）
            </option>
          </select>
        </label>
        <label v-if="questionCountOptions.length" class="block min-w-0">
          <span class="mb-1.5 block text-xs font-semibold text-slate-500">随机抽取题量</span>
          <select v-model.number="selectedQuestionCount" class="w-full rounded-2xl border border-white bg-white/90 px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm outline-none transition focus:border-violet-300 focus:ring-4 focus:ring-violet-100" @change="restartQuiz">
            <option v-for="option in questionCountOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </label>
      </div>
    </header>

    <div v-if="loading" class="flex min-h-[520px] items-center justify-center rounded-3xl border border-white/70 bg-white/80 shadow-xl shadow-violet-100/60">
      <div class="text-center">
        <span class="loading loading-spinner loading-lg text-violet-500"></span>
        <p class="mt-4 text-sm font-medium text-slate-500">正在准备视频题库…</p>
      </div>
    </div>

    <div v-else-if="errorMessage" class="flex min-h-[420px] items-center justify-center rounded-3xl border border-rose-100 bg-white/90 p-8 text-center shadow-xl shadow-rose-100/50">
      <div>
        <span class="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-50 text-rose-500">
          <svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.7 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z" /></svg>
        </span>
        <h2 class="mt-4 text-lg font-bold text-slate-800">暂时无法打开题库</h2>
        <p class="mt-2 max-w-lg text-sm leading-6 text-slate-500">{{ errorMessage }}</p>
        <button type="button" class="mt-5 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-600" @click="loadCatalog">重新加载</button>
      </div>
    </div>

    <div v-else-if="quiz && !isFinished" class="grid items-start gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(380px,0.85fr)]">
      <div class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-violet-100/70 backdrop-blur">
        <div class="relative aspect-video overflow-hidden bg-[#090b12]">
          <video
            v-if="activeClip"
            ref="interferenceVideo"
            :key="activeClip.id"
            :src="mediaUrl(activeClip.videoUrl)"
            class="pointer-events-none absolute inset-0 h-full w-full select-none object-contain"
            :muted="interferenceMuted"
            autoplay
            loop
            playsinline
            preload="auto"
            disablepictureinpicture
            controlslist="nodownload noplaybackrate noremoteplayback"
            @loadeddata="forceVideoPlayback"
            @contextmenu.prevent
          ></video>
          <div v-else class="absolute inset-0 flex items-center justify-center text-sm text-slate-400">暂无可播放的随机干扰片段</div>
          <div v-if="activeClip" class="pointer-events-none absolute right-4 top-4 flex items-center gap-2 rounded-full border border-rose-300/20 bg-rose-600/80 px-3 py-1.5 text-xs font-bold text-white shadow-lg backdrop-blur">
            <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-white"></span>
            循环干扰 · 不可暂停
          </div>
        </div>

        <div class="flex items-center justify-between gap-3 border-t border-slate-800 bg-slate-950 px-4 py-3 text-xs text-slate-400 md:px-6">
          <span>当前播放内容仅作为随机干扰，不是题目参考</span>
          <span class="font-semibold text-rose-300">请根据人物服装记忆作答</span>
        </div>
      </div>

      <aside class="rounded-3xl border border-white/70 bg-white/90 p-5 shadow-xl shadow-violet-100/70 backdrop-blur md:p-7 xl:sticky xl:top-6">
        <div class="mb-6">
          <div class="flex items-center justify-between text-xs font-semibold">
            <span class="text-violet-600">第 {{ currentIndex + 1 }} / {{ quiz.questions.length }} 题</span>
            <span class="flex items-center gap-2 rounded-full px-2.5 py-1 font-bold tabular-nums transition" :class="timeLeft <= 3 ? 'animate-pulse bg-rose-100 text-rose-600' : 'bg-slate-100 text-slate-500'">
              <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 7v5l3 2" /></svg>
              {{ timeLeft }} 秒
            </span>
          </div>
          <div class="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
            <div class="h-full rounded-full bg-gradient-to-r from-violet-500 to-fuchsia-500 transition-all duration-500" :style="{ width: `${progressPercent}%` }"></div>
          </div>
          <div class="mt-2 h-1.5 overflow-hidden rounded-full bg-rose-50">
            <div class="h-full rounded-full bg-gradient-to-r from-amber-400 to-rose-500 transition-all duration-1000 ease-linear" :style="{ width: `${timePercent}%` }"></div>
          </div>
          <div class="mt-3 rounded-2xl border px-3.5 py-3 transition" :class="penaltyProfile.liveClass">
            <div class="flex items-center justify-between gap-3 text-xs font-bold">
              <span>累计答错 {{ wrongCount }} 题</span>
              <span>{{ penaltyProfile.label }}</span>
            </div>
            <div class="mt-2 grid grid-cols-4 gap-1.5">
              <span v-for="level in 4" :key="level" class="h-1.5 rounded-full transition" :class="level <= penaltyLevel ? penaltyProfile.barClass : 'bg-slate-200/70'"></span>
            </div>
          </div>
        </div>

        <span class="inline-flex items-center rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">服装记忆题 · 可选择多个答案</span>
        <h2 class="mt-4 text-xl font-bold leading-8 text-slate-850 md:text-2xl">{{ currentQuestion.question }}</h2>

        <div class="mt-6 space-y-3">
          <button
            v-for="(option, index) in currentQuestion.options"
            :key="index"
            type="button"
            class="flex w-full items-start gap-3 rounded-2xl border p-4 text-left transition"
            :class="optionClass(index)"
            :disabled="submitted"
            @click="toggleOption(index)"
          >
            <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-bold" :class="optionBadgeClass(index)">{{ optionLetters[index] }}</span>
            <span class="pt-0.5 text-sm font-semibold leading-6">{{ option }}</span>
          </button>
        </div>

        <div v-if="submitted" class="mt-5 rounded-2xl border p-4" :class="answerWasCorrect ? 'border-emerald-200 bg-emerald-50' : 'border-rose-200 bg-rose-50'">
          <div class="flex items-center gap-2 font-bold" :class="answerWasCorrect ? 'text-emerald-700' : 'text-rose-700'">
            <span>{{ timedOut ? '答题超时' : answerWasCorrect ? '回答正确' : '答案还差一点' }}</span>
          </div>
          <p class="mt-2 text-sm leading-6 text-slate-600">{{ currentQuestion.explanation }}</p>
          <p v-if="!answerWasCorrect" class="mt-2 text-xs font-bold text-rose-600">惩罚值 +1，当前为「{{ penaltyProfile.label }}」</p>
        </div>

        <button
          v-if="!submitted"
          type="button"
          class="mt-6 w-full rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-600 px-5 py-3.5 text-sm font-bold text-white shadow-lg shadow-violet-200 transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0"
          :disabled="selectedAnswers.length === 0"
          @click="submitAnswer"
        >
          提交答案
        </button>
        <button v-else type="button" class="mt-6 w-full rounded-2xl bg-slate-900 px-5 py-3.5 text-sm font-bold text-white transition hover:bg-violet-700" @click="nextQuestion">
          {{ currentIndex === quiz.questions.length - 1 ? '查看答题结果' : '下一题' }}
        </button>
      </aside>
    </div>

    <div v-else-if="quiz && isFinished" class="rounded-3xl border border-white/70 bg-white/90 px-6 py-14 text-center shadow-xl shadow-violet-100/70 md:px-12">
      <span class="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-gradient-to-br from-amber-300 to-orange-400 text-4xl shadow-lg shadow-amber-200">🏆</span>
      <p class="mt-6 text-sm font-bold uppercase tracking-[0.18em] text-violet-500">挑战完成</p>
      <h2 class="mt-2 text-3xl font-bold text-slate-900">{{ resultTitle }}</h2>
      <p class="mt-3 text-slate-500">本轮随机抽取 {{ quiz.questions.length }} 题，你答对了 {{ correctCount }} 题，正确率 {{ scorePercent }}%</p>
      <div class="mx-auto mt-8 grid max-w-2xl grid-cols-2 gap-3 md:grid-cols-4">
        <div class="rounded-2xl bg-violet-50 p-4"><p class="text-2xl font-bold text-violet-700">{{ quiz.questions.length }}</p><p class="mt-1 text-xs text-violet-400">总题数</p></div>
        <div class="rounded-2xl bg-emerald-50 p-4"><p class="text-2xl font-bold text-emerald-700">{{ correctCount }}</p><p class="mt-1 text-xs text-emerald-400">答对</p></div>
        <div class="rounded-2xl bg-rose-50 p-4"><p class="text-2xl font-bold text-rose-700">{{ wrongCount }}</p><p class="mt-1 text-xs text-rose-400">答错</p></div>
        <div class="rounded-2xl p-4" :class="penaltyProfile.resultClass"><p class="text-2xl font-bold">Lv.{{ penaltyLevel }}</p><p class="mt-1 text-xs opacity-70">{{ penaltyProfile.label }}</p></div>
      </div>

      <div class="mx-auto mt-6 max-w-2xl rounded-3xl border p-5 text-left md:p-6" :class="penaltyProfile.panelClass">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="text-xs font-bold uppercase tracking-[0.16em] opacity-60">PUNISHMENT PLAN</p>
            <h3 class="mt-1 text-xl font-bold">{{ penaltyProfile.title }}</h3>
          </div>
          <span class="rounded-full bg-white/70 px-3 py-1 text-xs font-bold shadow-sm">答错越多，任务越重</span>
        </div>

        <ul class="mt-4 space-y-2.5">
          <li v-for="(task, index) in punishmentTasks" :key="task" class="flex items-start gap-3 rounded-2xl bg-white/65 px-4 py-3 text-sm font-semibold leading-6">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-white text-xs font-black shadow-sm">{{ index + 1 }}</span>
            <span>{{ task }}</span>
          </li>
        </ul>

        <div v-if="punishmentReference" class="mt-4 rounded-2xl border border-white/80 bg-white/55 p-4">
          <p class="text-xs font-bold opacity-60">本轮对应造型参考</p>
          <p class="mt-1 text-sm font-bold">{{ punishmentReference.title }}</p>
          <p class="mt-1 text-sm leading-6 opacity-75">{{ punishmentReference.details }}</p>
        </div>
      </div>
      <button type="button" class="mt-8 rounded-2xl bg-slate-900 px-7 py-3 text-sm font-bold text-white transition hover:bg-violet-700" @click="restartQuiz">重新抽题挑战</button>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { MEDIA_API_BASE } from '../api/client.js'

const API_BASE = MEDIA_API_BASE
const route = useRoute()
const optionLetters = ['A', 'B', 'C', 'D', 'E', 'F']
const penaltyProfiles = [
  {
    label: '无惩罚',
    title: '本轮顺利过关',
    liveClass: 'border-emerald-100 bg-emerald-50 text-emerald-700',
    barClass: 'bg-emerald-400',
    resultClass: 'bg-emerald-50 text-emerald-700',
    panelClass: 'border-emerald-100 bg-emerald-50 text-emerald-800'
  },
  {
    label: '轻度 · 知识补习',
    title: '服装知识补习',
    liveClass: 'border-amber-100 bg-amber-50 text-amber-700',
    barClass: 'bg-amber-400',
    resultClass: 'bg-amber-50 text-amber-700',
    panelClass: 'border-amber-100 bg-amber-50 text-amber-900'
  },
  {
    label: '中度 · 舞蹈练习',
    title: '知识复习 + 舞蹈练习',
    liveClass: 'border-orange-100 bg-orange-50 text-orange-700',
    barClass: 'bg-orange-400',
    resultClass: 'bg-orange-50 text-orange-700',
    panelClass: 'border-orange-100 bg-orange-50 text-orange-900'
  },
  {
    label: '重度 · 女装挑战',
    title: '对应女装造型挑战',
    liveClass: 'border-fuchsia-100 bg-fuchsia-50 text-fuchsia-700',
    barClass: 'bg-fuchsia-500',
    resultClass: 'bg-fuchsia-50 text-fuchsia-700',
    panelClass: 'border-fuchsia-100 bg-fuchsia-50 text-fuchsia-900'
  },
  {
    label: '严厉 · 综合惩罚',
    title: '女装、舞蹈与知识综合挑战',
    liveClass: 'border-rose-200 bg-rose-50 text-rose-700',
    barClass: 'bg-rose-500',
    resultClass: 'bg-rose-50 text-rose-700',
    panelClass: 'border-rose-200 bg-rose-50 text-rose-900'
  }
]
const props = defineProps({
  initialQuizId: {
    type: String,
    default: ''
  }
})

const catalog = ref([])
const selectedQuizId = ref('')
const quizBank = ref(null)
const quiz = ref(null)
const selectedQuestionCount = ref(10)
const loading = ref(true)
const errorMessage = ref('')
const currentIndex = ref(0)
const selectedAnswers = ref([])
const submitted = ref(false)
const results = ref([])
const isFinished = ref(false)
const activeClipId = ref(null)
const timeLeft = ref(10)
const timedOut = ref(false)
const interferenceVideo = ref(null)
const interferenceMuted = ref(false)
let requestVersion = 0
let countdownTimer = null
let autoAdvanceTimer = null
let playbackWatchdogTimer = null
let allowVideoPause = false

const currentQuestion = computed(() => quiz.value?.questions?.[currentIndex.value] || {})
const questionCountOptions = computed(() => {
  const total = quizBank.value?.questions?.length || 0
  if (!total) return []
  const counts = [5, 10, 20, 30, 50].filter(count => count < total)
  return [
    ...counts.map(count => ({ value: count, label: `${count} 题` })),
    { value: total, label: `全部（${total} 题）` }
  ]
})
const clipMap = computed(() => new Map((quiz.value?.clips || []).map(clip => [clip.id, clip])))
const activeClip = computed(() => clipMap.value.get(activeClipId.value) || quiz.value?.clips?.[0] || null)
const correctCount = computed(() => results.value.filter(Boolean).length)
const wrongCount = computed(() => results.value.filter(result => result === false).length)
const penaltyLevel = computed(() => {
  if (wrongCount.value === 0) return 0
  const total = Math.max(1, quiz.value?.questions?.length || 1)
  const wrongRate = wrongCount.value / total
  if (wrongRate <= 0.2) return 1
  if (wrongRate <= 0.4) return 2
  if (wrongRate <= 0.7) return 3
  return 4
})
const penaltyProfile = computed(() => penaltyProfiles[penaltyLevel.value])
const missedQuestions = computed(() => (quiz.value?.questions || []).filter((question, index) => results.value[index] === false))
const punishmentReference = computed(() => {
  const question = [...missedQuestions.value].reverse().find(item => item.sourceQuizTitle || item.explanation)
  if (!question) return null
  const answers = (question.correctAnswers || [])
    .map(index => question.options?.[index])
    .filter(Boolean)
  return {
    title: question.sourceQuizTitle || '本轮错题对应造型',
    details: answers.length ? `正确的服装线索：${answers.join('、')}` : question.explanation
  }
})
const punishmentTasks = computed(() => {
  const level = penaltyLevel.value
  const referenceTitle = punishmentReference.value?.title || '本轮错题对应视频'
  if (level === 0) return ['本轮没有错题，无需接受惩罚。']
  if (level === 1) {
    return [`复习全部 ${wrongCount.value} 道错题，并口述每套造型的颜色、款式和鞋袜三个细节。`]
  }
  if (level === 2) {
    return [
      `复习全部 ${wrongCount.value} 道错题，整理至少 5 个服装知识点。`,
      `从「${referenceTitle}」选择一段舞蹈，连续练习 60 秒。`
    ]
  }
  if (level === 3) {
    return [
      `从「${referenceTitle}」错题对应造型中选择一套女装，尽量还原颜色、裙型与鞋袜搭配。`,
      '穿着所选造型完成 90 秒舞蹈练习。',
      `复盘全部 ${wrongCount.value} 道错题，并写下至少 5 条服装辨认要点。`
    ]
  }
  return [
    '从本轮错题中选择两套女装造型，完整比较上衣、裙装、鞋袜和配色差异。',
    `选择其中一套完成穿搭，并连续练习 3 分钟对应舞蹈。`,
    `复习全部 ${wrongCount.value} 道错题，整理至少 10 条服装知识点后再重新挑战。`
  ]
})
const progressPercent = computed(() => quiz.value?.questions?.length ? ((currentIndex.value + 1) / quiz.value.questions.length) * 100 : 0)
const currentIsCorrect = computed(() => equalAnswers(selectedAnswers.value, currentQuestion.value.correctAnswers || []))
const answerWasCorrect = computed(() => submitted.value && !timedOut.value && currentIsCorrect.value)
const timePercent = computed(() => Math.max(0, Math.min(100, timeLeft.value * 10)))
const scorePercent = computed(() => quiz.value?.questions?.length ? Math.round((correctCount.value / quiz.value.questions.length) * 100) : 0)
const resultTitle = computed(() => scorePercent.value >= 80 ? '服装记忆非常出色' : scorePercent.value >= 60 ? '不错，造型细节记得很牢' : '再熟悉一下人物造型吧')

function mediaUrl(path) {
  return path?.startsWith('http') ? path : `${API_BASE}${path || ''}`
}

function equalAnswers(left, right) {
  if (left.length !== right.length) return false
  const expected = new Set(right)
  return left.every(value => expected.has(value))
}

function syncActiveClip() {
  releaseInterferenceVideo()
  const clips = quiz.value?.clips || []
  if (!clips.length) {
    activeClipId.value = null
    return
  }
  const candidates = clips.length > 1 ? clips.filter(clip => clip.id !== activeClipId.value) : clips
  activeClipId.value = candidates[Math.floor(Math.random() * candidates.length)]?.id ?? clips[0].id
}

function releaseInterferenceVideo() {
  const player = interferenceVideo.value
  if (!player) return
  try {
    player.pause()
    player.removeAttribute('src')
    player.load()
  } catch {
    // 节点正在切换时忽略浏览器媒体清理错误。
  }
}

function startCountdown() {
  stopCountdown()
  timeLeft.value = 10
  timedOut.value = false
  countdownTimer = window.setInterval(() => {
    if (submitted.value || isFinished.value) {
      stopCountdown()
      return
    }
    timeLeft.value = Math.max(0, timeLeft.value - 1)
    if (timeLeft.value === 0) handleTimeout()
  }, 1000)
}

function stopCountdown() {
  window.clearInterval(countdownTimer)
  countdownTimer = null
}

function handleTimeout() {
  stopCountdown()
  timedOut.value = true
  submitted.value = true
  results.value[currentIndex.value] = false
  window.clearTimeout(autoAdvanceTimer)
  autoAdvanceTimer = window.setTimeout(nextQuestion, 650)
}

function forceVideoPlayback(event) {
  if (allowVideoPause || loading.value || isFinished.value) return
  const player = event?.target || interferenceVideo.value
  if (!player || player !== interferenceVideo.value || !player.isConnected || !player.getAttribute('src')) return
  player.volume = 0.65
  const attempt = player.play()
  if (attempt?.catch) {
    attempt.catch(() => {
      interferenceMuted.value = true
      player.muted = true
      player.play().catch(() => {})
    })
  }
}

function startPlaybackWatchdog() {
  window.clearInterval(playbackWatchdogTimer)
  playbackWatchdogTimer = window.setInterval(() => {
    const player = interferenceVideo.value
    if (!allowVideoPause && !loading.value && !isFinished.value && player?.paused) {
      forceVideoPlayback()
    }
  }, 600)
}

async function loadCatalog() {
  const version = ++requestVersion
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await fetch(`${API_BASE}/api/video-quiz/catalog`)
    const data = await response.json()
    if (!response.ok) throw new Error(data.detail || '题库列表读取失败')
    if (version !== requestVersion) return
    catalog.value = data.quizzes || []
    if (!catalog.value.length) throw new Error('还没有已完成的视频题库，请先生成题目。')
    const wantedId = props.initialQuizId || String(route.query.quiz || '')
    const requested = catalog.value.find(item => item.id === wantedId)
    selectedQuizId.value = requested?.id || catalog.value[0].id
    await loadQuiz(selectedQuizId.value, version)
  } catch (error) {
    if (version === requestVersion) errorMessage.value = error.message || '后端服务暂时不可用'
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

async function loadQuiz(runId, parentVersion = null) {
  const version = parentVersion ?? ++requestVersion
  allowVideoPause = true
  stopCountdown()
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await fetch(`${API_BASE}/api/video-quiz/${encodeURIComponent(runId)}`)
    const data = await response.json()
    if (!response.ok) throw new Error(data.detail || '题库读取失败')
    if (version !== requestVersion) return
    quizBank.value = data
    selectedQuestionCount.value = Math.min(10, data.questions?.length || 10)
    restartQuiz()
  } catch (error) {
    if (version === requestVersion) errorMessage.value = error.message || '题库读取失败'
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

function toggleOption(index) {
  const next = new Set(selectedAnswers.value)
  next.has(index) ? next.delete(index) : next.add(index)
  selectedAnswers.value = [...next].sort((a, b) => a - b)
}

function submitAnswer() {
  if (!selectedAnswers.value.length || submitted.value) return
  const isCorrect = currentIsCorrect.value
  stopCountdown()
  timedOut.value = false
  submitted.value = true
  results.value[currentIndex.value] = isCorrect
}

function nextQuestion() {
  window.clearTimeout(autoAdvanceTimer)
  autoAdvanceTimer = null
  if (currentIndex.value >= quiz.value.questions.length - 1) {
    stopCountdown()
    allowVideoPause = true
    isFinished.value = true
    return
  }
  currentIndex.value += 1
  selectedAnswers.value = []
  submitted.value = false
  syncActiveClip()
  startCountdown()
}

function restartQuiz() {
  window.clearTimeout(autoAdvanceTimer)
  autoAdvanceTimer = null
  const bank = quizBank.value
  if (!bank?.questions?.length) return
  const requestedCount = Math.max(1, Math.min(Number(selectedQuestionCount.value) || 10, bank.questions.length))
  quiz.value = {
    ...bank,
    questions: shuffle(bank.questions).slice(0, requestedCount)
  }
  allowVideoPause = false
  currentIndex.value = 0
  selectedAnswers.value = []
  submitted.value = false
  results.value = []
  isFinished.value = false
  syncActiveClip()
  startCountdown()
}

function shuffle(items) {
  const shuffled = [...items]
  for (let index = shuffled.length - 1; index > 0; index -= 1) {
    const randomIndex = Math.floor(Math.random() * (index + 1))
    ;[shuffled[index], shuffled[randomIndex]] = [shuffled[randomIndex], shuffled[index]]
  }
  return shuffled
}

function optionClass(index) {
  const selected = selectedAnswers.value.includes(index)
  if (submitted.value && currentQuestion.value.correctAnswers?.includes(index)) return 'border-emerald-300 bg-emerald-50 text-emerald-800'
  if (submitted.value && selected) return 'border-rose-300 bg-rose-50 text-rose-800'
  if (selected) return 'border-violet-400 bg-violet-50 text-violet-800 ring-4 ring-violet-100'
  return 'border-slate-150 bg-white text-slate-600 hover:border-violet-200 hover:bg-violet-50/50'
}

function optionBadgeClass(index) {
  const selected = selectedAnswers.value.includes(index)
  if (submitted.value && currentQuestion.value.correctAnswers?.includes(index)) return 'bg-emerald-500 text-white'
  if (submitted.value && selected) return 'bg-rose-500 text-white'
  if (selected) return 'bg-violet-600 text-white'
  return 'bg-slate-100 text-slate-500'
}

onMounted(() => {
  startPlaybackWatchdog()
  loadCatalog()
})

onBeforeUnmount(() => {
  requestVersion += 1
  allowVideoPause = true
  stopCountdown()
  window.clearTimeout(autoAdvanceTimer)
  window.clearInterval(playbackWatchdogTimer)
  releaseInterferenceVideo()
})
</script>

<style scoped>
.text-slate-850 { color: #172033; }
.border-slate-150 { border-color: #e8edf4; }
</style>
