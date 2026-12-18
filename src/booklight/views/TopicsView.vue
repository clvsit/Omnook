<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppHeader from '../components/AppHeader.vue'
import LibraryNav from '../components/LibraryNav.vue'
import { getBooks, getShelves, createShelf, batchBooks } from '../services/library'
import { sourceLink, topicRequest } from '../services/study'
import { renderMarkdown } from '../utils/markdown'

defineProps({ theme: String })
defineEmits(['toggle-theme'])
const shelves = ref([]), shelfId = ref(''), members = ref([]), allBooks = ref([]), selected = ref([])
const name = ref(''), addId = ref(''), question = ref(''), answers = ref([])
const error = ref(''), loading = ref(false), asking = ref(false), saving = ref(false)
const availableBooks = computed(() => allBooks.value.filter(book => !members.value.some(item => item.id === book.id)))
let version = 0, controller
async function loadTopic() {
  const current = ++version
  controller?.abort()
  asking.value = false
  error.value = ''
  members.value = []; answers.value = []; selected.value = []
  if (!shelfId.value) { loading.value = false; return }
  loading.value = true
  try {
    const [books, history] = await Promise.all([getBooks({ shelf_id: shelfId.value }), topicRequest(`/${shelfId.value}/answers`)])
    if (current !== version) return
    members.value = books.items
    selected.value = books.items.filter(item => item.status === 'ready').slice(0, 8).map(item => item.id)
    answers.value = history.items
  } catch (cause) { if (current === version) error.value = cause.message }
  finally { if (current === version) loading.value = false }
}
async function newTopic() {
  if (!name.value.trim() || saving.value) return
  saving.value = true
  try {
    const topic = await createShelf({ name: name.value.trim() })
    shelves.value = await getShelves()
    shelfId.value = topic.id
    name.value = ''
  } catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
async function addBook() {
  saving.value = true
  try {
    await batchBooks({ action: 'add_to_shelf', shelf_id: shelfId.value, book_ids: [addId.value] })
    addId.value = ''
    await loadTopic()
  } catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
async function remove(book) {
  saving.value = true
  try { await topicRequest(`/${shelfId.value}/books/${book.id}`, 'DELETE'); await loadTopic() }
  catch (cause) { error.value = cause.message }
  finally { saving.value = false }
}
async function ask() {
  if (!question.value.trim() || !selected.value.length || selected.value.length > 8 || asking.value) return
  const current = version
  controller = new AbortController()
  asking.value = true; error.value = ''
  try {
    const answer = await topicRequest(`/${shelfId.value}/ask`, 'POST', { question: question.value, book_ids: selected.value }, { signal: controller.signal, timeout: 150000 })
    if (current !== version) return
    answers.value.unshift(answer)
    question.value = ''
  } catch (cause) { if (current === version) error.value = cause.message }
  finally { if (current === version) asking.value = false }
}
watch(shelfId, loadTopic)
onMounted(async () => {
  try {
    const [topics, books] = await Promise.all([getShelves(), getBooks({ status: 'ready' })])
    shelves.value = topics; allBooks.value = books.items
    shelfId.value = topics[0]?.id || ''
  } catch (cause) { error.value = cause.message }
})
onBeforeUnmount(() => { version++; controller?.abort() })
</script>

<template>
  <div class="min-h-screen bg-base-100">
    <AppHeader :theme="theme" :show-upload="false" @toggle-theme="$emit('toggle-theme')" /><LibraryNav />
    <main class="mx-auto max-w-6xl px-4 py-8">
      <h1 class="font-serif text-3xl font-semibold">专题阅读</h1>
      <p class="mt-2 text-sm leading-6 text-base-content/60">每个书架都可以作为一个专题，将书籍和文章放在一起，带着问题比较观点。</p>
      <div class="mt-6 flex flex-wrap gap-3"><select v-model="shelfId" class="select max-w-sm" aria-label="选择专题" :disabled="saving"><option value="">选择专题书架</option><option v-for="shelf in shelves" :key="shelf.id" :value="shelf.id">{{ shelf.name }}</option></select><form class="flex min-w-0 gap-2" @submit.prevent="newTopic"><input v-model="name" class="input min-w-0" maxlength="120" aria-label="新专题名称" placeholder="例如：秦汉制度" /><button class="btn" :disabled="saving || !name.trim()">新建专题</button></form></div>
      <p v-if="error" role="alert" class="mt-4 text-error">{{ error }}</p>
      <p v-if="loading" role="status" class="mt-4">正在加载专题…</p>
      <div v-if="shelfId" class="mt-8 grid gap-6 lg:grid-cols-[300px_1fr]">
        <aside class="rounded-2xl border border-base-300 p-5">
          <h2 class="font-serif text-xl">专题材料</h2>
          <p class="mt-2 text-xs leading-6 text-base-content/60">勾选本次问答的材料，最多 8 项。检索范围包括所选材料的全文。</p>
          <div v-for="book in members" :key="book.id" class="mt-4 flex items-start gap-2"><input v-model="selected" type="checkbox" class="checkbox checkbox-sm mt-1" :value="book.id" :disabled="asking || loading || book.status !== 'ready'" :aria-label="`选择${book.title}`" /><RouterLink :to="{ name: 'book', params: { id: book.id } }" class="flex-1 text-sm leading-6 hover:text-primary">{{ book.title }}</RouterLink><button class="btn btn-ghost btn-xs" :disabled="saving || asking" @click="remove(book)">移出</button></div>
          <p v-if="!members.length && !loading" class="mt-5 text-sm text-base-content/60">先添加一些材料。</p>
          <form class="mt-6 grid gap-2 border-t border-base-300 pt-4" @submit.prevent="addBook"><select v-model="addId" class="select w-full" aria-label="添加材料"><option value="">选择书籍或文章</option><option v-for="book in availableBooks" :key="book.id" :value="book.id">{{ book.title }}</option></select><button class="btn btn-sm" :disabled="!addId || saving || asking">加入专题</button></form>
        </aside>
        <section>
          <form class="rounded-2xl bg-base-200 p-5" @submit.prevent="ask"><label class="grid gap-3 text-sm">想比较或探究什么？<textarea v-model="question" class="textarea min-h-28 w-full bg-base-100" maxlength="4000" placeholder="这些材料如何解释制度变迁？哪些观点一致，哪些存在分歧？" :disabled="asking"></textarea></label><div class="mt-3 flex items-center justify-between gap-3"><span class="text-xs text-base-content/60">已选 {{ selected.length }} 项 · 回答会保存到专题</span><button class="btn btn-primary" :disabled="asking || loading || !selected.length || selected.length > 8 || question.trim().length < 2">{{ asking ? '正在检索并回答…' : '跨材料提问' }}</button></div></form>
          <article v-for="item in answers" :key="item.id" class="mt-6 rounded-2xl border border-base-300 p-5">
            <h2 class="font-serif text-xl">{{ item.question }}</h2>
            <div class="mt-3 flex flex-wrap gap-2"><span v-for="book in item.covered_books" :key="book.id" class="badge badge-outline h-auto py-1 text-xs">{{ book.title }} · {{ book.matched ? '检索到相关节选' : '未检索到相关节选' }}</span></div>
            <div class="markdown-body mt-5 text-sm" v-html="renderMarkdown(item.answer)"></div>
            <h3 class="mt-5 text-sm font-semibold">原文依据</h3>
            <div v-for="(cite, index) in item.citations" :key="index" class="mt-3 rounded-xl bg-base-200 p-3 text-sm leading-6"><p class="mb-1 text-xs text-base-content/60">{{ cite.book_title }} · {{ cite.chapter_title }}</p><RouterLink v-if="cite.available" :to="sourceLink(cite)" class="hover:text-primary">“{{ cite.quote }}” →</RouterLink><p v-else>“{{ cite.quote }}” <span class="text-xs text-base-content/60">（来源已变化）</span></p></div>
            <p v-if="!item.citations.length" class="mt-2 text-xs text-base-content/60">本次回答没有通过校验的原文引用，请回到材料核对。</p>
          </article>
        </section>
      </div>
    </main>
  </div>
</template>
