<template>
  <section class="memory-page">
    <header><h1>翻牌记忆</h1><p>记住图片的位置，把相同的两张一起翻开。</p></header>
    <p v-if="error || storageError" class="notice error" role="alert">{{ error || storageError }}</p>
    <div v-if="otherActive" class="notice">有一轮挑战尚未完成，倒计时仍在继续。<RouterLink :to="{ name: activeRoute }">返回当前挑战</RouterLink></div>
    <div v-else-if="!round" class="setup">
      <div class="intro"><h2>一张图片，两个位置</h2><div class="sample-grid" aria-hidden="true"><span v-for="n in 12" :key="n"><Brain :size="30" /><small>{{ String(n).padStart(2, '0') }}</small></span></div><p>开局短暂亮牌，随后自动盖住。每次翻开两张，相同即可配对。</p></div>
      <aside class="settings"><h2>设置本轮挑战</h2><label for="memory-folder">图片目录</label><select id="memory-folder" v-model="folderId" :disabled="preparing || loadingFolders"><option value="" disabled>请选择图片目录</option><option v-for="folder in folders" :key="folder.id" :value="folder.id">{{ folderPath(folder) }}</option></select><p class="hint">{{ loadingFolders ? '正在读取目录…' : folderTotal === null ? '选择目录后读取图片数量' : `当前目录 ${folderTotal} 张图片，仅从此目录随机抽取。` }}</p><button v-if="!folders.length && !loadingFolders" @click="loadFolders">重新读取目录</button>
        <fieldset :disabled="preparing"><legend>选择难度</legend><label v-for="item in MEMORY_LEVELS" :key="item.id"><input v-model="levelId" type="radio" name="memory-level" :value="item.id" /><strong>{{ item.label }}</strong><span>{{ item.pairs }} 对 · {{ item.seconds / 60 }} 分钟</span></label></fieldset>
        <p v-if="folderTotal !== null && folderTotal < level.pairs" class="hint error">此难度至少需要 {{ level.pairs }} 张不同图片，请切换目录或难度。</p>
        <ChallengeMediaSettings ref="mediaSettings" />
        <p class="rules">开局记忆 {{ level.previewSeconds }} 秒，之后开始倒计时。配对成功的卡牌会保留标记；未配对的两张会在短暂停留后盖回。离开或刷新不会重置时间。超时后须完整观看随机视频，或转盘抽取并接受惩罚后退出。</p>
        <button class="primary start" :disabled="preparing || folderTotal === null || folderTotal < level.pairs || !mediaSettings?.ready" @click="startRound">{{ preparing ? preparation : '随机出题，开始记忆' }}</button>
      </aside>
    </div>
    <template v-else-if="round.phase === 'puzzle'">
      <div class="round-bar"><div><h2>{{ currentLevel.label }} · {{ round.folder.name }}</h2><p class="memory-progress" role="status">已配对 {{ round.matched.length / 2 }} / {{ round.images.length }} 对 · 尝试 {{ round.moves }} 次 · 失配 {{ round.mistakes }} 次</p></div><div class="timer" :class="{ urgent: secondsLeft <= 15 }" role="timer" :aria-label="`剩余 ${secondsLeft} 秒`"><Clock3 :size="20" />{{ formatTime(secondsLeft) }}</div></div>
      <p class="instruction" aria-live="polite">{{ previewing ? `记忆时间：还有 ${Math.ceil((round.previewUntil - now) / 1000)} 秒，记住这些位置。` : round.openCards.length === 2 ? '这两张不同，稍后自动盖回。' : round.openCards.length ? '再翻一张，找出它的另一半。' : '选择两张卡牌，找出相同的图片。' }}</p>
      <div class="memory-grid" :style="{ '--columns': currentLevel.columns }">
        <button v-for="(face, index) in round.deck" :key="index" class="memory-card" :class="{ revealed: isRevealed(index), matched: round.matched.includes(index) }" :disabled="previewing || round.matched.includes(index) || round.openCards.length === 2" :aria-label="round.matched.includes(index) ? `第 ${index + 1} 张，已配对` : isRevealed(index) ? `第 ${index + 1} 张，${round.images[face].title}` : `第 ${index + 1} 张，未翻开`" @click="flip(index)">
          <span class="card-inner"><span class="card-back" :aria-hidden="isRevealed(index)"><Brain :size="28" /><small>{{ String(index + 1).padStart(2, '0') }}</small></span><span class="card-front" :aria-hidden="!isRevealed(index)"><img :src="round.images[face].image" alt="" draggable="false" /><span v-if="round.matched.includes(index)" class="match-mark"><Check :size="17" /></span></span></span>
        </button>
      </div>
      <footer><span>每张图片各有两张；全部配对即可通关。</span><button @click="giveUp">放弃本轮，进入观看任务</button></footer>
    </template>
    <div v-else-if="round.phase === 'watch'" class="notice" role="status">正在进入全站观看任务…</div>
    <div v-else class="complete" role="status"><CheckCircle2 :size="44" /><h2>{{ round.phase === 'solved' ? '全部配对成功！' : round.phase === 'exited' ? '已接受惩罚，退出本轮' : '观看任务已完成' }}</h2><p v-if="round.phase === 'solved'">找到了 {{ round.images.length }} 对图片，共尝试 {{ round.moves }} 次，失配 {{ round.mistakes }} 次。</p><p v-else-if="round.phase === 'exited'">{{ round.exitDraw.penalty.label }}：{{ round.exitDraw.penalty.details }}</p><RouterLink v-if="round.phase === 'exited'" to="/tools/choice-wheel">查看我的惩罚任务</RouterLink><button class="primary" @click="newRound">再来一局</button></div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { Brain, Check, CheckCircle2, Clock3 } from '@lucide/vue'
import ChallengeMediaSettings from './ChallengeMediaSettings.vue'
import { mediaJson } from '../api/client.js'
import { useVideoPuzzleSession, VIDEO_PUZZLE_STORAGE_KEY } from '../composables/useVideoPuzzleSession.js'
import { MEMORY_LEVELS, flipMemoryCard, memoryDeck, sampleMemoryImages, settleMemoryRound } from '../utils/memoryMatch.js'
import { memoryImageSnapshots } from '../utils/memoryImages.js'
const { session, storageError, persist, checkDeadline, activeRoute } = useVideoPuzzleSession()
const round = computed(() => session.value?.game === 'memory' ? session.value : null)
const otherActive = computed(() => session.value?.phase === 'puzzle' && !round.value)
const folders = ref([]), folderId = ref(''), folderTotal = ref(null), loadingFolders = ref(false)
const levelId = ref('easy'), mediaSettings = ref(null), error = ref(''), preparing = ref(false), preparation = ref('正在随机抽图…'), now = ref(Date.now())
const level = computed(() => MEMORY_LEVELS.find(item => item.id === levelId.value))
const currentLevel = computed(() => MEMORY_LEVELS.find(item => item.id === round.value?.levelId))
const previewing = computed(() => round.value && now.value < round.value.previewUntil)
const secondsLeft = computed(() => round.value ? Math.max(0, Math.min(round.value.seconds, Math.ceil((round.value.deadline - now.value) / 1000))) : 0)
let clock, countRequest, preparationRequest, disposed = false
function folderPath(folder) { const names = [folder.name], visited = new Set([folder.id]); let parent = folders.value.find(item => item.id === folder.parentId); while (parent && !visited.has(parent.id)) { visited.add(parent.id); names.unshift(parent.name); parent = folders.value.find(item => item.id === parent.parentId) } return names.join(' / ') }
async function loadFolders() { loadingFolders.value = true; error.value = ''; try { const data = await mediaJson('/api/image/folders'); if (disposed) return; folders.value = data.folders || []; folderId.value = folders.value.find(item => item.imageCount >= level.value.pairs)?.id || folders.value[0]?.id || ''; if (!folders.value.length) error.value = '图片管理中还没有目录，请先创建目录并添加图片。' } catch (reason) { if (!disposed) error.value = reason.message || '目录读取失败。' } finally { loadingFolders.value = false } }
watch(folderId, async id => { countRequest?.abort(); countRequest = new AbortController(); const request = countRequest; folderTotal.value = null; error.value = ''; if (!id) return; try { const data = await mediaJson(`/api/image?${new URLSearchParams({ folderId: id, offset: 0, limit: 1 })}`, { signal: request.signal }); if (!request.signal.aborted) folderTotal.value = data.total || 0 } catch (reason) { if (!request.signal.aborted) error.value = reason.message || '图片数量读取失败。' } })
async function startRound() {
  if (preparing.value || ['puzzle', 'watch'].includes(session.value?.phase)) return
  const media = mediaSettings.value?.getSelection(), selected = folders.value.find(item => item.id === folderId.value), difficulty = level.value
  if (!media || !selected || folderTotal.value < difficulty.pairs) return
  preparing.value = true; preparation.value = '正在随机抽图…'; error.value = ''; preparationRequest = new AbortController()
  try {
    const source = await sampleMemoryImages(params => mediaJson(`/api/image?${new URLSearchParams(params)}`, { signal: preparationRequest.signal }), selected.id, difficulty.pairs)
    const images = await memoryImageSnapshots(source, preparationRequest.signal, (done, total) => { preparation.value = `读取图片 ${done} / ${total}` })
    if (disposed || ['puzzle', 'watch'].includes(session.value?.phase)) return
    const previewUntil = Date.now() + difficulty.previewSeconds * 1000
    const next = { game: 'memory', phase: 'puzzle', ...media, levelId: difficulty.id, seconds: difficulty.seconds, folder: { id: selected.id, name: folderPath(selected) }, images, deck: memoryDeck(difficulty.pairs), matched: [], openCards: [], hideAt: null, previewUntil, deadline: previewUntil + difficulty.seconds * 1000, moves: 0, mistakes: 0, watched: 0 }
    localStorage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next)); session.value = next; now.value = Date.now()
  } catch (reason) { if (!disposed) error.value = reason.message || '图片准备失败，请重新抽取。' } finally { preparing.value = false }
}
function tick() { now.value = Date.now(); checkDeadline(); if (round.value) { const next = settleMemoryRound(round.value, now.value); if (next !== round.value) { session.value = next; persist() } } }
function isRevealed(index) { return previewing.value || round.value.matched.includes(index) || round.value.openCards.includes(index) }
function flip(index) { tick(); if (!round.value) return; const next = flipMemoryCard(round.value, index, now.value); if (next !== round.value) { session.value = next; persist() } }
function giveUp() { tick(); if (round.value?.phase === 'puzzle') { session.value = { ...round.value, phase: 'watch', watched: 0 }; persist() } }
function newRound() { if (round.value && ['solved', 'watched', 'exited'].includes(round.value.phase)) { session.value = null; persist() } }
function formatTime(seconds) { return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}` }
onMounted(() => { loadFolders(); tick(); clock = setInterval(tick, 150) })
onBeforeUnmount(() => { disposed = true; clearInterval(clock); countRequest?.abort(); preparationRequest?.abort(); if (round.value) persist() })
</script>

<style scoped>
.memory-page { max-width: 1240px; margin: auto; color: #202330; } header { margin-bottom: 26px; } h1 { font-size: clamp(26px, 3vw, 34px); font-weight: 750; letter-spacing: -.025em; } header p { margin-top: 8px; color: #686d7c; font-size: 14px; line-height: 1.8; } h2 { font-size: 18px; font-weight: 700; } button, select { font: inherit; } button { cursor: pointer; } button:disabled { cursor: default; } :is(button, select, input):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; } .setup { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(320px, 1fr); gap: 28px; align-items: start; } .intro { padding: 26px; background: #eeedf8; border-radius: 16px; } .intro > p { color: #686d7c; font-size: 13px; line-height: 1.9; } .sample-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 26px 0; } .sample-grid > span { aspect-ratio: .9; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; border-radius: 10px; background: #5d52b8; color: #e6e3fb; } small { font-size: 11px; font-variant-numeric: tabular-nums; opacity: .75; } .settings { background: white; border: 1px solid #e6e7ed; border-radius: 14px; padding: 24px; } .settings > label { display: block; margin: 24px 0 8px; font-size: 14px; font-weight: 700; } select { width: 100%; min-width: 0; padding: 11px; border: 1px solid #e6e7ed; border-radius: 8px; background: #f7f8fa; font-size: 13px; } .hint, .rules { margin-top: 10px; font-size: 12px; line-height: 1.9; color: #686d7c; } fieldset { padding: 0; border: 0; margin: 24px 0; } legend { font-size: 14px; font-weight: 700; } fieldset label { display: flex; align-items: center; gap: 10px; padding: 13px 0; border-bottom: 1px solid #e6e7ed; font-size: 13px; cursor: pointer; } fieldset span { margin-left: auto; color: #686d7c; } input { accent-color: #4f46e5; } .rules { margin-top: 22px; } button:not(.memory-card) { border: 1px solid #e6e7ed; border-radius: 9px; background: white; color: #334155; padding: 11px 14px; font-size: 13px; font-weight: 600; } button.primary { color: white; border-color: #4f46e5; background: #4f46e5; } .start { margin-top: 22px; width: 100%; min-height: 44px; } button:disabled:not(.memory-card) { opacity: .45; } .round-bar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 18px; } .round-bar h2 { font-size: 16px; overflow-wrap: anywhere; } .memory-progress { color: #047857; font-size: 13px; margin-top: 8px; font-variant-numeric: tabular-nums; } .timer { display: flex; align-items: center; gap: 8px; color: #4f46e5; font-size: 27px; font-weight: 750; font-variant-numeric: tabular-nums; flex-shrink: 0; } .timer.urgent { color: #dc2626; } .instruction { min-height: 36px; margin-bottom: 14px; color: #686d7c; font-size: 13px; line-height: 1.8; } .memory-grid { display: grid; grid-template-columns: repeat(var(--columns), minmax(0, 1fr)); gap: 12px; max-width: 1000px; margin: auto; } .memory-card { padding: 0; border: 0; border-radius: 11px; background: transparent; perspective: 900px; aspect-ratio: 4 / 3; } .card-inner { display: block; position: relative; width: 100%; height: 100%; transform-style: preserve-3d; transition: transform .25s ease; } .revealed .card-inner { transform: rotateY(180deg); } .card-back, .card-front { position: absolute; inset: 0; border-radius: 11px; backface-visibility: hidden; overflow: hidden; } .card-back { background: #5d52b8; color: #e6e3fb; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 12px; border: 1px solid #766bcc; } .memory-card:not(:disabled):hover .card-back { background: #4f46a5; } .card-front { transform: rotateY(180deg); background: #e8eaf0; border: 2px solid #d8dbe6; } .card-front img { width: 100%; height: 100%; object-fit: contain; } .matched .card-front { border-color: #059669; } .matched img { opacity: .65; } .match-mark { position: absolute; right: 5px; bottom: 5px; display: flex; padding: 3px; background: #047857; color: white; border-radius: 50%; } footer { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px; margin-top: 24px; } footer > span { color: #686d7c; font-size: 12px; } .notice { background: white; padding: 24px; border-radius: 12px; line-height: 2; font-size: 14px; margin-bottom: 20px; } .notice a { display: block; } a { color: #4f46e5; text-decoration: underline; } .error { color: #9a3412; } .notice.error { background: #fff7ed; } .complete { display: flex; align-items: center; flex-direction: column; gap: 20px; padding: 48px 24px; background: white; border-radius: 14px; text-align: center; } .complete > svg { color: #059669; } .complete p { color: #686d7c; font-size: 14px; line-height: 1.8; }
@media (max-width: 900px) { .setup { grid-template-columns: minmax(0, 1fr); } .intro { display: none; } } @media (max-width: 600px) { .settings { padding: 20px; } .memory-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; } .memory-card { aspect-ratio: 1; border-radius: 8px; } .card-back, .card-front { border-radius: 8px; } .card-back { gap: 7px; } .card-back > svg { width: 22px; height: 22px; } .timer { font-size: 23px; } .memory-progress { font-size: 12px; line-height: 1.8; } } @media (prefers-reduced-motion: reduce) { .card-inner { transition: none; } }
</style>
