<template>
  <section class="ns-studio">
    <header class="ns-top">
      <RouterLink to="/novel">全部小说</RouterLink>
      <input v-model="title" class="ns-title" @change="saveMeta" />
      <a class="ns-export" :href="exportMdUrl">导出 md</a>
      <a class="ns-export" :href="exportZipUrl">导出 zip</a>
      <button type="button" class="ns-quiet-btn" @click="clearJobs">清除生成日志</button>
      <button type="button" class="ns-danger" @click="removeProject">删除</button>
    </header>
    <p v-if="error" class="ns-notice">{{ error }}</p>
    <p v-else-if="loading" class="ns-quiet">正在打开设定…</p>
    <div v-else class="ns-grid">
      <aside class="ns-pane">
        <h2>章节</h2>
        <p v-if="!chapters.length" class="ns-quiet">保存大纲后会出现空章节。</p>
        <RouterLink
          v-for="chapter in chapters"
          :key="chapter.id"
          class="ns-chapter"
          :class="{ current: chapter.id === lastChapterId }"
          :to="`/novel/${projectId}/write/${chapter.id}`"
        >
          <strong>{{ chapter.orderIndex + 1 }}. {{ chapter.title }}</strong>
          <small>{{ chapterStatus(chapter) }} · {{ chapter.charCount || 0 }} 字{{ chapter.status === 'accepted' && !chapter.summary ? ' · 摘要待补' : '' }}</small>
        </RouterLink>
      </aside>
      <section class="ns-pane">
        <p v-if="statusHint" class="ns-quiet">{{ statusHint }}</p>
        <OutlineEditor :model-value="beats" :saving="outlineSaving" @save="saveOutline">
          <template #actions>
            <button type="button" class="ns-ai" :disabled="Boolean(generating || applying)" @click="generateOutline">
              {{ generating === 'outline' ? '生成中…' : '生成大纲建议' }}
            </button>
          </template>
        </OutlineEditor>
        <p v-if="outlineHint" class="ns-quiet">{{ outlineHint }}</p>
        <SuggestionPanel
          title="大纲建议"
          :visible="Boolean(outlineSuggestion)"
          :busy="applying === 'outline'"
          apply-label="应用并保存大纲"
          @apply="applyOutlineSuggestion"
          @dismiss="outlineSuggestion = null"
        >
          <article v-for="(beat, index) in outlineSuggestion?.beats || []" :key="`${index}-${beat.title}`" class="ns-preview">
            <strong>{{ index + 1 }}. {{ beat.title }}</strong>
            <span v-if="beat.pov">视角：{{ beat.pov }}</span>
            <p>{{ beat.summary }}</p>
          </article>
        </SuggestionPanel>
      </section>
      <section class="ns-pane">
        <div class="ns-char-head">
          <h2>圣经</h2>
          <button type="button" class="ns-ai" :disabled="Boolean(generating || applying)" @click="generateBible">
            {{ generating === 'bible' ? '生成中…' : '生成圣经建议' }}
          </button>
        </div>
        <label class="ns-field">类型<input v-model="genre" @change="saveMeta" /></label>
        <label class="ns-field">一句话设定<textarea v-model="premise" rows="3" @change="saveMeta"></textarea></label>
        <PromptPicker :model-value="stylePromptId" @update:model-value="onStylePrompt" />
        <label class="ns-field">文风备注<textarea v-model="styleNotes" rows="4" @change="saveBible"></textarea></label>
        <label class="ns-field">世界观<textarea v-model="worldNotes" rows="5" @change="saveBible"></textarea></label>
        <SuggestionPanel
          title="圣经建议"
          :visible="Boolean(bibleSuggestion)"
          :busy="applying === 'bible'"
          apply-label="应用文风、世界观并追加人物"
          @apply="applyBibleSuggestion"
          @dismiss="bibleSuggestion = null"
        >
          <p><strong>文风</strong> {{ bibleSuggestion?.styleNotes }}</p>
          <p><strong>世界观</strong> {{ bibleSuggestion?.worldNotes }}</p>
          <p v-for="character in bibleSuggestion?.characters || []" :key="character.name">
            <strong>{{ character.name }}</strong>
            {{ character.role ? ` · ${character.role}` : '' }}
          </p>
        </SuggestionPanel>
        <div class="ns-char-head">
          <h2>人物卡</h2>
          <button type="button" @click="addCharacter">加人</button>
        </div>
        <CharacterCard
          v-for="character in characters"
          :key="character.id"
          :character="character"
          @save="(draft) => saveCharacter(character.id, draft)"
          @remove="removeCharacter(character.id)"
        />
      </section>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CharacterCard from '../components/CharacterCard.vue'
import OutlineEditor from '../components/OutlineEditor.vue'
import PromptPicker from '../components/PromptPicker.vue'
import SuggestionPanel from '../components/SuggestionPanel.vue'
import {
  createNovelCharacter,
  deleteNovelCharacter,
  deleteNovelJobs,
  deleteNovelProject,
  generateNovelBible,
  generateNovelOutline,
  getNovelBible,
  getNovelOutline,
  getNovelProject,
  getNovelStatus,
  listNovelChapters,
  novelExportMdUrl,
  novelExportZipUrl,
  patchNovelCharacter,
  patchNovelProject,
  putNovelBible,
  putNovelOutline,
} from '../api.js'

const route = useRoute()
const router = useRouter()
const projectId = computed(() => String(route.params.id || ''))
const loading = ref(true)
const error = ref('')
const outlineHint = ref('')
const outlineSaving = ref(false)
const title = ref('')
const genre = ref('')
const premise = ref('')
const styleNotes = ref('')
const worldNotes = ref('')
const stylePromptId = ref(null)
const lastChapterId = ref('')
const beats = ref([])
const chapters = ref([])
const characters = ref([])
const generating = ref('')
const applying = ref('')
const statusHint = ref('')
const bibleSuggestion = ref(null)
const outlineSuggestion = ref(null)
const exportMdUrl = computed(() => novelExportMdUrl(projectId.value))
const exportZipUrl = computed(() => novelExportZipUrl(projectId.value))

function chapterStatus(chapter) {
  return { empty: '空白', draft: '草稿', accepted: '已接受', generating: '生成中', failed: '失败' }[chapter.status] || chapter.status
}

async function reload() {
  loading.value = true
  error.value = ''
  try {
    const [projectResult, bibleResult, outlineResult, chapterResult] = await Promise.all([
      getNovelProject(projectId.value),
      getNovelBible(projectId.value),
      getNovelOutline(projectId.value),
      listNovelChapters(projectId.value),
    ])
    const project = projectResult.project
    title.value = project.title
    genre.value = project.genre || ''
    premise.value = project.premise || ''
    lastChapterId.value = project.lastChapterId || project.firstChapterId || ''
    styleNotes.value = bibleResult.styleNotes || ''
    worldNotes.value = bibleResult.worldNotes || ''
    stylePromptId.value = bibleResult.stylePromptId
    characters.value = bibleResult.characters || []
    beats.value = outlineResult.beats || []
    chapters.value = chapterResult.chapters || []
  } catch (err) {
    error.value = err.message || '无法打开这部小说'
  } finally {
    loading.value = false
  }
}

async function saveMeta() {
  try {
    await patchNovelProject(projectId.value, {
      title: title.value.trim(),
      genre: genre.value.trim() || null,
      premise: premise.value.trim() || null,
    })
  } catch (err) {
    error.value = err.message
  }
}

function onStylePrompt(value) {
  stylePromptId.value = value
  saveBible()
}

async function saveBible() {
  try {
    await putNovelBible(projectId.value, {
      styleNotes: styleNotes.value,
      worldNotes: worldNotes.value,
      stylePromptId: stylePromptId.value,
    })
  } catch (err) {
    error.value = err.message
  }
}

async function saveOutline(nextBeats) {
  outlineSaving.value = true
  outlineHint.value = ''
  try {
    const data = await putNovelOutline(projectId.value, { beats: nextBeats, archiveChapterIds: [] })
    beats.value = data.beats || []
    const chapterResult = await listNovelChapters(projectId.value)
    chapters.value = chapterResult.chapters || []
    outlineHint.value = '大纲已保存，空章节已就绪。'
  } catch (err) {
    if (err.status === 409) {
      const ok = window.confirm(`${err.message}\n如果确定丢掉对应节拍、保留正文，将归档该章。继续吗？`)
      if (ok) {
        try {
          const chapterResult = await listNovelChapters(projectId.value)
          const keptIds = new Set((nextBeats || []).map((beat) => beat.chapterId).filter(Boolean))
          const archiveChapterIds = (chapterResult.chapters || [])
            .filter((chapter) => !keptIds.has(chapter.id) && (chapter.charCount > 0 || chapter.status !== 'empty'))
            .map((chapter) => chapter.id)
          const data = await putNovelOutline(projectId.value, { beats: nextBeats, archiveChapterIds })
          beats.value = data.beats || []
          chapters.value = (await listNovelChapters(projectId.value)).chapters || []
          outlineHint.value = '已归档有正文的章节，节拍已解绑。'
        } catch (inner) {
          error.value = inner.message
        }
      } else {
        outlineHint.value = err.message
      }
    } else {
      error.value = err.message
    }
  } finally {
    outlineSaving.value = false
  }
}

async function addCharacter() {
  try {
    const data = await createNovelCharacter(projectId.value, { name: '未命名' })
    characters.value = [...characters.value, data.character]
  } catch (err) {
    error.value = err.message
  }
}

async function saveCharacter(id, draft) {
  try {
    const data = await patchNovelCharacter(projectId.value, id, draft)
    characters.value = characters.value.map((item) => (item.id === id ? data.character : item))
  } catch (err) {
    error.value = err.message
  }
}

async function removeCharacter(id) {
  if (!window.confirm('删除这个人物卡？')) return
  try {
    await deleteNovelCharacter(projectId.value, id)
    characters.value = characters.value.filter((item) => item.id !== id)
  } catch (err) {
    error.value = err.message
  }
}

async function clearJobs() {
  if (!window.confirm('清除已结束的生成日志？进行中的任务会保留。')) return
  try {
    const data = await deleteNovelJobs(projectId.value)
    statusHint.value = `已清除 ${data.deleted || 0} 条生成日志。`
  } catch (err) {
    error.value = err.message
  }
}

async function removeProject() {
  if (!window.confirm('删除这部小说及其章节文件？')) return
  try {
    await deleteNovelProject(projectId.value)
    await router.push('/novel')
  } catch (err) {
    error.value = err.message
  }
}

async function generateBible() {
  generating.value = 'bible'
  error.value = ''
  try {
    const data = await generateNovelBible(projectId.value)
    bibleSuggestion.value = data.suggestion || null
  } catch (err) {
    error.value = err.message
  } finally {
    generating.value = ''
  }
}

async function generateOutline() {
  generating.value = 'outline'
  error.value = ''
  try {
    const data = await generateNovelOutline(projectId.value)
    outlineSuggestion.value = data.suggestion || null
  } catch (err) {
    error.value = err.message
  } finally {
    generating.value = ''
  }
}

async function applyBibleSuggestion() {
  const suggestion = bibleSuggestion.value
  if (!suggestion) return
  if (characters.value.length) {
    const ok = window.confirm(
      `将替换文风和世界观，并追加 ${suggestion.characters?.length || 0} 张人物卡。现有人物卡不会删除。继续吗？`,
    )
    if (!ok) return
  }
  applying.value = 'bible'
  error.value = ''
  try {
    await putNovelBible(projectId.value, {
      styleNotes: suggestion.styleNotes,
      worldNotes: suggestion.worldNotes,
      stylePromptId: stylePromptId.value,
    })
    styleNotes.value = suggestion.styleNotes || ''
    worldNotes.value = suggestion.worldNotes || ''
    for (const character of suggestion.characters || []) {
      if (!character.name) continue
      await createNovelCharacter(projectId.value, {
        name: character.name,
        role: character.role || null,
        aliases: character.aliases || null,
        appearance: character.appearance || null,
        personality: character.personality || null,
        goals: character.goals || null,
        secrets: character.secrets || null,
      })
    }
    bibleSuggestion.value = null
    const bibleResult = await getNovelBible(projectId.value)
    styleNotes.value = bibleResult.styleNotes || ''
    worldNotes.value = bibleResult.worldNotes || ''
    characters.value = bibleResult.characters || []
  } catch (err) {
    error.value = err.message
  } finally {
    applying.value = ''
  }
}

async function applyOutlineSuggestion() {
  const suggestion = outlineSuggestion.value
  if (!suggestion?.beats?.length) return
  applying.value = 'outline'
  try {
    await saveOutline(suggestion.beats)
    outlineSuggestion.value = null
  } finally {
    applying.value = ''
  }
}

watch(projectId, reload)
onMounted(async () => {
  try {
    const status = await getNovelStatus()
    if (status.enabled === false) {
      statusHint.value = 'Novel Studio 已关闭，生成不可用。'
    } else if (!status.authenticated) {
      statusHint.value = status.message || '未配置 XAI_API_KEY，生成会失败。'
    }
  } catch {
    statusHint.value = ''
  }
  await reload()
})
</script>

<style scoped>
.ns-studio { width: 100%; }
.ns-top {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto auto auto;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;
}
.ns-top a { color: #9a3412; font-size: 13px; font-weight: 700; text-decoration: none; }
.ns-title {
  border: 0;
  background: transparent;
  font-size: 22px;
  font-weight: 800;
  color: #1c1917;
}
.ns-danger,
.ns-quiet-btn,
.ns-export {
  border: 0;
  background: transparent;
  color: #b45309;
  font-weight: 700;
  cursor: pointer;
  font-size: 13px;
  text-decoration: none;
}
.ns-quiet-btn { color: #78716c; }
.ns-notice {
  padding: 10px 12px;
  border-radius: 10px;
  background: #fff1f2;
  color: #9f1239;
}
.ns-quiet { color: #78716c; font-size: 13px; }
.ns-grid {
  display: grid;
  grid-template-columns: minmax(180px, 0.8fr) minmax(280px, 1.2fr) minmax(260px, 1fr);
  gap: 14px;
  align-items: start;
}
.ns-pane {
  display: grid;
  gap: 10px;
  padding: 16px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.82);
}
.ns-pane h2 { margin: 0; font-size: 15px; }
.ns-chapter {
  display: grid;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #fafaf9;
  text-decoration: none;
  color: inherit;
}
.ns-chapter.current { background: #ffedd5; }
.ns-chapter small { color: #78716c; font-size: 12px; }
.ns-field,
.ns-char-head {
  display: grid;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #78716c;
}
.ns-char-head {
  grid-template-columns: 1fr auto;
  align-items: center;
}
.ns-char-head button,
.ns-field input,
.ns-field textarea {
  border: 1px solid #e7e5e4;
  border-radius: 10px;
  padding: 8px 10px;
  font: inherit;
  background: #fff;
  color: #1c1917;
}
.ns-char-head button {
  background: #fff7ed;
  color: #9a3412;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.ns-ai {
  border: 0;
  border-radius: 8px;
  padding: 6px 10px;
  background: #9a3412 !important;
  color: #fff !important;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.ns-ai:disabled {
  opacity: 0.6;
  cursor: wait;
}
.ns-preview {
  display: grid;
  gap: 2px;
}
.ns-preview p {
  margin: 0;
  color: #57534e;
}
.ns-preview span {
  color: #78716c;
  font-size: 12px;
}
@media (max-width: 960px) {
  .ns-grid { grid-template-columns: 1fr; }
}
</style>
