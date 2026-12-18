<template>
  <section class="asr-page">
    <header v-if="!embedded" class="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div class="mb-2 flex items-center gap-2 text-sm font-semibold text-blue-600">
          <span class="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-blue-100">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" d="M4 12v2m4-6v8m4-12v16m4-13v10m4-7v4" />
            </svg>
          </span>
          CHINESE ASR
        </div>
        <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">音频转文字</h1>
        <p class="mt-2 text-sm text-slate-500 md:text-base">上传音频，实时查看中文识别结果</p>
      </div>

      <div class="flex items-center gap-2 rounded-full border border-slate-200 bg-white/80 px-4 py-2 text-sm text-slate-600 shadow-sm">
        <span class="relative flex h-2.5 w-2.5">
          <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-50"></span>
          <span class="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500"></span>
        </span>
        流式识别已就绪
      </div>
    </header>

    <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/70 bg-white/80 px-4 py-3 shadow-sm backdrop-blur">
      <div class="flex items-center gap-3">
        <span class="relative flex h-9 w-9 items-center justify-center rounded-xl" :class="modelState === 'loaded' ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-100 text-slate-500'">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M9 3h6v3H9V3ZM7 6h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2Zm2 5h6m-6 4h4" /></svg>
          <span v-if="modelState === 'loading' || modelState === 'unloading'" class="absolute inset-0 animate-ping rounded-xl border border-blue-400/50"></span>
        </span>
        <div>
          <p class="text-sm font-semibold text-slate-700">Whisper 模型 · {{ modelStateLabel }}</p>
          <p class="mt-0.5 text-xs" :class="modelError ? 'text-rose-500' : 'text-slate-400'">{{ modelError || modelStateDescription }}</p>
        </div>
      </div>
      <button v-if="modelState === 'error' || modelState === 'unloaded'" type="button" class="rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm disabled:opacity-50" :disabled="modelState === 'loading'" @click="loadAsrModel">加载模型</button>
      <button v-else-if="modelState === 'loaded' && !isWorking" type="button" class="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-500 transition hover:border-rose-200 hover:text-rose-500" @click="deactivateModel">释放显存</button>
    </div>

    <div class="mb-6 grid grid-cols-3 overflow-hidden rounded-2xl border border-white/70 bg-white/70 shadow-sm backdrop-blur">
      <div v-for="(step, index) in steps" :key="step.label" class="relative flex items-center justify-center gap-3 px-3 py-4">
        <span
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold transition-colors"
          :class="stepClass(index)"
        >
          <svg v-if="index < currentStep" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3">
            <path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" />
          </svg>
          <span v-else>{{ index + 1 }}</span>
        </span>
        <div class="hidden sm:block">
          <p class="text-sm font-semibold" :class="index <= currentStep ? 'text-slate-800' : 'text-slate-400'">{{ step.label }}</p>
          <p class="text-xs text-slate-400">{{ step.description }}</p>
        </div>
        <span v-if="index < steps.length - 1" class="absolute right-0 top-1/2 h-8 w-px -translate-y-1/2 bg-slate-200"></span>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-[400px_minmax(0,1fr)]">
      <div class="space-y-5">
        <div class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur">
          <div class="border-b border-slate-100 px-6 py-5">
            <h2 class="flex items-center gap-2 text-lg font-bold text-slate-800">
              <svg class="h-5 w-5 text-blue-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 16V4m0 0L7 9m5-5 5 5M5 15v4a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-4" />
              </svg>
              上传音频
            </h2>
            <p class="mt-1 text-sm text-slate-400">选择需要识别的本地音频文件</p>
          </div>

          <div class="p-6">
            <input ref="fileInput" class="hidden" type="file" :accept="acceptedAudioTypes" @change="onFileChange" />

            <button
              v-if="!audioFile"
              type="button"
              class="group flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed px-5 py-10 text-center transition-all"
              :class="isDragging ? 'border-blue-500 bg-blue-50 shadow-inner' : 'border-slate-200 bg-slate-50/70 hover:border-blue-400 hover:bg-blue-50/60'"
              @click="fileInput?.click()"
              @dragover.prevent="isDragging = true"
              @dragleave.prevent="isDragging = false"
              @drop.prevent="onDrop"
            >
              <span class="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-white text-blue-600 shadow-md shadow-blue-100 transition-transform group-hover:-translate-y-1">
                <svg class="h-8 w-8" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l10-2v13M9 9l10-2M9 18c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Zm10-2c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Z" />
                </svg>
              </span>
              <span class="font-semibold text-slate-700">拖拽音频到这里</span>
              <span class="mt-1 text-sm text-slate-400">或点击选择文件</span>
              <span class="mt-4 rounded-full bg-white px-3 py-1 text-xs text-slate-400 shadow-sm">MP3、WAV、M4A、MP4、FLAC · 最大 500 MB</span>
            </button>

            <div v-else class="rounded-2xl border border-blue-100 bg-gradient-to-br from-blue-50 to-indigo-50/60 p-4">
              <div class="flex items-start gap-3">
                <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-md shadow-blue-200">
                  <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l10-2v13M9 9l10-2M9 18c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Zm10-2c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Z" />
                  </svg>
                </span>
                <div class="min-w-0 flex-1">
                  <p class="truncate font-semibold text-slate-800" :title="audioFile.name">{{ audioFile.name }}</p>
                  <p class="mt-1 text-xs text-slate-500">{{ formatBytes(audioFile.size) }}<span v-if="audioDuration"> · {{ formatDuration(audioDuration) }}</span></p>
                </div>
                <button type="button" class="rounded-lg p-1.5 text-slate-400 transition hover:bg-white hover:text-rose-500" title="移除文件" :disabled="isWorking" @click="removeFile">
                  <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" d="m6 6 12 12M18 6 6 18" />
                  </svg>
                </button>
              </div>

              <div class="my-4 flex h-10 items-center justify-center gap-1 overflow-hidden rounded-xl bg-white/70 px-3">
                <span v-for="(height, index) in waveform" :key="index" class="w-1 rounded-full bg-blue-400/80" :style="{ height: `${height}px` }"></span>
              </div>
              <audio :src="audioUrl" controls preload="metadata" class="h-9 w-full" @loadedmetadata="onMetadataLoaded"></audio>
            </div>

            <p v-if="validationError" class="mt-3 flex items-center gap-2 text-sm text-rose-600">
              <svg class="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 8v4m0 4h.01" />
              </svg>
              {{ validationError }}
            </p>
          </div>
        </div>

        <div class="rounded-3xl border border-white/70 bg-white/90 p-6 shadow-xl shadow-slate-200/60 backdrop-blur">
          <div class="mb-5 flex items-center justify-between">
            <div>
              <p class="font-bold text-slate-800">识别设置</p>
              <p class="mt-1 text-xs text-slate-400">优化中文文本的可读性</p>
            </div>
            <span class="rounded-lg bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-600">简体中文</span>
          </div>

          <label class="flex cursor-pointer items-center justify-between gap-4 py-2">
            <span>
              <span class="block text-sm font-medium text-slate-700">智能标点</span>
              <span class="mt-0.5 block text-xs text-slate-400">自动添加逗号、句号等标点</span>
            </span>
            <input v-model="enablePunctuation" type="checkbox" class="peer sr-only" />
            <span class="relative h-6 w-11 shrink-0 rounded-full bg-slate-200 transition peer-checked:bg-blue-600 after:absolute after:left-0.5 after:top-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:shadow after:transition-all peer-checked:after:translate-x-5"></span>
          </label>

          <label class="mt-2 flex cursor-pointer items-center justify-between gap-4 border-t border-slate-100 pt-4">
            <span>
              <span class="block text-sm font-medium text-slate-700">数字规范化</span>
              <span class="mt-0.5 block text-xs text-slate-400">将口语数字转换为阿拉伯数字</span>
            </span>
            <input v-model="normalizeNumbers" type="checkbox" class="peer sr-only" />
            <span class="relative h-6 w-11 shrink-0 rounded-full bg-slate-200 transition peer-checked:bg-blue-600 after:absolute after:left-0.5 after:top-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:shadow after:transition-all peer-checked:after:translate-x-5"></span>
          </label>

          <button
            v-if="!isWorking"
            type="button"
            class="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-3.5 font-semibold text-white shadow-lg shadow-blue-200 transition hover:-translate-y-0.5 hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0"
            :disabled="!audioFile || modelState !== 'loaded'"
            @click="startTranscription"
          >
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="m8 5 11 7-11 7V5Z" />
            </svg>
            开始识别
          </button>
          <button v-else type="button" class="mt-6 flex w-full items-center justify-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-5 py-3.5 font-semibold text-rose-600 transition hover:bg-rose-100" @click="stopTranscription">
            <span class="h-3.5 w-3.5 rounded-sm bg-current"></span>
            停止识别
          </button>

          <p v-if="requestError" class="mt-4 rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm leading-6 text-rose-600">{{ requestError }}</p>
        </div>
      </div>

      <div class="flex min-h-[640px] flex-col overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-6 py-5">
          <div>
            <div class="flex items-center gap-3">
              <h2 class="text-lg font-bold text-slate-800">识别结果</h2>
              <span class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold" :class="statusBadge.className">
                <span class="h-1.5 w-1.5 rounded-full bg-current" :class="isWorking ? 'animate-pulse' : ''"></span>
                {{ statusBadge.label }}
              </span>
            </div>
            <p class="mt-1 text-sm text-slate-400">左侧显示时间段，右侧实时追加识别内容</p>
          </div>
          <div class="flex items-center gap-2">
            <button type="button" class="result-action" :disabled="!transcript" title="复制文本" @click="copyTranscript">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="8" y="8" width="11" height="11" rx="2" /><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" />
              </svg>
              {{ copied ? '已复制' : '复制' }}
            </button>
            <button type="button" class="result-action" :disabled="!transcript" title="下载文本" @click="downloadTranscript">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 3v12m0 0 4-4m-4 4-4-4M5 20h14" />
              </svg>
              下载
            </button>
            <button type="button" class="result-action" :disabled="!transcript" title="清空文本" @click="clearTranscript">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 7h16m-10 4v5m4-5v5M9 7l1-3h4l1 3m3 0-1 13H7L6 7" />
              </svg>
              清空
            </button>
          </div>
        </div>

        <div ref="resultPanel" class="relative flex-1 overflow-y-auto p-6 md:p-8">
          <div v-if="!transcript && !isWorking" class="flex h-full min-h-[440px] flex-col items-center justify-center text-center">
            <div class="relative mb-6 flex h-28 w-28 items-center justify-center rounded-full bg-gradient-to-br from-blue-50 to-indigo-100">
              <span class="absolute h-20 w-20 rounded-full border border-blue-200/70"></span>
              <svg class="relative h-12 w-12 text-blue-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z" />
                <path stroke-linecap="round" d="M5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-4 0h8" />
              </svg>
            </div>
            <h3 class="text-lg font-semibold text-slate-700">等待识别音频</h3>
            <p class="mt-2 max-w-sm text-sm leading-6 text-slate-400">上传音频并点击“开始识别”，中文转写内容会实时出现在这里。</p>
          </div>

          <div v-else-if="!transcript && isWorking" class="flex h-full min-h-[440px] flex-col items-center justify-center text-center">
            <div class="mb-6 flex h-20 items-center gap-1.5">
              <span v-for="(height, index) in loadingWaveform" :key="index" class="stream-bar w-1.5 rounded-full bg-blue-500" :style="{ height: `${height}px`, animationDelay: `${index * 90}ms` }"></span>
            </div>
            <p class="font-semibold text-slate-700">正在分析音频内容</p>
            <p class="mt-2 text-sm text-slate-400">首段文字将在识别后立即显示</p>
          </div>

          <div v-else-if="transcriptSegments.length" class="-mx-2 divide-y divide-slate-100">
            <article
              v-for="(segment, index) in transcriptSegments"
              :key="segment.id"
              class="grid grid-cols-[112px_minmax(0,1fr)] gap-4 px-2 py-5 md:grid-cols-[136px_minmax(0,1fr)] md:gap-6"
            >
              <div class="pt-1">
                <time class="inline-flex w-full items-center justify-center whitespace-nowrap rounded-lg border border-blue-100 bg-blue-50 px-2 py-1.5 font-mono text-[11px] font-semibold tabular-nums text-blue-600 md:text-xs">
                  {{ formatTimestamp(segment.start) }}&nbsp;-&nbsp;{{ formatTimestamp(segment.end) }}
                </time>
              </div>
              <p class="min-w-0 whitespace-pre-wrap text-[16px] leading-8 tracking-wide text-slate-700 md:text-[17px]">
                {{ segment.text.trim() }}<span v-if="isWorking && index === transcriptSegments.length - 1" class="ml-1 inline-block h-5 w-0.5 animate-pulse rounded-full bg-blue-500 align-middle"></span>
              </p>
            </article>
          </div>

          <p v-else class="whitespace-pre-wrap text-[17px] leading-9 tracking-wide text-slate-700">
            {{ transcript }}<span v-if="isWorking" class="ml-1 inline-block h-5 w-0.5 animate-pulse rounded-full bg-blue-500 align-middle"></span>
          </p>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/60 px-6 py-4 text-xs text-slate-400">
          <div class="flex items-center gap-5">
            <span><strong class="font-semibold text-slate-600">{{ transcript.length }}</strong> 字</span>
            <span><strong class="font-semibold text-slate-600">{{ elapsedLabel }}</strong> 用时</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="h-2 w-2 rounded-full" :class="isWorking ? 'animate-pulse bg-blue-500' : 'bg-slate-300'"></span>
            {{ footerStatus }}
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { mediaUrl } from '../api/client.js'

defineProps({
  embedded: { type: Boolean, default: false }
})

const ASR_STREAM_URL = import.meta.env.VITE_ASR_STREAM_URL || mediaUrl('/api/asr/stream')
const ASR_STATUS_URL = import.meta.env.VITE_ASR_STATUS_URL || mediaUrl('/api/asr/status')
const ASR_MODEL_LOAD_URL = mediaUrl('/api/asr/model/load')
const ASR_MODEL_UNLOAD_URL = mediaUrl('/api/asr/model/unload')
const MAX_FILE_SIZE = 500 * 1024 * 1024
const acceptedAudioTypes = 'audio/*,video/mp4,.mp3,.wav,.m4a,.mp4,.mpg4,.mpeg4,.m4v,.flac,.aac,.ogg,.opus,.webm'
const allowedExtensions = ['mp3', 'wav', 'm4a', 'mp4', 'mpg4', 'mpeg4', 'm4v', 'flac', 'aac', 'ogg', 'opus', 'webm']

const fileInput = ref(null)
const resultPanel = ref(null)
const audioFile = ref(null)
const audioUrl = ref('')
const audioDuration = ref(0)
const isDragging = ref(false)
const enablePunctuation = ref(true)
const normalizeNumbers = ref(true)
const status = ref('idle')
const transcript = ref('')
const transcriptSegments = ref([])
const validationError = ref('')
const requestError = ref('')
const copied = ref(false)
const elapsedSeconds = ref(0)
const modelState = ref('unloaded')
const modelError = ref('')
const modelInfo = ref(null)

let abortController = null
let elapsedTimer = null
let componentActive = true

const waveform = [10, 18, 14, 26, 34, 17, 28, 20, 32, 15, 24, 36, 22, 13, 29, 19, 33, 25, 12, 20, 31, 17, 27, 14, 22, 10]
const loadingWaveform = [18, 30, 44, 58, 36, 64, 48, 26, 52, 38, 20]
const steps = [
  { label: '上传音频', description: '选择本地文件' },
  { label: '智能识别', description: 'ASR 实时处理' },
  { label: '中文结果', description: '流式输出文本' }
]

const isWorking = computed(() => status.value === 'uploading' || status.value === 'transcribing')
const plainTranscript = computed(() => {
  if (!transcriptSegments.value.length) return transcript.value
  return transcriptSegments.value
    .map((segment) => segment.text.trim())
    .filter(Boolean)
    .join('\n')
})
const currentStep = computed(() => {
  if (status.value === 'completed') return 2
  if (isWorking.value || transcript.value) return 1
  return audioFile.value ? 1 : 0
})
const elapsedLabel = computed(() => {
  const minutes = Math.floor(elapsedSeconds.value / 60).toString().padStart(2, '0')
  const seconds = (elapsedSeconds.value % 60).toString().padStart(2, '0')
  return `${minutes}:${seconds}`
})
const statusBadge = computed(() => {
  const badges = {
    idle: { label: '等待开始', className: 'bg-slate-100 text-slate-500' },
    ready: { label: '文件已就绪', className: 'bg-blue-50 text-blue-600' },
    uploading: { label: '正在上传', className: 'bg-amber-50 text-amber-600' },
    transcribing: { label: '识别中', className: 'bg-blue-50 text-blue-600' },
    completed: { label: '识别完成', className: 'bg-emerald-50 text-emerald-600' },
    stopped: { label: '已停止', className: 'bg-amber-50 text-amber-600' },
    error: { label: '识别失败', className: 'bg-rose-50 text-rose-600' }
  }
  return badges[status.value] || badges.idle
})
const footerStatus = computed(() => {
  if (status.value === 'uploading') return '正在上传音频'
  if (status.value === 'transcribing') return '正在接收识别结果'
  if (status.value === 'completed') return '全部内容已接收'
  if (status.value === 'stopped') return '识别已手动停止'
  if (status.value === 'error') return '请检查识别服务'
  return '等待任务'
})
const modelStateLabel = computed(() => ({ unloaded: '未加载', loading: '加载中', loaded: '已就绪', unloading: '释放中', error: '加载失败' })[modelState.value] || '未知')
const modelStateDescription = computed(() => {
  if (modelState.value === 'loaded') return `${modelInfo.value?.model || 'small'} · ${(modelInfo.value?.device || 'auto').toUpperCase()} · 离开工具后自动释放`
  if (modelState.value === 'loading') return '首次加载可能需要一些时间'
  if (modelState.value === 'unloading') return '正在清理模型与 CUDA 缓存'
  return '选择此工具后按需加载，不常驻显存'
})

async function loadAsrModel() {
  if (modelState.value === 'loading' || modelState.value === 'loaded') return
  modelState.value = 'loading'
  modelError.value = ''
  try {
    const response = await fetch(ASR_MODEL_LOAD_URL, { method: 'POST' })
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.detail || 'Whisper 模型加载失败')
    if (!componentActive) return
    modelInfo.value = result
    modelState.value = 'loaded'
  } catch (error) {
    if (!componentActive) return
    modelState.value = 'error'
    modelError.value = error.message
  }
}

async function deactivateModel() {
  stopTranscription()
  if (modelState.value === 'unloaded') return
  modelState.value = 'unloading'
  try {
    await fetch(ASR_MODEL_UNLOAD_URL, { method: 'POST', keepalive: true })
  } catch {
    // 页面切换时由后端继续完成释放。
  } finally {
    modelInfo.value = null
    modelState.value = 'unloaded'
  }
}

defineExpose({ deactivateModel })

function stepClass(index) {
  if (index < currentStep.value || status.value === 'completed') return 'bg-emerald-500 text-white'
  if (index === currentStep.value) return 'bg-blue-600 text-white shadow-md shadow-blue-200'
  return 'bg-slate-100 text-slate-400'
}

function onFileChange(event) {
  const [file] = event.target.files || []
  if (file) setAudioFile(file)
  if (!audioFile.value && fileInput.value) fileInput.value.value = ''
}

function onDrop(event) {
  isDragging.value = false
  const [file] = event.dataTransfer.files || []
  if (file) setAudioFile(file)
}

function setAudioFile(file) {
  validationError.value = ''
  const extension = file.name.split('.').pop()?.toLowerCase()
  const isAudio = file.type.startsWith('audio/') || allowedExtensions.includes(extension)

  if (!isAudio) {
    validationError.value = '请选择支持的音频文件，或包含音轨的 MP4 文件。'
    return
  }
  if (file.size > MAX_FILE_SIZE) {
    validationError.value = '文件不能超过 500 MB。'
    return
  }

  releaseAudioUrl()
  audioFile.value = file
  audioUrl.value = URL.createObjectURL(file)
  audioDuration.value = 0
  requestError.value = ''
  status.value = 'ready'
}

function removeFile() {
  stopTranscription()
  releaseAudioUrl()
  audioFile.value = null
  audioDuration.value = 0
  transcript.value = ''
  transcriptSegments.value = []
  requestError.value = ''
  validationError.value = ''
  elapsedSeconds.value = 0
  status.value = 'idle'
  if (fileInput.value) fileInput.value.value = ''
}

function releaseAudioUrl() {
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
  audioUrl.value = ''
}

function onMetadataLoaded(event) {
  const duration = event.target.duration
  audioDuration.value = Number.isFinite(duration) ? duration : 0
}

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function formatDuration(seconds) {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60).toString().padStart(2, '0')
  return `${mins}:${secs}`
}

function formatTimestamp(seconds) {
  const totalSeconds = Math.max(0, Math.floor(Number(seconds) || 0))
  const minutes = Math.floor(totalSeconds / 60).toString().padStart(2, '0')
  const remainingSeconds = (totalSeconds % 60).toString().padStart(2, '0')
  return `${minutes}:${remainingSeconds}`
}

function startTimer() {
  stopTimer()
  elapsedSeconds.value = 0
  elapsedTimer = window.setInterval(() => {
    elapsedSeconds.value += 1
  }, 1000)
}

function stopTimer() {
  if (elapsedTimer) window.clearInterval(elapsedTimer)
  elapsedTimer = null
}

async function startTranscription() {
  if (!audioFile.value || isWorking.value) return

  transcript.value = ''
  transcriptSegments.value = []
  requestError.value = ''
  copied.value = false
  status.value = 'uploading'
  abortController = new AbortController()
  startTimer()

  const formData = new FormData()
  formData.append('audio', audioFile.value)
  formData.append('language', 'zh-CN')
  formData.append('punctuation', String(enablePunctuation.value))
  formData.append('normalize_numbers', String(normalizeNumbers.value))

  try {
    const healthResponse = await fetch(ASR_STATUS_URL, { signal: abortController.signal })
    if (!healthResponse.ok) throw new Error('无法读取 ASR 服务状态')
    const health = await healthResponse.json()
    if (!health.whisperInstalled) throw new Error('后端尚未安装 openai-whisper')
    if (!health.ffmpegInstalled) throw new Error('后端尚未安装或配置 FFmpeg')
    if (!health.modelLoaded) throw new Error('Whisper 模型尚未加载')

    const response = await fetch(ASR_STREAM_URL, {
      method: 'POST',
      body: formData,
      signal: abortController.signal,
      headers: { Accept: 'text/event-stream, application/x-ndjson, text/plain' }
    })

    if (!response.ok) {
      let detail = `服务返回 ${response.status}`
      try {
        const payload = await response.json()
        detail = payload.detail || detail
      } catch {
        // 非 JSON 错误响应使用状态码信息。
      }
      throw new Error(detail)
    }
    if (!response.body) throw new Error('当前环境不支持流式响应')

    status.value = 'transcribing'
    await consumeStream(response)
    status.value = 'completed'
  } catch (error) {
    if (error.name === 'AbortError') {
      status.value = audioFile.value ? 'stopped' : 'idle'
    } else {
      status.value = 'error'
      requestError.value = `音频转写失败：${error.message}`
    }
  } finally {
    stopTimer()
    abortController = null
  }
}

async function consumeStream(response) {
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  const contentType = response.headers.get('content-type') || ''
  const isLineProtocol = contentType.includes('event-stream') || contentType.includes('ndjson') || contentType.includes('json')
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    const chunk = decoder.decode(value, { stream: true })

    if (!isLineProtocol) {
      appendText(chunk)
      continue
    }

    buffer += chunk
    const lines = buffer.split(/\r?\n/)
    buffer = lines.pop() || ''
    for (const line of lines) consumeLine(line)
  }

  buffer += decoder.decode()
  if (buffer.trim()) consumeLine(buffer)
}

function consumeLine(line) {
  const content = line.replace(/^data:\s?/, '').trim()
  if (!content || content === '[DONE]') return

  try {
    const payload = JSON.parse(content)
    if (payload.error) throw new Error(payload.error)
    if (payload.type === 'segment' && payload.segment) {
      appendSegment(payload.segment)
      return
    }
    const value = payload.delta ?? payload.text ?? payload.result ?? payload.data?.text ?? ''
    if (!value) return

    if (payload.delta != null) appendText(String(value))
    else if (String(value).startsWith(transcript.value)) setTranscript(String(value))
    else appendText(String(value))
  } catch (error) {
    if (error instanceof SyntaxError) appendText(content)
    else throw error
  }
}

function appendSegment(segment) {
  const text = String(segment.text ?? '')
  if (!text.trim()) return
  const start = Number(segment.start) || 0
  const end = Math.max(start, Number(segment.end) || start)
  transcriptSegments.value.push({
    id: `${start}-${end}-${transcriptSegments.value.length}`,
    start,
    end,
    text
  })
  transcript.value += text
  scrollToLatest()
}

function appendText(value) {
  if (!value) return
  transcript.value += value
  scrollToLatest()
}

function setTranscript(value) {
  transcript.value = value
  scrollToLatest()
}

function scrollToLatest() {
  nextTick(() => {
    if (resultPanel.value) resultPanel.value.scrollTop = resultPanel.value.scrollHeight
  })
}

function stopTranscription() {
  abortController?.abort()
  stopTimer()
  if (isWorking.value) status.value = 'stopped'
}

async function copyTranscript() {
  if (!plainTranscript.value) return
  await navigator.clipboard.writeText(plainTranscript.value)
  copied.value = true
  window.setTimeout(() => (copied.value = false), 1800)
}

function downloadTranscript() {
  if (!plainTranscript.value) return
  const blob = new Blob([plainTranscript.value], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const baseName = audioFile.value?.name.replace(/\.[^.]+$/, '') || '音频转写'
  link.href = url
  link.download = `${baseName}.txt`
  link.click()
  URL.revokeObjectURL(url)
}

function clearTranscript() {
  transcript.value = ''
  transcriptSegments.value = []
  copied.value = false
  if (!isWorking.value) status.value = audioFile.value ? 'ready' : 'idle'
}

onMounted(loadAsrModel)

onBeforeUnmount(() => {
  componentActive = false
  abortController?.abort()
  stopTimer()
  releaseAudioUrl()
  if (modelState.value !== 'unloaded') {
    fetch(ASR_MODEL_UNLOAD_URL, { method: 'POST', keepalive: true }).catch(() => {})
  }
})
</script>

<style scoped>
.asr-page {
  color: #0f172a;
}

.result-action {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  border-radius: 0.625rem;
  border: 1px solid #e2e8f0;
  background: white;
  padding: 0.5rem 0.75rem;
  color: #64748b;
  font-size: 0.75rem;
  font-weight: 600;
  transition: all 160ms ease;
}

.result-action:hover:not(:disabled) {
  border-color: #bfdbfe;
  color: #2563eb;
  background: #eff6ff;
}

.result-action:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

.stream-bar {
  animation: stream-wave 900ms ease-in-out infinite alternate;
}

@keyframes stream-wave {
  from { transform: scaleY(0.35); opacity: 0.45; }
  to { transform: scaleY(1); opacity: 1; }
}

::-webkit-scrollbar {
  width: 6px;
}

::-webkit-scrollbar-track {
  background: transparent;
}

::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: #cbd5e1;
}
</style>
