<template>
  <section class="ai-summary" aria-label="AI 总结" :aria-busy="state.loading || active">
    <header>
      <strong><Sparkles :size="17" />AI 总结</strong>
      <button v-if="summary" type="button" :aria-expanded="!collapsed" @click="collapsed = !collapsed">{{ collapsed ? '展开' : '收起' }}</button>
    </header>
    <p v-if="state.loading" class="ai-hint" role="status">正在读取总结状态…</p>
    <template v-else>
      <p class="ai-hint">{{ scopeLabel }}<template v-if="summary ? summary.truncated : state.data?.truncated"> · 已截取部分内容</template></p>
      <p v-if="state.data?.stale" class="ai-warning">文章或模型配置已变化，以下为旧总结。</p>
      <div v-if="summary && !collapsed" class="ai-result">
        <p class="ai-overview">{{ summary.overview }}</p>
        <ul><li v-for="(point, i) in summary.keyPoints" :key="i">{{ point }}</li></ul>
        <p v-for="(limit, i) in summary.limitations" :key="i" class="ai-hint">信息限制：{{ limit }}</p>
        <p class="ai-meta">{{ summary.model }} · {{ formatDate(summary.createdAt) }}<template v-if="summary.truncated"> · 基于部分内容</template></p>
      </div>
      <p v-if="active" role="status" class="ai-hint">{{ job.state === 'queued' ? '等待模型处理…' : '正在总结，您可以继续阅读…' }}</p>
      <p v-else-if="job?.message" class="ai-warning" role="status">{{ job.message }}</p>
      <p v-if="!ready" class="ai-hint">{{ contentError ? '正文加载失败，请重新打开文章后再生成。' : '正在加载文章内容…' }}</p>
      <p v-else-if="!state.status?.available" class="ai-hint">{{ state.status?.message || 'AI 服务暂不可用' }}</p>
      <p v-else-if="state.data && !state.data.sufficient" class="ai-hint">当前内容不足，无法可靠总结。</p>
      <p v-if="state.error" class="ai-warning" role="alert">{{ state.error }}</p>
      <div class="ai-actions">
        <button v-if="!active" type="button" :disabled="!canGenerate" @click="requestGeneration(Boolean(summary))">
          <Sparkles :size="15" />{{ state.busy ? '正在提交…' : summary ? '重新生成' : '生成总结' }}
        </button>
        <button v-else type="button" :disabled="state.busy" @click="controller.cancel(job.id)">取消任务</button>
        <button v-if="summary" type="button" @click="copySummary"><Copy :size="15" />{{ copied ? '已复制' : '复制' }}</button>
        <button v-if="state.error" type="button" :disabled="state.busy" @click="controller.resume()">重新读取状态</button>
      </div>
      <div v-if="showConsent" class="ai-consent" role="group" aria-label="确认内容外发">
        <p>生成总结会将当前文章的标题、来源名称和可用文本发送至 {{ state.status?.destination }}（{{ state.status?.provider }}），可能产生费用。AI 总结仅供辅助阅读。</p>
        <label><input v-model="remember" type="checkbox" />记住对该服务地址的确认</label>
        <div class="ai-actions">
          <button type="button" :disabled="state.busy" @click="confirmGeneration">同意并生成</button>
          <button type="button" @click="showConsent = false">暂不生成</button>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Sparkles, Copy } from '@lucide/vue'
import { useRssAiSummary } from '../composables/useRssAiSummary.js'

const props = defineProps({ itemId: { type: String, required: true }, ready: Boolean, contentError: Boolean })
const { state, controller } = useRssAiSummary(() => props.itemId, () => props.ready)
const collapsed = ref(false)
const copied = ref(false)
const showConsent = ref(false)
const remember = ref(false)
let requestedForce = false
const summary = computed(() => state.data?.summary)
const job = computed(() => state.data?.job)
const active = computed(() => ['queued', 'running'].includes(job.value?.state))
const canGenerate = computed(() => props.ready && state.status?.available && state.data?.sufficient && !state.busy && !active.value && !state.loading)
const scopeLabel = computed(() => ((summary.value?.inputScope || state.data?.inputScope) === 'rss_summary' ? '基于 RSS 提供的内容，可能仅含摘要' : '基于当前存储的 RSS 内容，不保证原文完整'))
const consentKey = () => `rss-ai-consent:${state.status?.consentToken}`
watch(() => props.itemId, () => { collapsed.value = false; copied.value = false; showConsent.value = false })
watch(() => state.status?.consentToken, () => { showConsent.value = false })

function requestGeneration(force) {
  if (!canGenerate.value) return
  requestedForce = force
  let remembered = false
  try { remembered = localStorage.getItem(consentKey()) === 'yes' } catch { /* Storage may be disabled. */ }
  if (remembered) controller.generate(force, state.status.consentToken)
  else showConsent.value = true
}
function confirmGeneration() {
  if (!canGenerate.value) return
  if (remember.value) {
    try { localStorage.setItem(consentKey(), 'yes') } catch { /* Consent remains valid for this request. */ }
  }
  showConsent.value = false
  controller.generate(requestedForce, state.status.consentToken)
}
async function copySummary() {
  try {
    await navigator.clipboard.writeText([summary.value.overview, ...summary.value.keyPoints.map((point) => `• ${point}`), ...summary.value.limitations].join('\n'))
    copied.value = true
  } catch { state.error = '复制失败，请手动选择总结文本复制。' }
}
function formatDate(value) { return new Date(value).toLocaleString('zh-CN') }
</script>

<style scoped>
.ai-summary { margin: 18px 0 24px; padding: 16px; border: 1px solid #e6d7ca; border-radius: 12px; background: #fffaf5; color: #384154; font-size: 15px; line-height: 1.7; }
header, header strong, .ai-actions { display: flex; align-items: center; gap: 8px; }
header { justify-content: space-between; } header strong { font-size: 16px; color: #9f481e; }
p { margin: 8px 0; } .ai-hint,.ai-meta { color: #687182; font-size: 13px; } .ai-warning { color: #a34b25; font-size: 13px; }
.ai-overview { font-weight: 600; } ul { padding-left: 22px; margin: 10px 0; } li + li { margin-top: 7px; }
.ai-actions { flex-wrap: wrap; margin-top: 12px; }
button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; border: 1px solid #decdbf; border-radius: 8px; padding: 7px 10px; background: white; color: #98481f; font-size: 13px; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; } button:focus-visible { outline: 2px solid #dc713a; outline-offset: 2px; }
.ai-consent { margin-top: 14px; border-top: 1px solid #e6d7ca; padding-top: 10px; font-size: 13px; } label { display: flex; align-items: center; gap: 7px; }
</style>
