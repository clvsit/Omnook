<template>
  <section ref="workspaceEl" class="audio-page">
    <header class="page-head">
      <div>
        <div class="eyebrow"><Disc3 :size="14" /> AUDIO LIBRARY</div>
        <h1>音频播放</h1>
        <p>从本地音频库连续播放，进度与收听记录会自动保留。</p>
      </div>
      <div class="head-actions">
        <button class="soft-button" type="button" :disabled="loading || !!uploadProgress" @click="openUpload()">
          <Upload :size="16" /> {{ uploadProgress || '上传音频' }}
        </button>
        <button class="soft-button" type="button" :disabled="loading || !!uploadProgress" @click="scanLibrary">
          <RefreshCw :size="16" :class="{ spinning: loading }" />
          扫描音频库
        </button>
        <button class="primary-button" type="button" :disabled="!audios.length" @click="playRandom">
          <Shuffle :size="16" /> 随机播放
        </button>
      </div>
    </header>

    <div class="stats-row">
      <div class="stat-card">
        <ListMusic :size="20" />
        <span><strong>{{ audios.length }}</strong> 首音频</span>
      </div>
      <div class="stat-card">
        <Users :size="20" />
        <span><strong>{{ authorCount }}</strong> 位作者</span>
      </div>
      <div class="stat-card">
        <Play :size="20" />
        <span><strong>{{ totalPlayCount }}</strong> 次播放</span>
      </div>
      <div class="stat-card">
        <Clock3 :size="20" />
        <span><strong>{{ formatLongDuration(totalListenDuration) }}</strong> 收听</span>
      </div>
    </div>

    <div v-if="uploadResult" class="notice upload-result" role="status">
      <span>{{ uploadResult }}</span>
      <button v-if="lastUpload" type="button" @click="editTrack(lastUpload)">编辑信息</button>
      <button type="button" @click="uploadResult = ''">关闭</button>
    </div>
    <div v-if="syncError" class="notice notice--error" role="alert">
      <CircleAlert :size="17" /> {{ syncError }}
      <button type="button" @click="refreshListening">重试</button>
    </div>
    <div v-if="errorMessage" class="notice notice--error">
      <CircleAlert :size="17" /> {{ errorMessage }}
      <button type="button" @click="errorMessage = ''">关闭</button>
    </div>

    <div class="audio-layout">
      <main class="player-card">


        <div v-if="currentAudio" class="now-playing">
          <div class="cover-stage" :style="coverStyle(currentAudio)">
            <div class="glow"></div>
            <div class="record" :class="{ 'record--playing': isPlaying }">
              <div class="record-lines"></div>
              <div class="record-label">
                <Music2 :size="35" />
              </div>
              <div class="record-hole"></div>
            </div>
            <div class="sound-bars" :class="{ 'sound-bars--active': isPlaying }" aria-hidden="true">
              <i v-for="bar in 18" :key="bar" :style="{ '--bar': bar }"></i>
            </div>
            <span class="playing-badge">{{ isPlaying ? '正在播放' : '已暂停' }}</span>
          </div>

          <div class="track-copy">
            <div class="track-title-line">
              <div>
                <span class="track-kicker">NOW PLAYING</span>
                <h2 :title="currentAudio.title">{{ currentAudio.title }}</h2>
                <p>{{ describe(currentAudio) }}</p>
              </div>
              <button
                class="icon-button favorite-button"
                :class="{ active: isFavorite(currentAudio.fileName) }"
                type="button"
                :title="isFavorite(currentAudio.fileName) ? '取消收藏' : '收藏'"
                @click="toggleFavorite(currentAudio.fileName)"
              >
                <Heart :size="20" :fill="isFavorite(currentAudio.fileName) ? 'currentColor' : 'none'" />
              </button>
            </div>

            <div class="seek-block">
              <input
                class="range range--seek"
                type="range"
                min="0"
                :max="duration || 0"
                step="0.1"
                :value="currentTime"
                aria-label="播放进度"
                @input="seekTo"
              />
              <div class="time-row">
                <span>{{ formatDuration(currentTime) }}</span>
                <span>{{ formatDuration(duration) }}</span>
              </div>
            </div>

            <div class="transport">
              <button class="icon-button" type="button" title="上一首" @click="playPrevious">
                <SkipBack :size="22" fill="currentColor" />
              </button>
              <button class="play-button" type="button" :title="isPlaying ? '暂停' : '播放'" @click="togglePlay">
                <Pause v-if="isPlaying" :size="28" fill="currentColor" />
                <Play v-else :size="28" fill="currentColor" />
              </button>
              <button class="icon-button" type="button" title="下一首" @click="playNext">
                <SkipForward :size="22" fill="currentColor" />
              </button>
            </div>

            <div class="player-options">
              <button class="icon-button" type="button" title="从头播放" @click="restartTrack">
                <RotateCcw :size="18" />
              </button>
              <div class="volume-control">
                <button class="icon-button icon-button--small" type="button" @click="toggleMute">
                  <VolumeX v-if="muted || volume === 0" :size="18" />
                  <Volume2 v-else :size="18" />
                </button>
                <input
                  class="range range--volume"
                  type="range"
                  min="0"
                  max="1"
                  step="0.01"
                  :value="muted ? 0 : volume"
                  aria-label="音量"
                  @input="changeVolume"
                />
              </div>
              <label class="rate-control">
                <Gauge :size="17" />
                <select v-model.number="playbackRate" aria-label="播放速度" @change="applyPlaybackRate">
                  <option v-for="rate in playbackRates" :key="rate" :value="rate">{{ rate }}×</option>
                </select>
              </label>
              <label class="auto-next">
                <input v-model="autoNext" type="checkbox" />
                <span>连续播放</span>
              </label>
            </div>

            <div class="track-meta">
              <span><Play :size="14" /> {{ currentAudio.playCount || 0 }} 次</span>
              <span><Clock3 :size="14" /> {{ formatLongDuration(currentListenDuration) }}</span>
              <span v-if="savedProgress(currentAudio.fileName) > 0">
                已记住 {{ formatDuration(savedProgress(currentAudio.fileName)) }}
              </span>
            </div>
          </div>
        </div>

        <div v-else class="empty-player">
          <div class="empty-disc"><Headphones :size="48" /></div>
          <h2>{{ loading ? '正在读取音频库…' : '选择一首音频开始播放' }}</h2>
          <p>将 MP3、WAV、M4A、FLAC 等文件放入 <code>data/audios/</code>，然后扫描音频库。</p>
          <button v-if="!loading" class="primary-button" type="button" @click="scanLibrary">
            <RefreshCw :size="16" /> 立即扫描
          </button>
        </div>
      </main>

      <aside class="library-card">
        <div class="library-head">
          <div>
            <span>PLAYLIST</span>
            <h2>音频列表</h2>
          </div>
          <button class="result-count" type="button" :disabled="loading" @click="categoryDialog.showModal()">分类管理</button>
          <button v-if="currentAudio" type="button" class="result-count" @click="locateCurrentAudio">定位当前</button>
          <span class="result-count">{{ filteredAudios.length }}</span>
        </div>

        <label class="search-box">
          <Search :size="17" />
          <input v-model.trim="searchKeyword" type="search" placeholder="搜索标题、作者、分类、标签或文件名" />
          <button v-if="searchKeyword" type="button" title="清空" @click="searchKeyword = ''">
            <X :size="15" />
          </button>
        </label>

        <div class="filter-row">
          <select v-model="selectedAuthor" aria-label="按作者筛选">
            <option value="">全部作者</option>
            <option v-for="author in authors" :key="author" :value="author">{{ author }}</option>
          </select>
          <select v-model="selectedCategory" aria-label="按分类筛选">
            <option value="">全部分类</option>
            <option v-for="name in categories" :key="name">{{ name }}</option>
          </select>
          <select v-model="selectedTag" aria-label="按标签筛选">
            <option value="">全部标签</option>
            <option v-for="name in tags" :key="name">{{ name }}</option>
          </select>
          <select v-model="sortBy" aria-label="排序方式">
            <option value="title">标题排序</option>
            <option value="recent">最近播放</option>
            <option value="popular">播放最多</option>
            <option value="progress">最近进度</option>
          </select>
        </div>

        <div class="tabs" role="tablist" aria-label="音频筛选">
          <button :class="{ active: filterMode === 'all' }" type="button" @click="filterMode = 'all'">全部</button>
          <button :class="{ active: filterMode === 'continue' }" type="button" @click="filterMode = 'continue'">继续听</button>
          <button :class="{ active: filterMode === 'favorite' }" type="button" @click="filterMode = 'favorite'">收藏</button>
        </div>

        <VirtualList ref="audioList" :items="filteredAudios" item-key="fileName" :estimate="64"
          :reset-key="JSON.stringify([searchKeyword, selectedAuthor, selectedCategory, selectedTag, filterMode, sortBy])" :reveal-key="currentAudio?.fileName"
          label="音频列表" class="track-list">
          <template #default="{ item: audio, index }">
          <div class="track-row">
          <button
            class="track-item"
            :class="{ active: currentAudio?.fileName === audio.fileName }"
            type="button"
            @click="selectAudio(audio, true)"
          >
            <span class="track-number">
              <span v-if="currentAudio?.fileName !== audio.fileName">{{ String(index + 1).padStart(2, '0') }}</span>
              <span v-else class="mini-bars" :class="{ playing: isPlaying }"><i></i><i></i><i></i></span>
            </span>
            <span class="track-main">
              <strong>{{ audio.title }}</strong>
              <small>{{ describe(audio) }}</small>
              <span v-if="progressPercent(audio.fileName)" class="progress-line">
                <i :style="{ width: `${progressPercent(audio.fileName)}%` }"></i>
              </span>
            </span>
            <span class="track-side">
              <Heart v-if="isFavorite(audio.fileName)" :size="13" fill="currentColor" />
              <small>{{ audio.playCount || 0 }} 次</small>
            </span>
          </button>
          <button type="button" class="edit-track" title="编辑信息" :aria-label="'编辑 ' + audio.title" @click="editTrack(audio)">
            <Pencil :size="15" />
          </button>
          </div>
          </template>
          <template #empty>
          <div v-if="!loading && !filteredAudios.length" class="list-empty">
            <Music2 :size="26" />
            <span>{{ audios.length ? '没有符合条件的音频' : '音频库还是空的' }}</span>
          </div>
          <div v-if="loading" class="list-empty">
            <LoaderCircle class="spinning" :size="26" />
            <span>正在扫描…</span>
          </div>
          </template>
        </VirtualList>
      </aside>
    </div>
    <dialog ref="categoryDialog" aria-labelledby="category-title" @close="resetCategory" @cancel="categoryBusy && $event.preventDefault()">
      <form @submit.prevent="submitCategory">
        <fieldset :disabled="categoryBusy">
          <h3 id="category-title">分类管理</h3>
          <template v-if="categoryAction === 'delete'">
            <p>确认删除「{{ categorySource }}」？</p>
            <small>该分类下的 {{ categoryCounts.get(categorySource) || 0 }} 首音频将变为未分类，文件和播放记录都会保留。</small>
          </template>
          <template v-else>
            <label for="category-name">{{ categorySource ? '重命名「' + categorySource + '」' : '新建分类' }}</label>
            <div class="category-row">
              <input id="category-name" ref="categoryInput" v-model="categoryName" autofocus placeholder="输入分类名称" />
              <button class="primary-button" :disabled="!categoryName.trim() || categoryName.trim() === categorySource">{{ categorySource ? '保存' : '添加' }}</button>
            </div>
          </template>
          <p v-if="categoryError" role="alert">{{ categoryError }}</p>
          <div v-if="!categorySource" class="category-list">
            <small v-if="!categories.length">暂无分类，可先添加分类，再上传或编辑音频。</small>
            <div v-for="name in categories" :key="name" class="category-row">
              <span>{{ name }} <small>（{{ categoryCounts.get(name) || 0 }} 首）</small></span>
              <button type="button" @click="startCategory('rename', name)">重命名</button>
              <button class="danger" type="button" @click="startCategory('delete', name)">删除</button>
            </div>
          </div>
          <footer>
            <button v-if="categorySource" type="button" class="soft-button" @click="resetCategory">取消</button>
            <button v-else type="button" class="soft-button" @click="categoryDialog.close()">完成</button>
            <button v-if="categoryAction === 'delete'" class="soft-button danger" type="submit">确认删除</button>
          </footer>
        </fieldset>
      </form>
    </dialog>

    <dialog ref="editor" @close="draft = null; pendingFiles = []" aria-labelledby="audio-editor-title" @cancel="saving && $event.preventDefault()">
      <form v-if="draft" @submit.prevent="submitMetadata">
        <fieldset :disabled="saving">
        <h3 id="audio-editor-title">{{ uploading ? '上传音频' : '编辑音频信息' }}</h3>
        <template v-if="uploading">
          <label>选择音频（可多选）<input required autofocus type="file" multiple accept=".mp3,.wav,.m4a,.m4b,.flac,.aac,.ogg,.opus,.wma,.webm" @change="chooseFiles" /></label>
          <small>名称留空时使用原文件名（含扩展名）。</small>
          <div class="upload-names">
            <label v-for="(item, index) in pendingFiles" :key="index">
              名称（选填） · {{ item.file.name }}
              <input v-model="item.title" :placeholder="item.file.name" />
            </label>
          </div>
          <small v-if="pendingFiles.length > 1">以下作者、分类和标签应用于本次选择的所有音频。</small>
        </template>
        <template v-else>

        <small>{{ draft.fileName }}</small>
        <label>标题<input v-model="draft.title" required autofocus /></label>
        </template>
        <label>作者<input v-model="draft.author" list="audio-authors"  :placeholder="uploading ? '留空时从文件名识别' : '未知作者'" /></label>
        <datalist id="audio-authors"><option v-for="name in authors" :key="name" :value="name" /></datalist>
        <label>分类<input v-model="draft.category" list="audio-categories" placeholder="输入或选择分类" /></label>
        <datalist id="audio-categories"><option v-for="name in categories" :key="name" :value="name" /></datalist>
        <label>标签<input v-model="draft.tags" placeholder="多个标签用逗号分隔" /></label>
        <div v-if="tags.length" class="tag-options">
          <button v-for="tag in tags" :key="tag" type="button" :aria-pressed="parseTags().includes(tag)" @click="toggleTag(tag)">{{ tag }}</button>
        </div>
        <p v-if="saveError" role="alert">{{ saveError }}</p>
        <footer>
          <button class="soft-button" type="button" :disabled="saving" @click="editor.close()">取消</button>
          <button class="primary-button" :disabled="saving || (uploading ? !pendingFiles.length : !draft.title.trim())">{{ uploading ? (uploadProgress || '开始上传') : (saving ? '保存中…' : '保存') }}</button>
        </footer>
        </fieldset>
      </form>
    </dialog>
  </section>
</template>

<script setup>
import { mediaJson } from '../api/client.js'
import VirtualList from './VirtualList.vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'
import { useAudioPlayback } from '../composables/useAudioPlayback.js'
import {
  CircleAlert,
  Clock3,
  Disc3,
  Gauge,
  Headphones,
  Heart,
  ListMusic,
  LoaderCircle,
  Music2,
  Pencil,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  Shuffle,
  SkipBack,
  SkipForward,
  Upload,
  Users,
  Volume2,
  VolumeX,
  X,
} from '@lucide/vue'


const audioList = ref(null)
const workspaceEl = ref(null)
useVisualHeight(workspaceEl)
const { syncError, refreshListening, changeCategory, categories, tags, saveMetadata, audios, currentAudio, currentTime, duration, isPlaying, loading, errorMessage, searchKeyword, selectedAuthor, selectedCategory, selectedTag, filterMode, sortBy, volume, muted, playbackRate, autoNext, playbackRates, authors, authorCount, totalPlayCount, totalListenDuration, currentListenDuration, filteredAudios, scanLibrary, selectAudio, togglePlay, seekTo, restartTrack, playPrevious, playNext, playRandom, changeVolume, toggleMute, applyPlaybackRate, isFavorite, toggleFavorite, savedProgress, progressPercent, coverStyle, formatDuration, formatLongDuration, ensureLibrary } = useAudioPlayback()
const categoryDialog = ref(null)
const categoryInput = ref(null)
const categoryName = ref('')
const categorySource = ref('')
const categoryAction = ref('create')
const categoryBusy = ref(false)
const categoryError = ref('')
const categoryCounts = computed(() => {
  const counts = new Map()
  for (const { category } of audios.value) counts.set(category, (counts.get(category) || 0) + 1)
  return counts
})

function resetCategory() {
  categoryAction.value = 'create'
  categoryName.value = categorySource.value = categoryError.value = ''
}

async function startCategory(action, name) {
  categoryAction.value = action
  categorySource.value = categoryName.value = name
  categoryError.value = ''
  await nextTick()
  categoryInput.value?.select()
}

async function submitCategory() {
  if (categoryBusy.value) return
  categoryBusy.value = true
  try {
    const name = categoryName.value.trim()
    await changeCategory(categoryAction.value, categorySource.value || name, name)
    resetCategory()
  } catch (error) {
    categoryError.value = error.message || '分类修改失败'
  } finally {
    categoryBusy.value = false
  }
}

const uploading = ref(false)
const pendingFiles = ref([])
const uploadProgress = ref('')
const uploadResult = ref('')
const lastUpload = ref(null)

async function openUpload() {
  uploading.value = true
  pendingFiles.value = []
  draft.value = { author: '', category: '', tags: '' }
  saveError.value = ''
  await nextTick()
  editor.value.showModal()
}

function chooseFiles(event) {
  pendingFiles.value = Array.from(event.target.files, file => ({ file, title: '' }))
}

async function uploadFiles() {
  const files = pendingFiles.value
  if (!files.length) return
  uploadResult.value = ''
  lastUpload.value = null
  const failures = []
  for (const [index, { file, title }] of files.entries()) {
    uploadProgress.value = `上传中 ${index + 1}/${files.length}`
    const body = new FormData()
    body.append('file', file)
    body.append('title', title.trim())
    body.append('author', draft.value.author)
    body.append('category', draft.value.category)
    for (const tag of parseTags()) body.append('tags', tag)
    try {
      const track = await mediaJson('/api/audio/upload', { method: 'POST', body })
      const existing = audios.value.find(item => item.fileName === track.fileName)
      if (existing) Object.assign(existing, track)
      else audios.value.push(track)
      if (files.length === 1) lastUpload.value = existing || track
      if (!currentAudio.value) selectAudio(existing || audios.value.at(-1), false)
    } catch (error) {
      failures.push(`${file.name}：${error.message || '上传失败'}`)
    }
  }
  uploadProgress.value = ''
  uploadResult.value = [`已上传 ${files.length - failures.length}/${files.length} 首音频`, ...failures].join('；')
}

const editor = ref(null)
const draft = ref(null)
const saving = ref(false)
const saveError = ref('')

function describe(audio) {
  return [audio.author || '未知作者', audio.category, ...(audio.tags || []).map(tag => '#' + tag)].filter(Boolean).join(' · ')
}

async function editTrack({ fileName, title, author, category, tags }) {
  uploading.value = false
  draft.value = { fileName, title, author: author || '', category: category || '', tags: (tags || []).join('，') }
  saveError.value = ''
  await nextTick()
  editor.value.showModal()
}

function parseTags() {
  return draft.value.tags.split(/[,，、]/).map(tag => tag.trim()).filter(Boolean)
}

function toggleTag(tag) {
  const selected = new Set(parseTags())
  if (selected.has(tag)) selected.delete(tag)
  else selected.add(tag)
  draft.value.tags = [...selected].join('，')
}

async function submitMetadata() {
  if (saving.value) return
  saving.value = true
  try {
    if (uploading.value) await uploadFiles()
    else await saveMetadata({ ...draft.value, tags: parseTags() })
    editor.value?.close()
  } catch (error) {
    saveError.value = error.message || '保存失败，请重试'
  } finally {
    saving.value = false
  }
}

const route = applyRouteQuery(searchKeyword)
watch([audios, () => route.query.file], () => {
  const file = route.query.file
  if (typeof file !== 'string') return
  const match = audios.value.find((item) => item.fileName === file)
  if (match) selectAudio(match, false)
}, { immediate: true })
async function locateCurrentAudio() {
  if (!filteredAudios.value.some(audio => audio.fileName === currentAudio.value?.fileName)) {
    searchKeyword.value = ''; selectedAuthor.value = selectedCategory.value = selectedTag.value = ''; filterMode.value = 'all'
  }
  await nextTick()
  audioList.value?.scrollToKey(currentAudio.value?.fileName)
}
onMounted(ensureLibrary)
</script>

<style scoped>
.audio-page {
  --ink: #172033;
  --muted: #718096;
  --line: #e5e9f2;
  --chrome: 3.25rem;
  min-width: 0;
  color: var(--ink);
  display: flex;
  flex-direction: column;
  min-height: 860px;
  height: max(860px, calc(var(--visual-height, 100dvh) - var(--chrome)));
}

button, input, select { font: inherit; }
button { cursor: pointer; }
button:disabled { cursor: not-allowed; opacity: .5; }

.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: 20px;
  flex-shrink: 0;
}
.eyebrow { display: flex; align-items: center; gap: 6px; color: #7c3aed; font-size: 11px; font-weight: 800; letter-spacing: 1.6px; }
.page-head h1 { margin: 7px 0 4px; font-size: clamp(27px, 3vw, 38px); line-height: 1; letter-spacing: -1.2px; }
.page-head p { margin: 0; color: var(--muted); font-size: 13px; }
.head-actions { display: flex; gap: 10px; flex-wrap: wrap; }
.soft-button, .primary-button {
  display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 40px; padding: 0 15px;
  border: 1px solid var(--line); border-radius: 12px; background: rgba(255,255,255,.84); color: #475569; font-size: 13px; font-weight: 700;
}
.soft-button:hover { border-color: #c4b5fd; color: #6d28d9; }
.primary-button { color: white; border-color: transparent; background: linear-gradient(135deg, #7c3aed, #db2777); box-shadow: 0 9px 20px rgba(124,58,237,.2); }
.primary-button:hover { transform: translateY(-1px); }

.stats-row { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; flex-shrink: 0; }
.stat-card { display: flex; align-items: center; gap: 11px; min-width: 0; padding: 14px 16px; border: 1px solid rgba(226,232,240,.9); border-radius: 15px; background: rgba(255,255,255,.72); color: #8b5cf6; }
.stat-card span { color: #64748b; font-size: 12px; }
.stat-card strong { margin-right: 4px; color: #1e293b; font-size: 16px; }

.notice { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; padding: 11px 14px; border-radius: 12px; font-size: 13px; }
.notice--error { color: #b91c1c; border: 1px solid #fecaca; background: #fef2f2; }
.upload-result { background: #f3e8ff; color: #6d28d9; }
.upload-result span { flex: 1; overflow-wrap: anywhere; max-height: 100px; overflow: auto; }
.notice button { margin-left: auto; border: 0; background: transparent; color: inherit; }

.audio-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(320px, 390px); gap: 16px; align-items: stretch; flex: 1 1 auto; min-height: 680px; }
.player-card, .library-card { border: 1px solid rgba(226,232,240,.92); border-radius: 22px; background: rgba(255,255,255,.88); box-shadow: 0 16px 48px rgba(76,55,122,.08); overflow: hidden; }
.player-card { min-height: 680px; height: 100%; }
.now-playing { display: grid; grid-template-columns: minmax(280px, .9fr) minmax(350px, 1.1fr); min-height: 680px; height: 100%; }

.cover-stage { position: relative; display: grid; place-items: center; min-height: 100%; overflow: hidden; background: linear-gradient(145deg, var(--cover-a), var(--cover-b)); }
.cover-stage::before { content: ''; position: absolute; inset: 0; background: radial-gradient(circle at 20% 12%, rgba(255,255,255,.3), transparent 32%), linear-gradient(180deg, transparent 55%, rgba(15,23,42,.28)); }
.cover-stage::after { content: ''; position: absolute; inset: 24px; border: 1px solid rgba(255,255,255,.22); border-radius: 24px; }
.glow { position: absolute; width: 60%; aspect-ratio: 1; border-radius: 50%; background: rgba(255,255,255,.28); filter: blur(45px); }
.record { position: relative; z-index: 2; display: grid; place-items: center; width: min(66%, 310px); aspect-ratio: 1; border-radius: 50%; background: repeating-radial-gradient(circle, #111827 0 3px, #252d3d 4px 7px); box-shadow: 0 28px 55px rgba(15,23,42,.42); }
.record--playing { animation: record-spin 9s linear infinite; }
.record-lines { position: absolute; inset: 11%; border-radius: 50%; border: 1px solid rgba(255,255,255,.08); box-shadow: 0 0 0 20px rgba(255,255,255,.025), 0 0 0 42px rgba(255,255,255,.025); }
.record-label { display: grid; place-items: center; width: 38%; aspect-ratio: 1; border-radius: 50%; color: white; background: linear-gradient(135deg, var(--cover-b), var(--cover-a)); }
.record-hole { position: absolute; width: 12px; height: 12px; border-radius: 50%; background: white; box-shadow: 0 0 0 4px rgba(15,23,42,.3); }
.playing-badge { position: absolute; z-index: 3; top: 38px; left: 38px; padding: 7px 11px; border: 1px solid rgba(255,255,255,.22); border-radius: 999px; color: white; background: rgba(15,23,42,.22); backdrop-filter: blur(8px); font-size: 11px; font-weight: 700; }
.sound-bars { position: absolute; z-index: 3; bottom: 36px; display: flex; align-items: end; gap: 4px; height: 34px; }
.sound-bars i { width: 3px; height: calc(5px + (var(--bar) % 6) * 4px); border-radius: 4px; background: rgba(255,255,255,.72); transform-origin: bottom; }
.sound-bars--active i { animation: sound-wave .8s ease-in-out infinite alternate; animation-delay: calc(var(--bar) * -45ms); }

.track-copy { display: flex; flex-direction: column; justify-content: center; padding: clamp(34px, 5vw, 70px); min-width: 0; }
.track-title-line { display: flex; align-items: flex-start; gap: 20px; }
.track-title-line > div { min-width: 0; flex: 1; }
.track-kicker { color: #a78bfa; font-size: 10px; font-weight: 800; letter-spacing: 1.7px; }
.track-copy h2 { margin: 9px 0 8px; overflow: hidden; color: #172033; font-size: clamp(25px, 3vw, 38px); line-height: 1.13; letter-spacing: -1px; text-overflow: ellipsis; }
.track-copy p { margin: 0; color: #7c3aed; font-size: 14px; font-weight: 650; }
.icon-button { display: grid; place-items: center; width: 42px; height: 42px; flex: none; border: 1px solid var(--line); border-radius: 50%; color: #64748b; background: white; }
.icon-button:hover { color: #7c3aed; border-color: #c4b5fd; }
.icon-button--small { width: 34px; height: 34px; border: 0; background: transparent; }
.favorite-button.active { color: #e11d48; border-color: #fecdd3; background: #fff1f2; }

.seek-block { margin-top: 44px; }
.range { display: block; width: 100%; height: 4px; accent-color: #8b5cf6; cursor: pointer; }
.time-row { display: flex; justify-content: space-between; margin-top: 8px; color: #94a3b8; font-size: 11px; font-variant-numeric: tabular-nums; }
.transport { display: flex; align-items: center; justify-content: center; gap: 18px; margin-top: 25px; }
.play-button { display: grid; place-items: center; width: 68px; height: 68px; border: 0; border-radius: 50%; color: white; background: linear-gradient(135deg, #7c3aed, #db2777); box-shadow: 0 14px 28px rgba(124,58,237,.28); }
.play-button:hover { transform: scale(1.04); }
.player-options { display: flex; align-items: center; justify-content: center; gap: 14px; margin-top: 28px; padding-top: 20px; border-top: 1px solid #f0f2f7; }
.volume-control { display: flex; align-items: center; width: 130px; }
.range--volume { flex: 1; }
.rate-control { display: flex; align-items: center; gap: 5px; color: #64748b; }
.rate-control select, .filter-row select { height: 34px; border: 1px solid var(--line); border-radius: 9px; color: #475569; background: white; outline: none; }
.rate-control select { border: 0; font-size: 12px; }
.auto-next { display: flex; align-items: center; gap: 7px; color: #64748b; font-size: 12px; white-space: nowrap; }
.auto-next input { accent-color: #7c3aed; }
.track-meta { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 20px; color: #94a3b8; font-size: 11px; }
.track-meta span { display: flex; align-items: center; gap: 5px; }

.empty-player { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 680px; height: 100%; padding: 40px; text-align: center; }
.empty-disc { display: grid; place-items: center; width: 128px; height: 128px; border-radius: 50%; color: white; background: repeating-radial-gradient(circle, #312e81 0 8px, #4c1d95 9px 15px); box-shadow: 0 18px 42px rgba(76,29,149,.25); }
.empty-player h2 { margin: 26px 0 8px; }
.empty-player p { max-width: 520px; margin: 0 0 22px; color: var(--muted); font-size: 13px; line-height: 1.7; }
.empty-player code { color: #6d28d9; }

.library-card { display: flex; flex-direction: column; min-height: 680px; height: 100%; padding: 20px; }
.library-head { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between; }
.library-head span:first-child { color: #a78bfa; font-size: 9px; font-weight: 800; letter-spacing: 1.4px; }
.library-head h2 { margin: 3px 0 0; font-size: 19px; }
.result-count { display: grid; place-items: center; min-width: 30px; height: 30px; padding: 0 8px; border-radius: 10px; color: #6d28d9; background: #f3e8ff; font-size: 12px; font-weight: 800; }
.search-box { display: flex; align-items: center; gap: 8px; margin-top: 16px; padding: 0 11px; height: 40px; border: 1px solid var(--line); border-radius: 11px; color: #94a3b8; background: #f8fafc; }
.search-box:focus-within { border-color: #c4b5fd; box-shadow: 0 0 0 3px #f3e8ff; }
.search-box input { min-width: 0; flex: 1; border: 0; outline: 0; color: #334155; background: transparent; font-size: 12px; }
.search-box button { display: grid; place-items: center; border: 0; color: #94a3b8; background: transparent; }
.filter-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }
.filter-row select { min-width: 0; padding: 0 8px; font-size: 11px; }
.tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin: 13px 0 8px; padding: 4px; border-radius: 10px; background: #f1f5f9; }
.tabs button { height: 29px; border: 0; border-radius: 7px; color: #64748b; background: transparent; font-size: 11px; font-weight: 700; }
.tabs button.active { color: #6d28d9; background: white; box-shadow: 0 2px 8px rgba(51,65,85,.08); }
.track-list { min-height: 0; flex: 1; overflow-y: auto; padding: 4px 2px 4px 0; scrollbar-width: thin; }
.track-row { display: grid; grid-template-columns: minmax(0, 1fr) 32px; align-items: center; }
.edit-track { display: grid; place-items: center; height: 34px; color: #64748b; border-radius: 8px; }
.edit-track:hover, .tag-options button[aria-pressed=true] { background: #ede9fe; color: #6d28d9; }
dialog { margin: auto; width: min(420px, 94vw); padding: 24px; border: none; border-radius: 18px; color: #334155; }
dialog::backdrop { background: #0f172a66; }
.category-list { max-height: 44vh; overflow: auto; }
.category-row { display: flex; align-items: center; gap: 12px; }
.category-row > span, .category-row > input { min-width: 0; flex: 1; }
.category-list .category-row { border-bottom: 1px solid #e2e8f0; padding: 12px 0; }
.category-list button { color: #6d28d9; }
dialog button.danger { color: #be123c; }
.upload-names { display: grid; gap: 10px; max-height: 24vh; overflow: auto; }
dialog input::file-selector-button { cursor: pointer; margin-right: 10px; color: #6d28d9; font-weight: 600; }
dialog fieldset { min-width: 0; border: 0; padding: 0; }
dialog fieldset, dialog label { display: grid; gap: 10px; font-size: 13px; overflow-wrap: anywhere; }
dialog h3 { font-size: 18px; font-weight: 700; }
dialog small { color: #64748b; }
dialog input { width: 100%; min-width: 0; padding: 9px; border: 1px solid #cbd5e1; border-radius: 8px; }
dialog footer, .tag-options { display: flex; gap: 8px; flex-wrap: wrap; }
dialog footer { justify-content: flex-end; margin-top: 8px; }
.tag-options { max-height: 90px; overflow: auto; }
.tag-options button { background: #f1f5f9; padding: 4px 9px; border-radius: 12px; }
dialog [role=alert] { color: #be123c; }
.track-item { display: grid; grid-template-columns: 32px minmax(0, 1fr) auto; align-items: center; gap: 9px; width: 100%; padding: 10px 8px; border: 0; border-radius: 11px; text-align: left; background: transparent; }
.track-item:hover { background: #f8fafc; }
.track-item.active { background: linear-gradient(90deg, #f3e8ff, #fdf2f8); }
.track-number { display: grid; place-items: center; color: #a1aabd; font-size: 10px; font-variant-numeric: tabular-nums; }
.track-main { min-width: 0; }
.track-main strong, .track-main small { display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.track-main strong { color: #334155; font-size: 12px; }
.track-item.active .track-main strong { color: #6d28d9; }
.track-main small { margin-top: 3px; color: #94a3b8; font-size: 10px; }
.track-side { display: flex; flex-direction: column; align-items: flex-end; gap: 5px; color: #e11d48; }
.track-side small { color: #a1aabd; font-size: 9px; }
.progress-line { display: block; height: 2px; margin-top: 6px; overflow: hidden; border-radius: 2px; background: #e8eaf0; }
.progress-line i { display: block; height: 100%; background: #a78bfa; }
.mini-bars { display: flex; align-items: end; gap: 2px; height: 14px; }
.mini-bars i { width: 2px; height: 5px; border-radius: 2px; background: #8b5cf6; }
.mini-bars.playing i { animation: mini-wave .6s ease-in-out infinite alternate; }
.mini-bars.playing i:nth-child(2) { animation-delay: -.3s; }
.mini-bars.playing i:nth-child(3) { animation-delay: -.15s; }
.list-empty { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 9px; min-height: 180px; color: #a1aabd; font-size: 11px; }
.spinning { animation: spin .8s linear infinite; }

@keyframes record-spin { to { transform: rotate(360deg); } }
@keyframes sound-wave { to { transform: scaleY(.35); opacity: .45; } }
@keyframes mini-wave { to { height: 13px; } }
@keyframes spin { to { transform: rotate(360deg); } }

@media (max-width: 1180px) {
  .audio-layout { grid-template-columns: 1fr; }
  .library-card { height: max(480px, calc(var(--visual-height, 100dvh) * 0.48)); min-height: 480px; }
}
@media (max-width: 900px) {
  .audio-page { min-height: 800px; height: max(800px, calc(var(--visual-height, 100dvh) - 8.5rem)); }
}
@media (max-width: 760px) {
  .page-head { align-items: stretch; flex-direction: column; }
  .head-actions > button { flex: 1; }
  .stats-row { grid-template-columns: 1fr 1fr; }
  .now-playing { grid-template-columns: 1fr; }
  .cover-stage { min-height: 390px; }
  .track-copy { padding: 32px 24px; }
  .player-options { flex-wrap: wrap; }
}
@media (max-width: 480px) {
  .stats-row { grid-template-columns: 1fr; }
  .cover-stage { min-height: 320px; }
  .filter-row { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
  .record--playing, .sound-bars--active i, .mini-bars.playing i, .spinning { animation: none; }
}
</style>
