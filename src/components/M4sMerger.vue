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

    <div class="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
      <main class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-6 py-5">
          <div>
            <h2 class="flex items-center gap-2 text-lg font-bold text-slate-800">
              <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="3" /><path stroke-linecap="round" d="m10 9 5 3-5 3V9Z" /></svg>
              </span>
              准备媒体流
            </h2>
            <p class="mt-1 pl-11 text-sm text-slate-400">分别选择视频流与音频流，系统会无损封装为 MP4</p>
          </div>
          <span class="rounded-full bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-600">FFmpeg · Stream Copy</span>
        </div>

        <div class="space-y-6 p-6 md:p-8">
          <div class="grid gap-4 md:grid-cols-[1fr_auto_1fr] md:items-center">
            <button
              type="button"
              class="upload-card group"
              :class="videoFile ? 'is-ready' : dragOver.video ? 'is-dragging' : ''"
              @click="videoInput?.click()"
              @dragover.prevent="dragOver.video = true"
              @dragleave.prevent="dragOver.video = false"
              @drop.prevent="onDrop($event, 'video')"
            >
              <input ref="videoInput" type="file" accept=".m4s,video/mp4" class="hidden" @change="onFileSelect($event, 'video')" />
              <template v-if="!videoFile">
                <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 transition-transform group-hover:-translate-y-1">
                  <svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="5" width="18" height="14" rx="3" /><path stroke-linecap="round" stroke-linejoin="round" d="m10 9 5 3-5 3V9Z" /></svg>
                </span>
                <span class="mt-4 font-semibold text-slate-700">选择视频流</span>
                <span class="mt-1 text-xs text-slate-400">点击或拖入 video.m4s</span>
              </template>
              <template v-else>
                <span class="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 text-white shadow-md shadow-blue-100">
                  <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg>
                </span>
                <span class="mt-3 block max-w-full truncate px-2 text-sm font-semibold text-slate-700">{{ videoFile.name }}</span>
                <span class="mt-1 text-xs text-slate-400">{{ formatFileSize(videoFile.size) }} · 视频轨道</span>
                <span class="mt-3 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-blue-600 shadow-sm" @click.stop="removeFile('video')">重新选择</span>
              </template>
            </button>

            <div class="mx-auto flex h-10 w-10 rotate-90 items-center justify-center rounded-full border border-blue-100 bg-blue-50 text-blue-500 md:rotate-0">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-4-4 4 4-4 4" /></svg>
            </div>

            <button
              type="button"
              class="upload-card group"
              :class="audioFile ? 'is-ready' : dragOver.audio ? 'is-dragging' : ''"
              @click="audioInput?.click()"
              @dragover.prevent="dragOver.audio = true"
              @dragleave.prevent="dragOver.audio = false"
              @drop.prevent="onDrop($event, 'audio')"
            >
              <input ref="audioInput" type="file" accept=".m4s,audio/mp4" class="hidden" @change="onFileSelect($event, 'audio')" />
              <template v-if="!audioFile">
                <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 transition-transform group-hover:-translate-y-1">
                  <svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l10-2v13M9 9l10-2M9 18c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Zm10-2c0 1.1-1.34 2-3 2s-3-.9-3-2 1.34-2 3-2 3 .9 3 2Z" /></svg>
                </span>
                <span class="mt-4 font-semibold text-slate-700">选择音频流</span>
                <span class="mt-1 text-xs text-slate-400">点击或拖入 audio.m4s</span>
              </template>
              <template v-else>
                <span class="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-100">
                  <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg>
                </span>
                <span class="mt-3 block max-w-full truncate px-2 text-sm font-semibold text-slate-700">{{ audioFile.name }}</span>
                <span class="mt-1 text-xs text-slate-400">{{ formatFileSize(audioFile.size) }} · 音频轨道</span>
                <span class="mt-3 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-600 shadow-sm" @click.stop="removeFile('audio')">重新选择</span>
              </template>
            </button>
          </div>

          <p v-if="errorMsg" class="flex items-start gap-2 rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm leading-6 text-rose-600">
            <svg class="mt-1 h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 8v4m0 4h.01" /></svg>
            {{ errorMsg }}
          </p>

          <div class="border-t border-slate-100 pt-6">
            <label for="merge-name" class="mb-2 block text-sm font-semibold text-slate-700">输出文件名</label>
            <div class="flex rounded-xl border border-slate-200 bg-slate-50 transition focus-within:border-blue-400 focus-within:bg-white focus-within:ring-4 focus-within:ring-blue-100/70">
              <input id="merge-name" v-model="outputName" type="text" maxlength="120" class="min-w-0 flex-1 bg-transparent px-4 py-3 text-sm text-slate-700 outline-none placeholder:text-slate-400" placeholder="例如：旅行视频_完整版" />
              <span class="m-1.5 flex items-center rounded-lg bg-white px-3 text-xs font-semibold text-slate-500 shadow-sm">.mp4</span>
            </div>
            <p class="mt-2 flex items-center gap-1.5 text-xs text-slate-400">
              <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 5h6l2 2h8v12H4V5Z" /></svg>
              完成后保存到项目视频目录，可在“视频播放”中查看
            </p>
          </div>

          <button type="button" class="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-4 font-semibold text-white shadow-lg shadow-blue-200 transition hover:-translate-y-0.5 hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0" :disabled="!canMerge || isMerging" @click="handleMerge">
            <svg v-if="isMerging" class="h-5 w-5 animate-spin" viewBox="0 0 24 24" fill="none"><circle class="opacity-25" cx="12" cy="12" r="9" stroke="currentColor" stroke-width="3" /><path class="opacity-80" fill="currentColor" d="M12 3a9 9 0 0 0-9 9h3a6 6 0 0 1 6-6V3Z" /></svg>
            <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 12h6m4 0h6M8 8l4 4-4 4m8-8-4 4 4 4" /></svg>
            {{ isMerging ? '正在封装媒体流…' : '开始合并并导出' }}
          </button>
        </div>
      </main>

      <aside class="space-y-5 xl:sticky xl:top-4">
        <div class="overflow-hidden rounded-3xl border border-white/70 bg-white/90 shadow-xl shadow-slate-200/60 backdrop-blur">
          <div class="border-b border-slate-100 px-5 py-5">
            <h2 class="text-lg font-bold text-slate-800">任务概览</h2>
            <p class="mt-1 text-xs text-slate-400">确认输入与输出后开始处理</p>
          </div>
          <div class="space-y-4 p-5">
            <div class="summary-row">
              <span class="summary-icon bg-blue-50 text-blue-600"><svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="3" /><path stroke-linecap="round" d="m10 9 5 3-5 3V9Z" /></svg></span>
              <span class="min-w-0 flex-1"><span class="block text-xs text-slate-400">视频轨道</span><span class="mt-0.5 block truncate text-sm font-semibold text-slate-700">{{ videoFile?.name || '尚未选择' }}</span></span>
              <span class="h-2 w-2 rounded-full" :class="videoFile ? 'bg-emerald-500' : 'bg-slate-200'"></span>
            </div>
            <div class="summary-row">
              <span class="summary-icon bg-indigo-50 text-indigo-600"><svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" d="M5 12v2m4-7v10m4-13v16m4-11v6m4-3v2" /></svg></span>
              <span class="min-w-0 flex-1"><span class="block text-xs text-slate-400">音频轨道</span><span class="mt-0.5 block truncate text-sm font-semibold text-slate-700">{{ audioFile?.name || '尚未选择' }}</span></span>
              <span class="h-2 w-2 rounded-full" :class="audioFile ? 'bg-emerald-500' : 'bg-slate-200'"></span>
            </div>
            <div class="summary-row">
              <span class="summary-icon bg-emerald-50 text-emerald-600"><svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 5h6l2 2h8v12H4V5Z" /></svg></span>
              <span class="min-w-0 flex-1"><span class="block text-xs text-slate-400">输出文件</span><span class="mt-0.5 block truncate text-sm font-semibold text-slate-700">{{ cleanOutputName ? `${cleanOutputName}.mp4` : '等待命名' }}</span></span>
              <span class="h-2 w-2 rounded-full" :class="cleanOutputName ? 'bg-emerald-500' : 'bg-slate-200'"></span>
            </div>
          </div>
        </div>

        <div v-if="isMerging" class="rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-600 to-indigo-700 p-6 text-white shadow-xl shadow-blue-200">
          <div class="flex items-center justify-between">
            <span class="text-sm font-semibold">正在处理</span>
            <span class="rounded-full bg-white/15 px-2.5 py-1 text-xs tabular-nums">{{ elapsedLabel }}</span>
          </div>
          <div class="my-6 flex h-14 items-center justify-center gap-1.5">
            <span v-for="(height, index) in processingWave" :key="index" class="processing-bar w-1.5 rounded-full bg-white/80" :style="{ height: `${height}px`, animationDelay: `${index * 80}ms` }"></span>
          </div>
          <p class="text-sm text-blue-100">正在无损复制视频与音频轨道，请勿关闭页面。</p>
        </div>

        <div v-else-if="successMsg" class="rounded-3xl border border-emerald-100 bg-gradient-to-br from-emerald-50 to-teal-50 p-6 shadow-xl shadow-emerald-100/70">
          <span class="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500 text-white shadow-lg shadow-emerald-200"><svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg></span>
          <h3 class="mt-4 text-lg font-bold text-slate-800">合并完成</h3>
          <p class="mt-1 text-sm text-slate-500">{{ successMsg }}</p>
          <div v-if="lastExportPath" class="mt-4 rounded-xl border border-white bg-white/70 p-3">
            <p class="break-all font-mono text-[11px] leading-5 text-slate-500">{{ lastExportPath }}</p>
          </div>
          <div class="mt-4 grid grid-cols-2 gap-2">
            <button type="button" class="rounded-xl border border-emerald-200 bg-white px-3 py-2.5 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-50" @click="copyExportPath">{{ pathCopied ? '路径已复制' : '复制路径' }}</button>
            <button type="button" class="rounded-xl bg-emerald-600 px-3 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-700" @click="resetTask">继续合并</button>
          </div>
        </div>

        <div v-else class="rounded-3xl border border-blue-100 bg-blue-50/70 p-5 text-sm text-blue-700">
          <p class="flex items-center gap-2 font-semibold"><svg class="h-4.5 w-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 11v5m0-8h.01" /></svg>无损快速封装</p>
          <p class="mt-2 text-xs leading-6 text-blue-600/80">不会重新压缩画面和声音，处理速度主要取决于文件大小。需要本地媒体服务与 FFmpeg 正常运行。</p>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { MEDIA_API_BASE } from '../api/client.js'

defineProps({ embedded: { type: Boolean, default: false } })

const API_BASE = MEDIA_API_BASE
const videoInput = ref(null)
const audioInput = ref(null)
const videoFile = ref(null)
const audioFile = ref(null)
const outputName = ref('')
const isMerging = ref(false)
const errorMsg = ref('')
const successMsg = ref('')
const lastExportPath = ref('')
const pathCopied = ref(false)
const dragOver = ref({ video: false, audio: false })
const elapsedSeconds = ref(0)

let elapsedTimer = null
let mergeController = null

const steps = [
  { label: '选择媒体流', description: '添加视频与音频文件' },
  { label: '配置输出', description: '设置导出文件名' },
  { label: '合并导出', description: '生成可播放的 MP4' }
]
const processingWave = [16, 28, 42, 54, 34, 48, 24, 44, 31, 18]
const cleanOutputName = computed(() => outputName.value.trim().replace(/\.mp4$/i, ''))
const canMerge = computed(() => Boolean(videoFile.value && audioFile.value && cleanOutputName.value))
const currentStep = computed(() => {
  if (isMerging.value || successMsg.value) return 2
  if (videoFile.value && audioFile.value) return 1
  return 0
})
const elapsedLabel = computed(() => {
  const minutes = Math.floor(elapsedSeconds.value / 60).toString().padStart(2, '0')
  const seconds = (elapsedSeconds.value % 60).toString().padStart(2, '0')
  return `${minutes}:${seconds}`
})

function stepClass(index) {
  if (index < currentStep.value || successMsg.value) return 'bg-emerald-500 text-white'
  if (index === currentStep.value) return 'bg-blue-600 text-white shadow-md shadow-blue-200'
  return 'bg-slate-100 text-slate-400'
}

function onFileSelect(event, type) {
  const file = event.target.files?.[0]
  if (file) setFile(file, type)
  event.target.value = ''
}

function onDrop(event, type) {
  dragOver.value[type] = false
  const file = event.dataTransfer.files?.[0]
  if (file) setFile(file, type)
}

function setFile(file, type) {
  errorMsg.value = ''
  successMsg.value = ''
  if (!file.name.toLowerCase().endsWith('.m4s')) {
    errorMsg.value = '请选择 .m4s 格式的媒体流文件。'
    return
  }
  if (type === 'video') {
    videoFile.value = file
    if (!outputName.value.trim()) outputName.value = file.name.replace(/\.m4s$/i, '')
  } else {
    audioFile.value = file
  }
}

function removeFile(type) {
  errorMsg.value = ''
  successMsg.value = ''
  if (type === 'video') videoFile.value = null
  else audioFile.value = null
}

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
}

function startTimer() {
  stopTimer()
  elapsedSeconds.value = 0
  elapsedTimer = window.setInterval(() => (elapsedSeconds.value += 1), 1000)
}

function stopTimer() {
  if (elapsedTimer) window.clearInterval(elapsedTimer)
  elapsedTimer = null
}

async function handleMerge() {
  if (!canMerge.value || isMerging.value) return
  isMerging.value = true
  errorMsg.value = ''
  successMsg.value = ''
  lastExportPath.value = ''
  pathCopied.value = false
  startTimer()
  mergeController = new AbortController()

  const formData = new FormData()
  formData.append('video', videoFile.value)
  formData.append('audio', audioFile.value)
  formData.append('outputName', cleanOutputName.value)

  try {
    const response = await fetch(`${API_BASE}/api/video/merge-m4s`, { method: 'POST', body: formData, signal: mergeController.signal })
    const result = await response.json()
    if (!response.ok || !result.success) throw new Error(result.detail || result.error || '合并失败')
    successMsg.value = `已导出 ${result.fileName}`
    lastExportPath.value = result.path
  } catch (error) {
    if (error.name !== 'AbortError') errorMsg.value = error.message || '合并失败，请检查本地媒体服务和 FFmpeg。'
  } finally {
    mergeController = null
    isMerging.value = false
    stopTimer()
  }
}

async function copyExportPath() {
  if (!lastExportPath.value) return
  await navigator.clipboard.writeText(lastExportPath.value)
  pathCopied.value = true
  window.setTimeout(() => (pathCopied.value = false), 1800)
}

function resetTask() {
  videoFile.value = null
  audioFile.value = null
  outputName.value = ''
  errorMsg.value = ''
  successMsg.value = ''
  lastExportPath.value = ''
  elapsedSeconds.value = 0
}

onBeforeUnmount(() => {
  mergeController?.abort()
  mergeController = null
  stopTimer()
  videoFile.value = null
  audioFile.value = null
})
</script>

<style scoped>
.upload-card {
  display: flex;
  min-height: 220px;
  min-width: 0;
  cursor: pointer;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border: 2px dashed #cbd5e1;
  border-radius: 1.25rem;
  background: rgb(248 250 252 / 0.7);
  padding: 1.5rem;
  text-align: center;
  transition: all 180ms ease;
}

.upload-card:hover,
.upload-card.is-dragging {
  border-color: #60a5fa;
  background: #eff6ff;
}

.upload-card.is-ready {
  border-color: #bfdbfe;
  border-style: solid;
  background: linear-gradient(145deg, #eff6ff, #eef2ff);
}

.summary-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.summary-icon {
  display: flex;
  height: 2.5rem;
  width: 2.5rem;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border-radius: 0.75rem;
}

.processing-bar {
  animation: processing-wave 850ms ease-in-out infinite alternate;
}

@keyframes processing-wave {
  from { transform: scaleY(0.35); opacity: 0.45; }
  to { transform: scaleY(1); opacity: 1; }
}
</style>
