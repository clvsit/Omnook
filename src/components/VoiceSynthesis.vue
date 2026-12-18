<template>
  <section>
    <div class="mb-6 grid grid-cols-3 overflow-hidden rounded-2xl border border-white/70 bg-white/70 shadow-sm backdrop-blur">
      <div v-for="(step, index) in steps" :key="step.label" class="relative flex items-center justify-center gap-3 px-3 py-4">
        <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold" :class="stepClass(index)">
          <svg v-if="index < currentStep" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg>
          <span v-else>{{ index + 1 }}</span>
        </span>
        <div class="hidden sm:block">
          <p class="text-sm font-semibold" :class="index <= currentStep ? 'text-slate-800' : 'text-slate-400'">{{ step.label }}</p>
          <p class="text-xs text-slate-400">{{ step.description }}</p>
        </div>
        <span v-if="index < 2" class="absolute right-0 top-1/2 h-8 w-px -translate-y-1/2 bg-slate-200"></span>
      </div>
    </div>

    <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/70 bg-white/80 px-4 py-3 shadow-sm backdrop-blur">
      <div class="flex items-center gap-3">
        <span class="relative flex h-9 w-9 items-center justify-center rounded-xl" :class="modelState === 'loaded' ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-100 text-slate-500'">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M9 3h6v3H9V3ZM7 6h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2Zm2 5h6m-6 4h4" /></svg>
          <span v-if="modelState === 'loading' || modelState === 'unloading'" class="absolute inset-0 animate-ping rounded-xl border border-indigo-400/50"></span>
        </span>
        <div>
          <p class="text-sm font-semibold text-slate-700">Qwen TTS 模型 · {{ modelStateLabel }}</p>
          <p class="mt-0.5 text-xs" :class="modelError ? 'text-rose-500' : 'text-slate-400'">{{ modelError || modelStateDescription }}</p>
        </div>
      </div>
      <button v-if="modelState === 'error' || modelState === 'unloaded'" type="button" class="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm" @click="loadTtsModel">加载模型</button>
      <button v-else-if="modelState === 'loaded' && !isGenerating" type="button" class="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-500 transition hover:border-rose-200 hover:text-rose-500" @click="deactivateModel">释放显存</button>
    </div>

    <div class="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
      <main class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-6 py-5">
          <div>
            <h2 class="flex items-center gap-2 text-lg font-bold text-slate-800">
              <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 9v6m4-9v12m4-15v18m4-14v10m4-7v4" /></svg>
              </span>
              创作语音
            </h2>
            <p class="mt-1 pl-11 text-sm text-slate-400">输入文案，选择音色与表达方式</p>
          </div>
          <span class="rounded-full bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-600">Qwen TTS</span>
        </div>

        <div class="space-y-6 p-6 md:p-8">
          <div>
            <div class="mb-2 flex items-center justify-between">
              <label for="tts-text" class="text-sm font-semibold text-slate-700">输入文本</label>
              <button v-if="inputText" type="button" class="text-xs font-medium text-slate-400 transition hover:text-blue-600" @click="inputText = ''">清空</button>
            </div>
            <div class="relative">
              <textarea
                id="tts-text"
                v-model="inputText"
                maxlength="5000"
                rows="9"
                class="w-full resize-none rounded-2xl border border-slate-200 bg-slate-50/80 px-5 py-4 text-[15px] leading-7 text-slate-700 outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:bg-white focus:ring-4 focus:ring-blue-100/70"
                placeholder="输入希望转为语音的文案，例如：欢迎来到音频与媒体工作台……"
              ></textarea>
              <span class="absolute bottom-3 right-4 rounded-md bg-white/80 px-2 py-1 text-[11px] tabular-nums text-slate-400 backdrop-blur">{{ inputText.length }} / 5000</span>
            </div>
            <div class="mt-3 flex flex-wrap items-center gap-2">
              <span class="mr-1 text-xs text-slate-400">快速示例</span>
              <button v-for="sample in textSamples" :key="sample.label" type="button" class="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-500 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600" @click="inputText = sample.text">{{ sample.label }}</button>
            </div>
          </div>

          <div class="grid gap-4 md:grid-cols-2">
            <div>
              <label class="mb-2 block text-sm font-semibold text-slate-700">语言</label>
              <div class="relative">
                <select v-model="language" class="field-select">
                  <option v-for="item in languages" :key="item.code" :value="item.code">{{ item.name }}</option>
                </select>
                <svg class="pointer-events-none absolute right-4 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m7 10 5 5 5-5" /></svg>
              </div>
            </div>

            <div>
              <label class="mb-2 block text-sm font-semibold text-slate-700">说话人 / 音色</label>
              <div class="relative">
                <select v-model="speakerId" class="field-select">
                  <option v-for="speaker in speakers" :key="speaker.id" :value="speaker.id">{{ speaker.name }} · {{ getLanguageName(speaker.language) }}</option>
                </select>
                <svg class="pointer-events-none absolute right-4 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m7 10 5 5 5-5" /></svg>
              </div>
            </div>
          </div>

          <div>
            <div class="mb-2 flex items-center justify-between">
              <label for="tts-instruct" class="text-sm font-semibold text-slate-700">表达方式</label>
              <span class="text-xs text-slate-400">可选</span>
            </div>
            <input id="tts-instruct" v-model="instruct" type="text" class="w-full rounded-xl border border-slate-200 bg-slate-50/80 px-4 py-3 text-sm text-slate-700 outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:bg-white focus:ring-4 focus:ring-blue-100/70" placeholder="描述语气、情绪或说话场景" />
            <div class="mt-3 flex flex-wrap gap-2">
              <button v-for="preset in instructPresets" :key="preset" type="button" class="rounded-full px-3 py-1.5 text-xs font-semibold transition" :class="instruct === preset ? 'bg-blue-600 text-white shadow-md shadow-blue-100' : 'bg-slate-100 text-slate-500 hover:bg-blue-50 hover:text-blue-600'" @click="instruct = instruct === preset ? '' : preset">{{ preset }}</button>
            </div>
          </div>

          <div class="rounded-2xl border border-blue-100 bg-gradient-to-r from-blue-50 to-indigo-50 p-4">
            <div class="flex items-center gap-3">
              <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-lg font-bold text-blue-600 shadow-sm">{{ selectedSpeakerInitial }}</span>
              <div class="min-w-0 flex-1">
                <p class="truncate text-sm font-semibold text-slate-700">{{ selectedSpeaker?.name || speakerId }}</p>
                <p class="mt-0.5 text-xs text-slate-400">预计时长约 {{ estimatedDuration }} 秒 · {{ getLanguageName(language) }}</p>
              </div>
              <div class="hidden h-9 items-center gap-1 sm:flex">
                <span v-for="(height, index) in waveform" :key="index" class="w-1 rounded-full bg-blue-400/70" :style="{ height: `${height}px` }"></span>
              </div>
            </div>
          </div>

          <div v-if="statusMessage" class="flex items-start gap-3 rounded-xl border px-4 py-3 text-sm" :class="statusType === 'error' ? 'border-rose-100 bg-rose-50 text-rose-600' : 'border-emerald-100 bg-emerald-50 text-emerald-700'">
            <svg class="mt-0.5 h-4.5 w-4.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" /><path v-if="statusType === 'error'" stroke-linecap="round" d="M12 8v4m0 4h.01" /><path v-else stroke-linecap="round" stroke-linejoin="round" d="m8 12 2.5 2.5L16 9" /></svg>
            <span>{{ statusMessage }}</span>
          </div>

          <button type="button" class="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-4 font-semibold text-white shadow-lg shadow-blue-200 transition hover:-translate-y-0.5 hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0" :disabled="isGenerating || !inputText.trim() || modelState !== 'loaded'" @click="generateVoice">
            <svg v-if="isGenerating" class="h-5 w-5 animate-spin" viewBox="0 0 24 24" fill="none"><circle class="opacity-25" cx="12" cy="12" r="9" stroke="currentColor" stroke-width="3" /><path class="opacity-80" fill="currentColor" d="M12 3a9 9 0 0 0-9 9h3a6 6 0 0 1 6-6V3Z" /></svg>
            <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m8 5 11 7-11 7V5Z" /></svg>
            {{ isGenerating ? '正在生成语音…' : '生成语音' }}
          </button>
        </div>
      </main>

      <aside class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur xl:sticky xl:top-4">
        <div class="border-b border-slate-100 px-5 py-5">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="flex items-center gap-2 text-lg font-bold text-slate-800">
                <svg class="h-5 w-5 text-blue-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l10-2v13M9 9l10-2M9 18c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Zm10-2c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Z" /></svg>
                生成记录
              </h2>
              <p class="mt-1 text-xs text-slate-400">共 {{ audioList.length }} 条音频</p>
            </div>
            <button type="button" class="rounded-xl border border-slate-200 p-2 text-slate-400 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600" title="刷新列表" @click="loadAudioList">
              <svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6" /></svg>
            </button>
          </div>
          <div class="relative mt-4">
            <svg class="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7" /><path stroke-linecap="round" d="m20 20-4-4" /></svg>
            <input v-model="searchQuery" type="search" class="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-10 pr-4 text-sm outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:bg-white focus:ring-4 focus:ring-blue-100/60" placeholder="搜索生成记录" />
          </div>
        </div>

        <div class="audio-list max-h-[470px] min-h-64 space-y-1 overflow-y-auto p-2.5">
          <button v-for="audio in filteredAudioList" :key="audio.id" type="button" class="group flex w-full items-center gap-3 rounded-2xl p-3 text-left transition" :class="currentAudio?.id === audio.id ? 'bg-blue-50 ring-1 ring-blue-100' : 'hover:bg-slate-50'" @click="playAudio(audio)">
            <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl" :class="currentAudio?.id === audio.id ? 'bg-blue-600 text-white shadow-md shadow-blue-100' : 'bg-slate-100 text-slate-500'">
              <svg v-if="currentAudio?.id === audio.id && isPlaying" class="h-5 w-5" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></svg>
              <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m9 6 9 6-9 6V6Z" /></svg>
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-semibold text-slate-700">{{ audio.name }}</span>
              <span class="mt-0.5 block truncate text-xs text-slate-400">{{ audio.text || '生成语音' }}</span>
              <span class="mt-1 block text-[11px] text-slate-400">{{ formatDate(audio.createdAt) }}</span>
            </span>
            <span class="flex shrink-0 opacity-0 transition group-hover:opacity-100">
              <span class="rounded-lg p-1.5 text-slate-400 hover:bg-white hover:text-blue-600" title="下载" @click.stop="downloadAudio(audio)"><svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 3v12m0 0 4-4m-4 4-4-4M5 20h14" /></svg></span>
              <span class="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-500" title="删除" @click.stop="deleteAudio(audio)"><svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" d="M5 7h14m-9 4v5m4-5v5M9 7l1-3h4l1 3m2 0-1 13H8L7 7" /></svg></span>
            </span>
          </button>

          <div v-if="!filteredAudioList.length" class="flex min-h-60 flex-col items-center justify-center px-6 text-center">
            <span class="flex h-16 w-16 items-center justify-center rounded-2xl bg-slate-100 text-slate-400"><svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l10-2v13M9 18c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Zm10-2c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Z" /></svg></span>
            <p class="mt-4 text-sm font-semibold text-slate-600">{{ searchQuery ? '没有匹配的音频' : '还没有生成记录' }}</p>
            <p class="mt-1 text-xs text-slate-400">生成的语音会保存在这里</p>
          </div>
        </div>

        <div v-if="currentAudio" class="border-t border-slate-100 bg-gradient-to-r from-slate-50 to-blue-50/60 p-4">
          <p class="mb-2 truncate text-xs font-semibold text-slate-600">正在播放 · {{ currentAudio.name }}</p>
          <audio ref="audioPlayer" :src="currentAudio.url" controls class="h-10 w-full" @play="isPlaying = true" @pause="isPlaying = false" @ended="isPlaying = false"></audio>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { TTS_API_BASE } from '../api/client.js'

defineProps({ embedded: { type: Boolean, default: false } })

const API_BASE_URL = TTS_API_BASE
const TTS_MODEL_LOAD_URL = `${API_BASE_URL}/api/tts/model/load`
const TTS_MODEL_UNLOAD_URL = `${API_BASE_URL}/api/tts/model/unload`
const inputText = ref('其实我真的有发现，我是一个特别善于观察别人情绪的人。')
const language = ref('Chinese')
const speakerId = ref('Vivian')
const instruct = ref('温柔自然地表达')
const isGenerating = ref(false)
const generationComplete = ref(false)
const statusMessage = ref('')
const statusType = ref('info')
const audioList = ref([])
const searchQuery = ref('')
const currentAudio = ref(null)
const isPlaying = ref(false)
const audioPlayer = ref(null)
const modelState = ref('unloaded')
const modelError = ref('')
const modelInfo = ref(null)

let componentActive = true
let generationController = null

const speakers = ref([
  { id: 'Serena', name: '苏瑶 Serena', gender: 'female', language: 'Chinese' },
  { id: 'Uncle_Fu', name: '福伯 Uncle Fu', gender: 'male', language: 'Chinese' },
  { id: 'Vivian', name: '十三 Vivian', gender: 'female', language: 'Chinese' },
  { id: 'Aiden', name: '艾登 Aiden', gender: 'male', language: 'English' },
  { id: 'Ryan', name: '甜茶 Ryan', gender: 'male', language: 'English' },
  { id: 'Ono_Anna', name: '小野杏 Ono Anna', gender: 'female', language: 'Japanese' },
  { id: 'Sohee', name: '素熙 Sohee', gender: 'female', language: 'Korean' },
  { id: 'Dylan', name: '晓东 Dylan', gender: 'male', language: 'Chinese' },
  { id: 'Eric', name: '程川 Eric', gender: 'male', language: 'Chinese' }
])
const languages = ref([
  { code: 'Chinese', name: '中文' },
  { code: 'English', name: 'English' },
  { code: 'Japanese', name: '日本語' },
  { code: 'Cantonese', name: '粤语' },
  { code: 'Korean', name: '한국어' }
])

const steps = [
  { label: '输入文案', description: '准备需要表达的内容' },
  { label: '选择音色', description: '设置语言与表达方式' },
  { label: '生成音频', description: '试听并保存结果' }
]
const textSamples = [
  { label: '欢迎语', text: '欢迎来到音频与媒体工作台，让声音创作变得简单而自然。' },
  { label: '旁白', text: '夜色渐深，城市的灯火沿着河岸依次亮起，故事也从这里缓缓开始。' },
  { label: '通知', text: '您有一条新的消息，请及时查看并完成相关处理。' }
]
const instructPresets = ['温柔自然地表达', '专业沉稳地播报', '活泼轻快地表达', '富有感情地朗读']
const waveform = [10, 18, 26, 15, 30, 20, 34, 17, 27, 12, 22, 16]

const filteredAudioList = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return audioList.value
  return audioList.value.filter(audio => `${audio.name} ${audio.text || ''}`.toLowerCase().includes(query))
})
const selectedSpeaker = computed(() => speakers.value.find(speaker => speaker.id === speakerId.value))
const selectedSpeakerInitial = computed(() => (selectedSpeaker.value?.name || speakerId.value).trim().slice(0, 1))
const estimatedDuration = computed(() => Math.max(1, Math.ceil(inputText.value.trim().length / 4)))
const currentStep = computed(() => generationComplete.value || isGenerating.value ? 2 : inputText.value.trim() ? 1 : 0)
const modelStateLabel = computed(() => ({ unloaded: '未加载', loading: '加载中', loaded: '已就绪', unloading: '释放中', error: '加载失败' })[modelState.value] || '未知')
const modelStateDescription = computed(() => {
  if (modelState.value === 'loaded') return `${(modelInfo.value?.device || 'auto').toUpperCase()} · 离开工具后自动释放`
  if (modelState.value === 'loading') return '正在加载音色与生成模型'
  if (modelState.value === 'unloading') return '正在清理模型与 CUDA 缓存'
  return '选择此工具后按需加载，不常驻显存'
})

async function loadTtsModel() {
  if (modelState.value === 'loading' || modelState.value === 'loaded') return
  modelState.value = 'loading'
  modelError.value = ''
  try {
    const response = await fetch(TTS_MODEL_LOAD_URL, { method: 'POST' })
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.error || 'TTS 模型加载失败')
    if (!componentActive) return
    modelInfo.value = result.data
    modelState.value = 'loaded'
  } catch (error) {
    if (!componentActive) return
    modelState.value = 'error'
    modelError.value = error.message
  }
}

async function deactivateModel() {
  generationController?.abort()
  audioPlayer.value?.pause()
  if (modelState.value === 'unloaded') return
  modelState.value = 'unloading'
  try {
    await fetch(TTS_MODEL_UNLOAD_URL, { method: 'POST', keepalive: true })
  } catch {
    // 页面切换时由后端继续完成释放。
  } finally {
    modelInfo.value = null
    modelState.value = 'unloaded'
  }
}

defineExpose({ deactivateModel })

function stepClass(index) {
  if (index < currentStep.value) return 'bg-emerald-500 text-white'
  if (index === currentStep.value) return 'bg-blue-600 text-white shadow-md shadow-blue-200'
  return 'bg-slate-100 text-slate-400'
}

function getLanguageName(code) {
  return { Chinese: '中文', English: '英文', Japanese: '日语', Korean: '韩语', Cantonese: '粤语' }[code] || code
}

async function loadAudioList() {
  try {
    const response = await fetch(`${API_BASE_URL}/api/audio/list`)
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.error || '加载失败')
    audioList.value = result.data.map(file => ({
      id: file.filename,
      name: file.name,
      text: file.name.replace('tts_', '').replace(/_/g, ' '),
      filename: file.filename,
      url: `${API_BASE_URL}${file.url}`,
      createdAt: file.createdAt
    }))
  } catch (error) {
    statusMessage.value = '暂时无法连接语音服务，请确认服务已启动。'
    statusType.value = 'error'
  }
}

async function loadConfig() {
  try {
    const [speakersResponse, languagesResponse] = await Promise.all([
      fetch(`${API_BASE_URL}/api/tts/speakers`),
      fetch(`${API_BASE_URL}/api/tts/languages`)
    ])
    const [speakersResult, languagesResult] = await Promise.all([speakersResponse.json(), languagesResponse.json()])
    if (speakersResult.success) speakers.value = speakersResult.data
    if (languagesResult.success) languages.value = languagesResult.data
  } catch {
    // 服务不可用时保留内置选项，界面仍可正常填写。
  }
}

async function generateVoice() {
  if (!inputText.value.trim() || isGenerating.value || modelState.value !== 'loaded') return
  isGenerating.value = true
  generationComplete.value = false
  statusMessage.value = ''
  generationController = new AbortController()

  try {
    const response = await fetch(`${API_BASE_URL}/api/tts/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: inputText.value.trim(), language: language.value, speaker: speakerId.value, instruct: instruct.value.trim() }),
      signal: generationController.signal
    })
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.error || '生成失败')

    const newAudio = {
      id: result.data.id,
      name: result.data.name,
      text: result.data.text,
      filename: result.data.filename,
      fullText: result.data.fullText,
      url: result.data.audioData || `${API_BASE_URL}${result.data.url}`,
      createdAt: result.data.createdAt
    }
    audioList.value.unshift(newAudio)
    generationComplete.value = true
    statusMessage.value = '语音生成完成，已加入右侧记录。'
    statusType.value = 'info'
    playAudio(newAudio)
  } catch (error) {
    if (error.name !== 'AbortError') {
      statusMessage.value = `生成失败：${error.message}`
      statusType.value = 'error'
    }
  } finally {
    generationController = null
    isGenerating.value = false
  }
}

function playAudio(audio) {
  currentAudio.value = audio
  nextTick(() => audioPlayer.value?.play().catch(() => {}))
}

function downloadAudio(audio) {
  const link = document.createElement('a')
  link.href = audio.url
  link.download = `${audio.name}.wav`
  link.click()
}

async function deleteAudio(audio) {
  try {
    const response = await fetch(`${API_BASE_URL}/api/audio/delete/${encodeURIComponent(audio.filename)}`, { method: 'DELETE' })
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.error || '删除失败')
    audioList.value = audioList.value.filter(item => item.id !== audio.id)
    if (currentAudio.value?.id === audio.id) {
      currentAudio.value = null
      isPlaying.value = false
    }
  } catch (error) {
    statusMessage.value = `删除失败：${error.message}`
    statusType.value = 'error'
  }
}

function formatDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

onMounted(() => {
  loadTtsModel()
  loadConfig()
  loadAudioList()
})

onBeforeUnmount(() => {
  componentActive = false
  generationController?.abort()
  audioPlayer.value?.pause()
  if (modelState.value !== 'unloaded') {
    fetch(TTS_MODEL_UNLOAD_URL, { method: 'POST', keepalive: true }).catch(() => {})
  }
})

watch(inputText, () => {
  if (!isGenerating.value) generationComplete.value = false
})
</script>

<style scoped>
.field-select {
  width: 100%;
  cursor: pointer;
  appearance: none;
  border: 1px solid #e2e8f0;
  border-radius: 0.75rem;
  background: rgb(248 250 252 / 0.8);
  padding: 0.75rem 2.75rem 0.75rem 1rem;
  color: #334155;
  font-size: 0.875rem;
  outline: none;
  transition: all 160ms ease;
}

.field-select:focus {
  border-color: #60a5fa;
  background: white;
  box-shadow: 0 0 0 4px rgb(219 234 254 / 0.7);
}

.audio-list {
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.audio-list::-webkit-scrollbar { width: 6px; }
.audio-list::-webkit-scrollbar-track { background: transparent; }
.audio-list::-webkit-scrollbar-thumb { border-radius: 999px; background: #cbd5e1; }
</style>
