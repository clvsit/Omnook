<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppHeader from '../components/AppHeader.vue'
import LibraryNav from '../components/LibraryNav.vue'
import BooklightDialog from '../components/BooklightDialog.vue'
import { studyRequest, sourceLink } from '../services/study'
import { renderMarkdown } from '../utils/markdown'
import { getBooks } from '../services/library'

defineProps({ theme: String })
defineEmits(['toggle-theme'])
const tab = ref('notes')
const query = ref(''), tag = ref(''), bookId = ref(''), page = ref(1)
const notes = ref([]), tags = ref([]), books = ref([]), total = ref(0)
const cards = ref([]), dueOnly = ref(true), revealed = ref({})
const error = ref(''), notice = ref(''), loading = ref(false), saving = ref(false)
const tagTarget = ref(null), tagText = ref(''), cardDraft = ref(null)
const pages = computed(() => Math.max(1, Math.ceil(total.value / 40)))
let version = 0, timer
async function load() {
  const current = ++version
  loading.value = true
  error.value = ''
  try {
    if (tab.value === 'notes') {
      const params = new URLSearchParams({ query: query.value, tag: tag.value, page: String(page.value) })
      if (bookId.value) params.set('book_id', bookId.value)
      const result = await studyRequest(`/notes?${params}`)
      if (current !== version) return
      notes.value = result.items
      tags.value = result.tags
      total.value = result.total
    } else {
      const result = await studyRequest(`/cards?due_only=${dueOnly.value}`)
      if (current !== version) return
      cards.value = result.items
      revealed.value = {}
    }
  } catch (cause) { if (current === version) error.value = cause.message }
  finally { if (current === version) loading.value = false }
}
function editTags(item) { error.value = ''; tagTarget.value = item; tagText.value = item.tags.join('，') }
async function saveTags() {
  saving.value = true
  error.value = ''
  try {
    await studyRequest(`/notes/${tagTarget.value.id}/tags?kind=${tagTarget.value.type}`, 'PUT', { tags: tagText.value.split(/[,，]/).map(x => x.trim()).filter(Boolean) })
    tagTarget.value = null
    await load()
  } catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
function createCard(item) {
  error.value = ''
  cardDraft.value = { source: item.type, source_id: item.id, question: item.title && item.title !== '摘录' ? item.title : `《${item.book_title}》中这段材料的核心观点是什么？`, answer: [item.excerpt, item.content].filter(Boolean).join('\n\n').slice(0, 12000) }
}
async function saveCard() {
  saving.value = true
  error.value = ''
  try {
    const draft = cardDraft.value
    await studyRequest(draft.id ? `/cards/${draft.id}` : '/cards', draft.id ? 'PATCH' : 'POST', draft)
    cardDraft.value = null
    notice.value = '复习卡片已保存；同一摘录只创建一张卡片。'
    if (tab.value === 'cards') await load()
  } catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
async function grade(card, value) {
  saving.value = true
  try {
    await studyRequest(`/cards/${card.id}/grade`, 'POST', { grade: value, revision: card.revision })
    cards.value = cards.value.filter(item => item.id !== card.id)
    notice.value = '已记录，下次到期会出现在待复习列表。'
  } catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
async function remove(card) {
  if (!window.confirm('删除这张复习卡片？原笔记和摘录会保留。')) return
  saving.value = true
  try { await studyRequest(`/cards/${card.id}`, 'DELETE'); cards.value = cards.value.filter(item => item.id !== card.id) }
  catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
watch([query, tag, bookId], () => { page.value = 1; clearTimeout(timer); timer = setTimeout(load, 250) })
watch([tab, page, dueOnly], load)
onMounted(async () => {
  load()
  try { books.value = (await getBooks()).items } catch (cause) { error.value = cause.message }
})
onBeforeUnmount(() => { version++; clearTimeout(timer) })
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <AppHeader :theme="theme" :show-upload="false" @toggle-theme="$emit('toggle-theme')" />
    <LibraryNav />
    <main class="mx-auto max-w-5xl px-4 py-8">
      <h1 class="font-serif text-3xl font-semibold">笔记与复习</h1>
      <p class="mt-2 text-sm text-base-content/60">把不同材料里的观点放在一起，也把值得记住的内容留下来。</p>
      <div class="my-6 flex gap-2"><button class="btn rounded-full" :class="tab === 'notes' ? 'btn-primary' : 'btn-ghost'" @click="tab = 'notes'">全部笔记与摘录</button><button class="btn rounded-full" :class="tab === 'cards' ? 'btn-primary' : 'btn-ghost'" @click="tab = 'cards'">复习卡片</button></div>
      <p v-if="error && !tagTarget && !cardDraft" role="alert" class="mb-4 text-error">{{ error }} <button class="btn btn-xs" @click="load">重试</button></p>
      <p v-if="notice" role="status" class="mb-4 text-sm text-primary">{{ notice }}</p>
      <div v-if="tab === 'notes'" class="mb-6 flex flex-wrap gap-3">
        <input v-model="query" type="search" class="input flex-1" aria-label="搜索笔记" placeholder="搜索笔记、摘录或书名" />
        <select v-model="tag" class="select w-auto" aria-label="按标签筛选"><option value="">全部标签</option><option v-for="label in tags" :key="label">{{ label }}</option></select>
        <select v-model="bookId" class="select max-w-60" aria-label="按来源筛选"><option value="">全部来源</option><option v-for="book in books" :key="book.id" :value="book.id">{{ book.title }}</option></select>
      </div>
      <label v-else class="mb-6 flex items-center gap-3 text-sm"><input v-model="dueOnly" type="checkbox" class="checkbox checkbox-sm" />只看已到复习时间的卡片</label>
      <p v-if="loading" role="status" class="py-4 text-sm text-base-content/60">正在加载…</p>
      <section v-if="tab === 'notes'" class="grid gap-4">
        <article v-for="item in notes" :key="`${item.type}:${item.id}`" class="rounded-2xl border border-base-300 p-5">
          <div class="flex flex-wrap gap-2 text-xs text-base-content/60"><span>{{ item.book_title }}</span><span v-if="item.chapter_title">· {{ item.chapter_title }}</span><span v-for="label in item.tags" :key="label" class="badge badge-sm">{{ label }}</span></div>
          <h2 v-if="item.title" class="mt-3 font-serif text-xl">{{ item.title }}</h2>
          <blockquote v-if="item.excerpt" class="mt-3 max-h-48 overflow-y-auto whitespace-pre-wrap border-l-2 border-primary/40 pl-4 text-sm leading-7 text-base-content/70">{{ item.excerpt }}</blockquote>
          <div v-if="item.content" class="markdown-body mt-4 max-h-72 overflow-y-auto text-sm" v-html="renderMarkdown(item.content)"></div>
          <div class="mt-4 flex flex-wrap gap-2"><RouterLink :to="sourceLink(item)" class="btn btn-ghost btn-sm">{{ item.chapter_id ? '回到原文' : '查看来源 · 待重新定位' }}</RouterLink><button class="btn btn-ghost btn-sm" @click="editTags(item)">编辑标签</button><button class="btn btn-outline btn-sm" @click="createCard(item)">制作复习卡片</button></div>
        </article>
        <p v-if="!loading && !notes.length" class="rounded-2xl bg-base-200 p-10 text-center text-base-content/60">没有匹配的笔记或摘录。阅读时选中文字即可添加。</p>
        <div v-if="pages > 1" class="flex items-center justify-center gap-4"><button class="btn btn-sm" :disabled="page <= 1 || loading" @click="page--">上一页</button><span>{{ page }} / {{ pages }}</span><button class="btn btn-sm" :disabled="page >= pages || loading" @click="page++">下一页</button></div>
      </section>
      <section v-else class="grid gap-4">
        <article v-for="card in cards" :key="card.id" class="rounded-2xl border border-base-300 p-6">
          <p class="text-xs text-base-content/60">{{ card.book_title }} · 下次复习 {{ new Date(card.due_at).toLocaleString() }} · 间隔 {{ card.interval_days }} 天</p>
          <h2 class="mt-4 whitespace-pre-wrap font-serif text-xl">{{ card.question }}</h2>
          <button v-if="!revealed[card.id]" class="btn mt-5" @click="revealed[card.id] = true">显示答案</button>
          <template v-else><div class="mt-5 whitespace-pre-wrap rounded-xl bg-base-200 p-4 text-sm leading-7">{{ card.answer }}</div><div class="mt-5 flex flex-wrap gap-2"><button v-for="(label, value) in { again: '没记住 · 10 分钟后', hard: '有些困难', good: '记住了', easy: '很熟悉' }" :key="value" class="btn btn-sm" :disabled="saving" @click="grade(card, value)">{{ label }}</button></div></template>
          <div class="mt-4 flex gap-2"><RouterLink :to="sourceLink(card)" class="btn btn-ghost btn-xs">查看出处</RouterLink><button class="btn btn-ghost btn-xs" :disabled="saving" @click="cardDraft = { ...card }">修改</button><button class="btn btn-ghost btn-xs text-error" :disabled="saving" @click="remove(card)">删除</button></div>
        </article>
        <p v-if="!loading && !cards.length" class="rounded-2xl bg-base-200 p-10 text-center text-base-content/60">{{ dueOnly ? '当前没有到期卡片。' : '还没有复习卡片，可以从笔记或摘录创建。' }}</p>
      </section>
    </main>
    <BooklightDialog :open="Boolean(tagTarget)" :dismissible="!saving" @dismiss="tagTarget = null" aria-label="编辑笔记标签"><div class="modal-box"><h2 class="text-xl">主题标签</h2><label class="mt-4 grid gap-2 text-sm">用逗号分隔，最多 12 个<input v-model="tagText" class="input w-full" placeholder="政治制度，财政，秦汉" /></label><p v-if="error" role="alert" class="mt-3 text-error">{{ error }}</p><div class="modal-action"><button class="btn" :disabled="saving" @click="tagTarget = null">取消</button><button class="btn btn-primary" :disabled="saving" @click="saveTags">保存</button></div></div></BooklightDialog>
    <BooklightDialog :open="Boolean(cardDraft)" :dismissible="!saving" @dismiss="cardDraft = null" aria-label="编辑复习卡片"><div v-if="cardDraft" class="modal-box"><h2 class="text-xl">复习卡片</h2><label class="mt-4 grid gap-2 text-sm">问题<textarea v-model="cardDraft.question" class="textarea w-full" maxlength="2000"></textarea></label><label class="mt-4 grid gap-2 text-sm">答案<textarea v-model="cardDraft.answer" class="textarea min-h-48 w-full" maxlength="12000"></textarea></label><p v-if="error" role="alert" class="mt-3 text-error">{{ error }}</p><div class="modal-action"><button class="btn" :disabled="saving" @click="cardDraft = null">取消</button><button class="btn btn-primary" :disabled="saving || !cardDraft.question.trim() || !cardDraft.answer.trim()" @click="saveCard">保存卡片</button></div></div></BooklightDialog>
  </div>
</template>
