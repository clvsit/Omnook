<template>
  <section class="challenge-media">
    <label for="difference-audio">干扰音频（音频管理）</label>
    <select id="difference-audio" v-model="selectedAudio" :disabled="loading || !audios.length"><option value="__random__">随机选择一首</option><option v-for="audio in audios" :key="audio.fileName" :value="audio.fileName">{{ audio.title || audio.fileName }}</option></select>
    <p>挑战期间循环播放所选音频。开始时另抽取一个本地视频，超时后完整观看，或通过惩罚转盘退出。</p>
    <p v-if="loading" role="status">正在准备音频与视频库…</p>
    <p v-if="error" class="media-error" role="alert">{{ error }}</p>
    <button v-if="!ready && !loading" type="button" @click="load">重新读取媒体库</button>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { mediaJson } from '../api/client.js'
const audios = ref([])
const videos = ref([])
const selectedAudio = ref('__random__')
const loading = ref(false)
const error = ref('')
let disposed = false
const ready = computed(() => !loading.value && audios.value.length > 0 && videos.value.length > 0 && (selectedAudio.value === '__random__' || audios.value.some(item => item.fileName === selectedAudio.value)))
async function library(type, property) {
  let data = await mediaJson(`/api/${type}/info`)
  if (!data[property]?.length) data = await mediaJson(`/api/${type}/scan`, { method: 'POST' })
  return (data[property] || []).filter(item => item.fileName && item.sourceType !== 'network')
}
async function load() {
  loading.value = true
  error.value = ''
  const result = await Promise.allSettled([library('audio', 'audios'), library('video', 'videos')])
  if (disposed) return
  audios.value = result[0].status === 'fulfilled' ? result[0].value : []
  videos.value = result[1].status === 'fulfilled' ? result[1].value : []
  const problems = []
  if (!audios.value.length) problems.push('请在音频管理中添加可播放的音频')
  if (!videos.value.length) problems.push('请在视频管理中添加本地视频，用于超时任务')
  error.value = problems.join('；')
  loading.value = false
}
function getSelection() {
  if (!ready.value) return null
  const audio = selectedAudio.value === '__random__' ? audios.value[Math.floor(Math.random() * audios.value.length)] : audios.value.find(item => item.fileName === selectedAudio.value)
  const video = videos.value[Math.floor(Math.random() * videos.value.length)]
  return { video: { fileName: video.fileName, title: video.title || video.fileName }, interferenceAudio: { fileName: audio.fileName, title: audio.title || audio.fileName } }
}
defineExpose({ ready, getSelection })
onMounted(load)
onBeforeUnmount(() => { disposed = true })
</script>

<style scoped>
.challenge-media label { display: block; margin-bottom: 8px; font-size: 14px; font-weight: 700; }
.challenge-media select { width: 100%; min-width: 0; border: 1px solid #e6e7ed; border-radius: 8px; padding: 11px; background: #f7f8fa; font-size: 13px; }
.challenge-media p { margin-top: 10px; color: #686d7c; font-size: 12px; line-height: 1.8; }
.challenge-media p.media-error { color: #9a3412; }
.challenge-media button { margin-top: 10px; padding: 9px 12px; border: 1px solid #e6e7ed; border-radius: 8px; background: white; color: #4f46e5; cursor: pointer; font-size: 12px; }
:is(select, button):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
</style>
