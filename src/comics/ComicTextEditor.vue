<template>
  <section class="space-y-3 border-t border-base-300 pt-4">
    <div class="flex flex-wrap items-center gap-2">
      <h3 class="mr-auto font-semibold">台词</h3>
      <select v-model="language" aria-label="识别语言" class="select select-bordered select-sm">
        <option value="ch">简体中文</option>
        <option value="chinese_cht">繁体中文</option>
        <option value="japan">日语</option>
        <option value="en">英语</option>
      </select>
      <select v-model="order" aria-label="文字识别顺序" class="select select-bordered select-sm">
        <option value="ltr">从左到右</option>
        <option value="rtl">从右到左</option>
      </select>
      <button type="button" :disabled="recognizing || !original" class="btn btn-outline btn-sm" @click="recognize">
        {{ recognizing ? '正在识别…' : 'OCR 识别原图' }}
      </button>
      <button type="button" class="btn btn-sm" @click="addBlock">手动添加</button>
    </div>
    <p v-if="message" role="status" class="text-sm opacity-75">{{ message }}</p>
    <p v-if="error" role="alert" class="text-sm text-error">{{ error }}</p>

    <div v-if="suggestions.length" class="space-y-2 rounded-lg border border-base-300 bg-base-200 p-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h4 class="font-medium">待确认的 OCR 结果 · {{ suggestions.length }} 条</h4>
        <div class="flex gap-1">
          <button type="button" class="btn btn-ghost btn-sm" @click="clearSuggestions">收起结果</button>
          <button type="button" class="btn btn-sm" @click="applyAll">追加全部</button>
        </div>
      </div>
      <ul class="max-h-52 space-y-1 overflow-auto">
        <li v-for="block in suggestions" :key="block.id" class="flex items-center gap-2 rounded bg-base-100 p-2">
          <button type="button" class="min-w-0 flex-1 text-left text-sm break-words" @click="locate(block)">{{ block.text }}</button>
          <span v-if="block.confidence != null" class="text-xs opacity-70">{{ Math.round(block.confidence * 100) }}%</span>
          <button type="button" class="btn btn-ghost btn-xs" @click="applyBlock(block)">追加</button>
        </li>
      </ul>
    </div>

    <ol class="space-y-2">
      <li v-for="(block, index) in blocks" :key="block.id" class="space-y-2 rounded-lg border border-base-300 p-2">
        <div class="flex flex-wrap items-center gap-1">
          <span class="px-1 text-sm opacity-70">{{ index + 1 }}</span>
          <select v-model="block.kind" :aria-label="`第 ${index + 1} 条台词类型`" class="select select-bordered select-xs mr-auto">
            <option v-for="(label, value) in textKinds" :key="value" :value="value">{{ label }}</option>
          </select>
          <button v-if="canLocate(block)" type="button" class="btn btn-ghost btn-xs" @click="locate(block)">定位原图</button>
          <span v-else-if="block.polygons?.length" class="text-xs opacity-70">原图已变更</span>
          <button type="button" class="btn btn-ghost btn-xs" :disabled="index === 0" :aria-label="`上移第 ${index + 1} 条台词`" @click="moveItem(blocks, index, index - 1)">↑</button>
          <button type="button" class="btn btn-ghost btn-xs" :disabled="index === blocks.length - 1" :aria-label="`下移第 ${index + 1} 条台词`" @click="moveItem(blocks, index, index + 1)">↓</button>
          <button type="button" class="btn btn-ghost btn-xs" :disabled="index === 0" @click="mergeWithPrevious(index)">并入上条</button>
          <button type="button" class="btn btn-ghost btn-xs" title="在文本光标处拆分" @click="splitBlock($event, index)">拆分</button>
          <button type="button" class="btn btn-ghost btn-xs text-error" :aria-label="`删除第 ${index + 1} 条台词`" @click="removeBlock(index)">删除</button>
        </div>
        <textarea v-model="block.text" :aria-label="`第 ${index + 1} 条台词`" rows="2" maxlength="5000" class="textarea textarea-bordered w-full"></textarea>
      </li>
    </ol>
    <p v-if="!blocks.length && !suggestions.length" class="text-sm opacity-70">可从带字原图识别，也可直接录入。</p>
  </section>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { mediaJson } from '../api/client.js'
import { moveItem, textKinds } from './comicImages.js'

const props = defineProps({ page: { type: Object, required: true }, original: Object })
const emit = defineEmits(['regions'])
const blocks = computed(() => props.page.blocks)
const suggestions = ref([])
const language = ref('ch')
const order = ref('ltr')
const recognizing = ref(false)
const message = ref('')
const error = ref('')
let request

watch(language, value => { order.value = value === 'japan' ? 'rtl' : 'ltr' })
watch(() => [props.original?.id, props.original?.imageVersion], () => {
  request?.abort()
  recognizing.value = false
  error.value = ''
  message.value = ''
  clearSuggestions()
})
onUnmounted(() => request?.abort())

function canLocate(block) {
  return props.original && block.sourceImageId === props.original.id
    && block.sourceVersion === props.original.imageVersion && block.polygons?.length
}

function locate(block) {
  if (canLocate(block)) emit('regions', block.polygons)
}

async function recognize() {
  recognizing.value = true
  error.value = ''
  message.value = '正在识别带字原图。首次使用 PaddleOCR 时可能需要下载模型。'
  const controller = new AbortController()
  request = controller
  try {
    const data = await mediaJson('/api/comics/ocr', {
      method: 'POST',
      body: { imageId: props.original.id, language: language.value, order: order.value },
      signal: controller.signal,
    })
    if (controller.signal.aborted) return
    message.value = ''
    const existing = new Set(blocks.value.map(block => JSON.stringify([block.sourceImageId, block.sourceVersion, block.recognizedText, block.polygons])))
    suggestions.value = data.blocks.filter(block => !existing.has(JSON.stringify([block.sourceImageId, block.sourceVersion, block.recognizedText, block.polygons])))
    if (!suggestions.value.length) message.value = data.blocks.length ? '识别到的台词已添加。' : '这页没有识别出文字。'
  } catch (err) {
    if (!controller.signal.aborted) {
      error.value = err.message
      message.value = ''
    }
  } finally {
    if (!controller.signal.aborted) recognizing.value = false
  }
}

function clearSuggestions() {
  suggestions.value = []
  emit('regions', [])
}

function applyBlock(block) {
  blocks.value.push(block)
  suggestions.value = suggestions.value.filter(suggestion => suggestion.id !== block.id)
  locate(block)
}

function applyAll() {
  blocks.value.push(...suggestions.value)
  clearSuggestions()
}

function addBlock() {
  blocks.value.push({ id: crypto.randomUUID(), kind: 'dialogue', text: '', polygons: [] })
}

function mergeWithPrevious(index) {
  const previous = blocks.value[index - 1]
  const current = blocks.value[index]
  const text = [previous.text, current.text].filter(Boolean).join('\n')
  if (text.length > 5000) return
  previous.text = text
  const valid = [previous, current].filter(canLocate)
  if (valid.length) {
    previous.polygons = valid.flatMap(block => block.polygons).slice(0, 100)
    previous.sourceImageId = props.original.id
    previous.sourceVersion = props.original.imageVersion
  }
  previous.recognizedText = [previous.recognizedText, current.recognizedText].filter(Boolean).join('\n').slice(0, 5000) || null
  previous.confidence = null
  removeBlock(index)
}

function splitBlock(event, index) {
  const textarea = event.currentTarget.closest('li').querySelector('textarea')
  const block = blocks.value[index]
  const offset = textarea.selectionStart
  if (!offset || offset === block.text.length) {
    textarea.focus()
    return
  }
  const tail = { ...block, id: crypto.randomUUID(), text: block.text.slice(offset).trimStart() }
  block.text = block.text.slice(0, offset).trimEnd()
  blocks.value.splice(index + 1, 0, tail)
}

function removeBlock(index) {
  blocks.value.splice(index, 1)
  emit('regions', [])
}
</script>
