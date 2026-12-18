<template>
  <section class="paper-classifier" aria-label="论文批量分类" :aria-busy="busy || active">
    <header><strong>论文领域分类</strong><span v-if="data">{{ data.classified }} 篇已分类 · {{ data.pending }} 篇待分类</span></header>
    <p>根据已保存的标题和摘要生成领域标签、中文标题与一句话导读。已完成的论文会跳过，按最新优先处理。</p>
    <div class="paper-controls">
      <label>本次最多 <select v-model.number="limit" :disabled="active || busy"><option v-for="n in [20, 100, 300, 1000]" :key="n" :value="n">{{ n }} 篇</option></select></label>
      <label><input v-model="unreadOnly" type="checkbox" :disabled="active || busy" />仅未读</label>
      <span v-if="date">范围：{{ date }}（北京时间）</span><span v-else>范围：当前来源全部日期</span>
    </div>
    <p class="paper-hint">任务范围由以上选项决定，不受搜索、领域筛选或列表分页影响。无摘要的论文跳过。与 AI 总结共用每日 {{ data?.ai?.limits?.dailyRequests || '—' }} 次请求额度，每批最多 8 篇；达到额度后停止，已完成结果保留。</p>
    <template v-if="!active">
      <label class="paper-consent"><input v-model="consent" type="checkbox" />同意将该范围内的论文标题和摘要发送至 {{ data?.ai?.destination || 'Grok' }}，可能产生费用。</label>
      <button type="button" :disabled="busy || !data?.ai?.available || !consent" @click="start">{{ busy ? '正在提交…' : '开始／继续分类' }}</button>
      <p v-if="data && !data.ai?.available" role="status">{{ data.ai?.message }}</p>
    </template>
    <template v-else>
      <progress :value="job.completed + job.skipped" :max="job.total || 1" :aria-label="`已分类 ${job.completed} 篇，共 ${job.total} 篇`"></progress>
      <button type="button" :disabled="busy" @click="cancel">停止任务</button>
    </template>
    <p v-if="job" role="status">{{ job.completed }} / {{ job.total }} 篇已保存 · {{ job.batches }} 批请求<template v-if="job.skipped"> · {{ job.skipped }} 篇内容变化已跳过</template> · {{ job.message }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" class="paper-error" role="alert">{{ error }} <button type="button" :disabled="busy" @click="load">重新读取状态</button></p>
  </section>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const props = defineProps({ feedId: { type: String, required: true }, date: { type: String, default: '' } })
const emit = defineEmits(['changed'])
const data = ref(null), limit = ref(100), unreadOnly = ref(true), consent = ref(false)
const busy = ref(false), error = ref(''), message = ref('')
const job = computed(() => data.value?.job)
const active = computed(() => job.value?.state === 'running')
const controller = new AbortController()
let disposed = false, timer = null, version = 0, lastProgress = null

async function load() {
  clearTimeout(timer)
  const requestVersion = ++version
  try {
    const result = await mediaJson(`/api/rss/papers/status?feedId=${encodeURIComponent(props.feedId)}`, { signal: controller.signal })
    if (disposed || requestVersion !== version) return
    if (data.value?.ai?.consentToken && data.value.ai.consentToken !== result.ai?.consentToken) consent.value = false
    data.value = result
    error.value = ''
    const progress = JSON.stringify([result.classified, result.job?.id, result.job?.completed, result.job?.state])
    if (lastProgress !== null && lastProgress !== progress) emit('changed')
    lastProgress = progress
    if (active.value && !document.hidden) timer = setTimeout(load, 2000)
  } catch (e) {
    if (!disposed && requestVersion === version && e.name !== 'AbortError') error.value = e.message || '分类状态读取失败'
  }
}

async function start() {
  if (busy.value || !consent.value || !data.value?.ai?.available) return
  busy.value = true
  error.value = ''; message.value = ''
  try {
    const result = await mediaJson('/api/rss/papers/jobs', {
      method: 'POST', headers: { 'X-RSS-AI-Request': '1' },
      body: { feedId: props.feedId, limit: limit.value, unreadOnly: unreadOnly.value, date: props.date || null,
        consent: true, consentToken: data.value.ai.consentToken },
    })
    if (disposed) return
    message.value = result.message || ''
    await load()
  } catch (e) {
    if (!disposed) error.value = e.message || '分类启动失败'
  } finally { if (!disposed) busy.value = false }
}

async function cancel() {
  if (!active.value || busy.value) return
  busy.value = true
  try {
    await mediaJson(`/api/rss/papers/jobs/${encodeURIComponent(job.value.id)}/cancel`, {
      method: 'POST', headers: { 'X-RSS-AI-Request': '1' },
    })
    if (!disposed) await load()
  } catch (e) { if (!disposed) error.value = e.message || '停止失败' }
  finally { if (!disposed) busy.value = false }
}

function visibility() {
  if (document.hidden) clearTimeout(timer)
  else void load()
}
onMounted(() => { void load(); document.addEventListener('visibilitychange', visibility) })
onBeforeUnmount(() => {
  disposed = true; version++; clearTimeout(timer); controller.abort()
  document.removeEventListener('visibilitychange', visibility)
})
</script>

<style scoped>
.paper-classifier { padding: 14px 18px; border-bottom: 1px solid #e4e8ef; background: #f7f9fc; font-size: 12px; color: #596577; }
header, .paper-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
header strong { color: #263449; font-size: 14px; }
p { margin: 8px 0; line-height: 1.6; }
label { display: inline-flex; align-items: center; gap: 5px; }
.paper-consent { display: flex; margin: 8px 0; line-height: 1.6; }
button, select { padding: 5px 9px; border: 1px solid #ccd6e4; border-radius: 6px; background: white; color: #304c75; font: inherit; }
button { cursor: pointer; } button:disabled { opacity: .5; cursor: default; }
progress { width: min(60%, 260px); height: 8px; margin-right: 12px; accent-color: #4d78bf; }
.paper-hint { color: #778296; } .paper-error { color: #a43f39; }
</style>
