<template>
  <section>
    <header class="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
      <div>
        <div class="mb-2 flex items-center gap-2 text-sm font-bold tracking-[0.12em] text-blue-600">
          <span class="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-blue-100">
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" d="M4 12v2m4-6v8m4-12v16m4-13v10m4-7v4" />
            </svg>
          </span>
          MEDIA STUDIO
        </div>
        <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">音频与媒体</h1>
        <p class="mt-2 text-sm text-slate-500 md:text-base">从声音识别、语音创作到音视频封装，一个工作台完成</p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <span class="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/80 px-3.5 py-2 text-xs font-semibold text-slate-600 shadow-sm">
          <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
          本地媒体工作台
        </span>
        <span class="rounded-full border border-blue-100 bg-blue-50 px-3.5 py-2 text-xs font-semibold text-blue-600">3 项工具</span>
      </div>
    </header>

    <nav class="mb-6 grid gap-2 rounded-3xl border border-white/80 bg-white/80 p-2 shadow-lg shadow-blue-100/50 backdrop-blur md:grid-cols-3">
      <button
        v-for="tool in tools"
        :key="tool.id"
        type="button"
        class="group flex items-center gap-3 rounded-2xl px-4 py-3.5 text-left transition-all"
        :class="activeTool === tool.id ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-200' : 'text-slate-600 hover:bg-slate-50'"
        :disabled="switchingTool"
        @click="selectTool(tool.id)"
      >
        <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors" :class="activeTool === tool.id ? 'bg-white/15 text-white' : 'bg-blue-50 text-blue-600 group-hover:bg-blue-100'">
          <svg v-if="tool.id === 'transcribe'" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z" /><path stroke-linecap="round" d="M5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-4 0h8" />
          </svg>
          <svg v-else-if="tool.id === 'generate'" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 9v6m4-9v12m4-15v18m4-14v10m4-7v4" />
          </svg>
          <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="4" width="18" height="16" rx="3" /><path stroke-linecap="round" d="m10 9 5 3-5 3V9Z" />
          </svg>
        </span>
        <span class="min-w-0">
          <span class="block text-sm font-bold">{{ tool.label }}</span>
          <span class="mt-0.5 block truncate text-xs" :class="activeTool === tool.id ? 'text-blue-100' : 'text-slate-400'">{{ tool.description }}</span>
        </span>
        <svg class="ml-auto hidden h-4 w-4 shrink-0 md:block" :class="activeTool === tool.id ? 'opacity-100' : 'opacity-0 transition group-hover:opacity-40'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m9 18 6-6-6-6" /></svg>
      </button>
    </nav>

    <div v-if="switchingTool" class="mb-4 flex items-center justify-center gap-2 rounded-2xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm font-semibold text-blue-600">
      <span class="h-4 w-4 animate-spin rounded-full border-2 border-blue-200 border-t-blue-600"></span>
      正在释放上一项工具的模型资源…
    </div>
    <component :is="activeComponent" ref="activeToolRef" embedded />
  </section>
</template>

<script setup>
import { computed, defineAsyncComponent, markRaw, nextTick, ref } from 'vue'

const AudioTranscription = markRaw(defineAsyncComponent(() => import('./AudioTranscription.vue')))
const VoiceSynthesis = markRaw(defineAsyncComponent(() => import('./VoiceSynthesis.vue')))
const M4sMerger = markRaw(defineAsyncComponent(() => import('./M4sMerger.vue')))

const tools = [
  { id: 'transcribe', label: '音频转写', description: '音频实时转换为中文文本', component: markRaw(AudioTranscription) },
  { id: 'generate', label: '语音生成', description: '将文本创作为自然语音', component: markRaw(VoiceSynthesis) },
  { id: 'merge', label: '音视频合并', description: '无损封装 M4S 媒体流', component: markRaw(M4sMerger) }
]

const storedTool = localStorage.getItem('trave-map:media-tool')
const activeTool = ref(tools.some(tool => tool.id === storedTool) ? storedTool : 'transcribe')
const activeToolRef = ref(null)
const switchingTool = ref(false)
const activeComponent = computed(() => tools.find(tool => tool.id === activeTool.value)?.component || AudioTranscription)

async function selectTool(toolId) {
  if (toolId === activeTool.value || switchingTool.value) return
  switchingTool.value = true
  try {
    await activeToolRef.value?.deactivateModel?.()
    activeTool.value = toolId
    localStorage.setItem('trave-map:media-tool', toolId)
    await nextTick()
  } finally {
    switchingTool.value = false
  }
}
</script>
