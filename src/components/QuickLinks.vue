<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowUpRight, Plus, Search, X } from '@lucide/vue'
import { newLinkId, normalizeLinkUrl } from '../utils/quickLinks.js'
import { useLinks } from '../composables/useLinks.js'
import { confirmDialog } from '../composables/appDialog.js'

const FOLDER_COLORS = ['#4f46e5', '#0369a1', '#0f766e', '#9333a5', '#b45309', '#be385d']
const notice = ref('')
const { folders, bookmarks, flush, visit } = useLinks()
const saving = ref(false)
const categories = computed(() => [
  { id: '', title: '未分类', description: '未放入目录的常用链接', color: '#686d7c' },
  ...folders.value.map((folder, index) => ({ id: folder.id, title: folder.name, description: '', color: FOLDER_COLORS[index % FOLDER_COLORS.length] })),
])
const linkGroups = computed(() => categories.value.map(group => ({ ...group,
  links: bookmarks.value.filter(bookmark => bookmark.favorite && (folders.value.some(folder => folder.id === bookmark.folderId) ? bookmark.folderId : '') === group.id)
    .filter(bookmark => { try { normalizeLinkUrl(bookmark.url); return true } catch { return false } })
    .map(bookmark => [bookmark.title, bookmark.url, bookmark.description || '', bookmark.id]),
})))
const editor = ref(null)
const editMode = ref(false)
function toggleEditMode() {
  editMode.value = !editMode.value
  if (!editMode.value) {
    editor.value = null
    formError.value = ''
  }
}
const formError = ref('')
const nameInput = ref(null)
async function openEditor(groupId = category.value === 'all' ? '' : category.value, link = null) {
  if (link && !editMode.value) return
  editor.value = { groupId, originalUrl: link?.[1] ?? null, originalId: link?.[3] ?? null, name: link?.[0] ?? '', url: link?.[1] ?? '', description: link?.[2] ?? '' }
  formError.value = ''
  await nextTick()
  nameInput.value?.focus()
}
async function saveLink() {
  const draft = editor.value
  if (saving.value || !draft || (draft.originalUrl && !editMode.value)) return
  try {
    if (!draft.name.trim()) throw new Error('请填写网站名称。')
    let url
    try { url = normalizeLinkUrl(draft.url) } catch { throw new Error('请输入完整的 HTTP 或 HTTPS 网站地址，例如 https://example.com/。') }
    if (bookmarks.value.some(bookmark => {
      try { return normalizeLinkUrl(bookmark.url) === url && bookmark.id !== draft.originalId } catch { return false }
    })) throw new Error('该地址已在收藏库中，请在“全部收藏”中将其设为常用。')
    if (!categories.value.some(group => group.id === draft.groupId)) throw new Error('请选择有效分类。')
    const now = new Date().toISOString()
    const fields = { title: draft.name.trim(), url, description: draft.description.trim(), folderId: draft.groupId || null, favorite: true, updatedAt: now }
    saving.value = true
    if (draft.originalId) {
      const bookmark = bookmarks.value.find(bookmark => bookmark.id === draft.originalId)
      if (!bookmark) throw new Error('该链接已删除，请刷新后重试。')
      Object.assign(bookmark, fields)
    } else {
      draft.originalId = newLinkId()
      bookmarks.value.push({ id: draft.originalId, createdAt: now, tag: '无', ...fields })
    }
    await flush()
    {
      category.value = draft.groupId
      query.value = ''
      editor.value = null
      notice.value = draft.originalUrl ? '链接已修改。' : '链接已添加。'
    }
  } catch (error) { formError.value = error.message }
  finally { saving.value = false }
}
async function deleteLink(id, name) {
  if (!editMode.value || saving.value) return
  const accepted = await confirmDialog({
    title: '删除链接',
    message: `确定从链接库删除“${name}”吗？全部收藏中也会删除。`,
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  saving.value = true
  try {
    bookmarks.value = bookmarks.value.filter(bookmark => bookmark.id !== id)
    await flush()
    if (editor.value?.originalId === id) editor.value = null
    notice.value = '链接已删除。'
  } catch (error) { notice.value = error.message }
  finally { saving.value = false }
}
function removeFavorite(id) {
  const bookmark = bookmarks.value.find(item => item.id === id)
  if (bookmark) { bookmark.favorite = false; bookmark.updatedAt = new Date().toISOString() }
  flush().catch(() => {})
  if (editor.value?.originalId === id) editor.value = null
}

const query = ref('')
const category = ref('all')
const total = computed(() => linkGroups.value.reduce((sum, group) => sum + group.links.length, 0))
const groups = computed(() => {
  const term = query.value.trim().toLocaleLowerCase()
  return linkGroups.value
    .filter(group => category.value === 'all' || group.id === category.value)
    .map(group => ({ ...group, links: group.links.filter(link =>
      [group.title, ...link].join(' ').toLocaleLowerCase().includes(term),
    ) }))
    .filter(group => group.links.length)
})
const resultCount = computed(() => groups.value.reduce((sum, group) => sum + group.links.length, 0))
function reset() { query.value = ''; category.value = 'all' }
function hostname(url) { return new URL(url).hostname }
const results = ref(null)
watch([query, category], () => {
  if (results.value) results.value.scrollTop = 0
}, { flush: 'post' })
</script>

<template>
  <section class="quick-links">
    <header class="ql-head">
      <div class="ql-title">
        <h1>快速访问<span>{{ resultCount }}</span></h1>
      </div>
      <div class="ql-actions">
        <button type="button" class="ql-ghost" :aria-pressed="editMode" @click="toggleEditMode">{{ editMode ? '完成编辑' : '编辑' }}</button>
        <button type="button" class="ql-primary" @click="openEditor()"><Plus :size="16" />添加链接</button>
      </div>
    </header>

    <p v-if="notice" class="ql-notice" role="status">{{ notice }}</p>
    <form v-if="editor" class="ql-editor" aria-label="链接编辑表单" @submit.prevent="saveLink" @keydown.esc="editor = null">
      <h2>{{ editor.originalUrl ? '修改链接' : '添加链接' }}</h2>
      <div class="ql-fields">
        <label>网站名称 <input ref="nameInput" v-model="editor.name" required maxlength="80" placeholder="例如：DeepSeek" /></label>
        <label>网站地址 <input v-model="editor.url" type="url" required maxlength="2048" placeholder="https://example.com/" /></label>
        <label>分类 <select v-model="editor.groupId"><option v-for="group in linkGroups" :key="group.id" :value="group.id">{{ group.title }}</option></select></label>
        <label>用途说明（可选）<input v-model="editor.description" maxlength="200" placeholder="用一句话描述这个网站" /></label>
      </div>
      <p v-if="formError" role="alert" class="ql-error">{{ formError }}</p>
      <div class="ql-editor-actions">
        <button type="submit" class="ql-primary" :disabled="saving">{{ saving ? '保存中…' : '保存链接' }}</button>
        <button type="button" class="ql-ghost" @click="editor = null">取消</button>
        <small>与全部收藏共用同一链接库</small>
      </div>
    </form>

    <div class="ql-panel">
      <div class="ql-toolbar">
        <label class="ql-search">
          <Search :size="18" aria-hidden="true" />
          <input v-model="query" type="search" aria-label="搜索快速链接" placeholder="搜索网站、域名或用途" />
          <button v-if="query" type="button" aria-label="清空搜索" @click="query = ''"><X :size="16" /></button>
        </label>
        <div class="ql-filters" role="group" aria-label="链接分类">
          <button type="button" :aria-pressed="category === 'all'" @click="category = 'all'">全部 <span>{{ total }}</span></button>
          <button v-for="group in linkGroups.filter(group => group.links.length || category === group.id)" :key="group.id" type="button" :aria-pressed="category === group.id" @click="category = group.id">{{ group.title }} <span>{{ group.links.length }}</span></button>
        </div>
      </div>

      <div ref="results" class="ql-results" role="region" aria-label="快速链接列表" tabindex="0">
        <section v-for="group in groups" :key="group.id" class="ql-group" :style="{ '--ql-color': group.color }" :aria-labelledby="`ql-${group.id}`">
          <header class="ql-heading">
            <h2 :id="`ql-${group.id}`">{{ group.title }}</h2>
            <span>{{ group.links.length }}</span>
            <p v-if="group.description">{{ group.description }}</p>
          </header>
          <div class="ql-grid">
            <article v-for="[name, url, description, id] in group.links" :key="id" class="ql-item" :class="{ 'ql-item--editing': editMode }">
              <a :href="url" target="_blank" rel="noopener noreferrer" class="ql-card" :aria-label="`${name}：${description}（新标签页打开）`"
                @click="visit(id)" @auxclick.middle="visit(id)">
                <span class="ql-mark" aria-hidden="true">{{ name.slice(0, 1).toUpperCase() }}</span>
                <div class="ql-copy">
                  <h3>{{ name }}</h3>
                  <p v-if="description">{{ description }}</p>
                  <small>{{ hostname(url) }}</small>
                </div>
                <ArrowUpRight :size="16" class="ql-arrow" aria-hidden="true" />
              </a>
              <div v-if="editMode" class="ql-card-actions">
                <button type="button" :disabled="saving" :aria-label="`修改 ${name}`" @click="openEditor(group.id, [name, url, description, id])">修改</button>
                <button type="button" :disabled="saving" :aria-label="`取消常用 ${name}`" @click="removeFavorite(id)">取消常用</button>
                <button type="button" :disabled="saving" class="ql-delete" :aria-label="`删除 ${name}`" @click="deleteLink(id, name)">删除</button>
              </div>
            </article>
          </div>
        </section>
        <div v-if="!groups.length" class="ql-empty">
          <Search :size="28" />
          <h2>{{ total ? '没有找到匹配的链接' : '还没有常用链接' }}</h2>
          <p>{{ total ? '试试网站名称、域名或用途关键词。' : '在全部收藏中点击星标，或添加一个新链接。' }}</p>
          <div class="ql-empty-actions">
            <button type="button" @click="reset">重置筛选</button>
            <RouterLink to="/links/all">前往全部收藏</RouterLink>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.quick-links { display: flex; flex-direction: column; height: 100%; overflow-y: auto; padding: 0 24px 24px; color: var(--ink); }
.quick-links > * { flex: none; }
.ql-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; padding: 22px 0; }
.ql-title h1 { display: flex; align-items: center; gap: 10px; font-size: 28px; font-weight: 750; }
.ql-title span { padding: 2px 8px; border-radius: 6px; background: #eaeaf3; color: #5d6273; font-size: 13px; font-weight: 600; }
.ql-panel { flex: 1; min-height: 300px; display: flex; flex-direction: column; background: white; border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 6px 22px #17193206; }
.ql-results { flex: 1; min-height: 0; padding: 20px 24px 0; overflow-y: auto; scrollbar-width: thin; scrollbar-color: #c7cad8 transparent; }
.ql-results:focus-visible { outline: 2px solid #8178ed; outline-offset: -3px; }
.ql-actions { display: flex; align-items: center; gap: 8px; }
.ql-ghost, .ql-primary { display: inline-flex; align-items: center; gap: 6px; height: 42px; padding: 0 16px; font-weight: 600; border-radius: 7px; font-size: 14px; }
.ql-ghost { border: 1px solid var(--line); background: transparent; color: #5d6273; }
.ql-ghost:hover, .ql-ghost[aria-pressed='true'] { background: #efedfc; border-color: #c4bffa; color: #4338ca; }
.ql-primary { border: 1px solid #4f46e5; background: #4f46e5; color: #fff; }
.ql-primary:hover { background: #4338ca; }
.ql-primary:disabled, .ql-ghost:disabled, .ql-card-actions button:disabled { opacity: .45; }
.ql-notice { margin-bottom: 16px; padding: 10px 14px; border-radius: 8px; background: #efedfc; color: #4f46e5; font-size: 14px; }
.ql-editor { margin-bottom: 20px; padding: 18px; border: 1px solid var(--line); border-radius: 10px; background: #fff; }
.ql-editor h2 { margin-bottom: 14px; font-size: 16px; font-weight: 650; }
.ql-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 12px; }
.ql-fields label { display: grid; gap: 6px; color: #686d7c; font-size: 13px; }
.ql-fields input, .ql-fields select, .ql-search { border: 1px solid var(--line); background: #fff; color: var(--ink); }
.ql-fields input, .ql-fields select { width: 100%; padding: 9px 11px; border-radius: 7px; outline: none; }
.ql-fields input:focus, .ql-fields select:focus, .ql-search:focus-within { border-color: #8178ed; box-shadow: 0 0 0 3px #4f46e514; }
.ql-editor-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
.ql-editor-actions small { color: #686d7c; font-size: 12px; }
.ql-error { margin-top: 12px; color: #a54435; font-size: 14px; }
.ql-toolbar { display: grid; gap: 12px; padding: 18px 24px 14px; border-bottom: 1px solid var(--line); }
.ql-search { display: flex; align-items: center; gap: 10px; background: #f7f8fa; height: 44px; padding: 0 12px; border-radius: 8px; color: #686d7c; }
.ql-search input { width: 100%; min-width: 0; background: transparent; outline: none; color: var(--ink); font-size: 14px; }
.ql-filters { display: flex; flex-wrap: wrap; max-height: 100px; overflow-y: auto; scrollbar-width: thin; gap: 6px; }
.ql-filters button { overflow-wrap: anywhere; outline-offset: -2px; padding: 7px 12px; border-radius: 6px; color: #5d6273; font-size: 14px; }
.ql-filters button:hover { background: #f7f8fc; }
.ql-filters button[aria-pressed='true'] { background: #efedfc; color: #4338ca; font-weight: 600; }
.ql-filters span { margin-left: 6px; opacity: .72; font-size: 12px; }
.ql-group { margin-bottom: 28px; }
.ql-heading { display: flex; align-items: baseline; flex-wrap: wrap; overflow-wrap: anywhere; gap: 10px; margin-bottom: 12px; }
.ql-heading h2 { font-size: 16px; font-weight: 650; }
.ql-heading > span { color: #686d7c; font-size: 12px; }
.ql-heading p { color: #686d7c; font-size: 12px; }
.ql-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 10px; }
.ql-item { display: flex; flex-direction: column; min-width: 0; }
.ql-item .ql-card { flex: 1; }
.ql-item--editing .ql-card { border-bottom-left-radius: 0; border-bottom-right-radius: 0; }
.ql-card { display: flex; align-items: flex-start; gap: 12px; min-height: 92px; padding: 14px; border: 1px solid var(--line); border-radius: 8px; background: #fff; text-decoration: none; transition: border-color .15s, background .15s; }
.ql-card:hover { border-color: #b8b4f8; background: #f8f8ff; }
.ql-card:focus-visible, button:focus-visible, a:focus-visible { outline: 2px solid #8178ed; outline-offset: 3px; }
.ql-mark { display: grid; place-items: center; flex-shrink: 0; width: 36px; height: 36px; border-radius: 8px; color: var(--ql-color); background: color-mix(in srgb, var(--ql-color) 12%, #fff); font-size: 16px; font-weight: 700; }
.ql-copy { flex: 1; min-width: 0; }
.ql-copy h3 { color: var(--ink); font-size: 15px; font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ql-copy p { display: -webkit-box; margin-top: 4px; overflow: hidden; -webkit-line-clamp: 2; -webkit-box-orient: vertical; color: #686d7c; font-size: 13px; line-height: 1.45; }
.ql-copy small { display: block; margin-top: 6px; overflow: hidden; color: #686d7c; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.ql-arrow { flex-shrink: 0; margin-top: 2px; color: #999eb0; }
.ql-card:hover .ql-arrow { color: #4f46e5; }
.ql-card-actions { display: flex; justify-content: flex-end; gap: 4px; padding: 6px 8px; border: 1px solid var(--line); border-top: 0; border-radius: 0 0 8px 8px; background: #f7f8fc; }
.ql-card-actions button { padding: 4px 8px; border-radius: 5px; color: #4f46e5; font-size: 12px; }
.ql-card-actions button:hover { background: #efedfc; }
.ql-card-actions .ql-delete { color: #a54435; }
.ql-empty { display: grid; justify-items: center; gap: 10px; padding: 72px 20px; text-align: center; color: #686d7c; }
.ql-empty h2 { color: var(--ink); font-size: 18px; font-weight: 650; }
.ql-empty p { font-size: 14px; }
.ql-empty-actions { display: flex; gap: 8px; margin-top: 6px; }
.ql-empty button, .ql-empty a { padding: 7px 12px; border: 1px solid var(--line); border-radius: 6px; color: #4f46e5; font-size: 13px; text-decoration: none; }
.ql-empty button:hover, .ql-empty a:hover { background: #efedfc; }
@media (max-width: 720px) {
  .quick-links { padding: 0 12px 12px; }
  .ql-head { padding: 14px 0; }
  .ql-title h1 { font-size: 22px; }
  .ql-toolbar { padding: 12px; }
  .ql-results { padding: 14px 12px 0; }
  .ql-ghost, .ql-primary { padding-inline: 10px; }
  .ql-filters { flex-wrap: nowrap; overflow-x: auto; }
  .ql-filters button { flex-shrink: 0; white-space: nowrap; }
}
</style>
