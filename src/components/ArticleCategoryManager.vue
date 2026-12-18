<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const props = defineProps({ categories: { type: Array, required: true }, articles: { type: Array, required: true } })
const emit = defineEmits(['updated', 'browse', 'close'])
const name = ref('')
const editingId = ref('')
const deletingId = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const nameInput = ref(null)
const heading = ref(null)
onMounted(() => heading.value?.focus())
const counts = computed(() => {
  const result = { '': 0 }
  for (const article of props.articles) {
    const id = article.categoryId || ''
    result[id] = (result[id] || 0) + 1
  }
  return result
})

async function edit(category) {
  editingId.value = category.id
  name.value = category.name
  deletingId.value = ''
  error.value = ''
  await nextTick()
  nameInput.value?.focus()
  nameInput.value?.select()
}
function reset() {
  editingId.value = ''
  name.value = ''
  error.value = ''
}
async function save() {
  if (busy.value) return
  const label = name.value.trim().replace(/\s+/g, ' ')
  if (!label) { error.value = '请填写类目名称'; return }
  if ([...label].length > 40) { error.value = '类目名称最多 40 个字符'; return }
  if (props.categories.some(item => item.id !== editingId.value && item.name === label)) {
    error.value = '已有同名类目，请换一个名称'; return
  }
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const data = await mediaJson(`/api/articles/library/categories${editingId.value ? '/' + encodeURIComponent(editingId.value) : ''}`, {
      method: editingId.value ? 'PATCH' : 'POST', body: { name: label }
    })
    if (!data.success) throw new Error('保存失败，请重试')
    emit('updated', data.categories)
    notice.value = `已${editingId.value ? '重命名' : '创建'}「${label}」`
    reset()
  } catch (err) { error.value = err.message || '保存失败，请重试' }
  finally { busy.value = false }
}
async function remove(category) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const data = await mediaJson(`/api/articles/library/categories/${encodeURIComponent(category.id)}`, { method: 'DELETE' })
    if (!data.success) throw new Error('删除失败，请重试')
    emit('updated', data.categories)
    if (editingId.value === category.id) reset()
    deletingId.value = ''
    notice.value = `已删除「${category.name}」，文章已保留在未分类中`
  } catch (err) { error.value = err.message || '删除失败，请重试' }
  finally { busy.value = false }
}
</script>

<template>
  <section class="category-manager" aria-labelledby="category-manager-title" :aria-busy="busy">
    <header>
      <div><h2 id="category-manager-title" ref="heading" tabindex="-1">类目管理</h2><p>整理阅读收藏，让每篇文章各有归处。</p></div>
      <button type="button" :disabled="busy" @click="emit('close')">返回文章库</button>
    </header>
    <form class="category-form" @submit.prevent="save">
      <label for="article-category-name">{{ editingId ? '重命名类目' : '新建类目' }}</label>
      <div>
        <input id="article-category-name" ref="nameInput" v-model="name" :disabled="busy" maxlength="40" placeholder="例如：随笔、技术、生活" :aria-invalid="!!error" :aria-describedby="error ? 'category-error' : 'category-help'" />
        <button class="primary" type="submit" :disabled="busy || !name.trim()">{{ busy ? '处理中…' : editingId ? '保存名称' : '创建类目' }}</button>
        <button v-if="editingId" type="button" :disabled="busy" @click="reset">取消</button>
      </div>
      <p id="category-help">最多 40 个字符。类目仅用于归类，原文件位置保持不变。</p>
    </form>
    <p v-if="error" id="category-error" class="error" role="alert">{{ error }}</p>
    <p class="notice" role="status">{{ notice }}</p>
    <div class="category-list-heading"><h3>全部类目</h3><span>{{ categories.length }} 个</span></div>
    <ul>
      <li class="default-category">
        <div class="category-info"><strong>未分类</strong><span>{{ counts[''] }} 篇文章 · 默认保留</span></div>
        <button type="button" :disabled="busy" @click="emit('browse', '__none__')">查看文章</button>
      </li>
      <li v-for="category in categories" :key="category.id">
        <div class="category-row">
          <div class="category-info"><strong>{{ category.name }}</strong><span>{{ counts[category.id] || 0 }} 篇文章</span></div>
          <div class="category-actions">
            <button type="button" :disabled="busy" :aria-label="`查看${category.name}的文章`" @click="emit('browse', category.id)">查看文章</button>
            <button type="button" :disabled="busy" :aria-label="`重命名${category.name}`" @click="edit(category)">重命名</button>
            <button class="danger" type="button" :disabled="busy" :aria-expanded="deletingId === category.id" :aria-label="`删除${category.name}`" @click="deletingId = deletingId === category.id ? '' : category.id">删除</button>
          </div>
        </div>
        <div v-if="deletingId === category.id" class="delete-confirm">
          <p>删除「{{ category.name }}」？其中 {{ counts[category.id] || 0 }} 篇文章将归入未分类，正文和阅读进度都会保留。</p>
          <div><button class="danger" type="button" :disabled="busy" @click="remove(category)">确认删除</button><button type="button" :disabled="busy" @click="deletingId = ''">取消</button></div>
        </div>
      </li>
    </ul>
    <p v-if="!categories.length" class="empty">还没有自建类目。创建第一个类目后，可在阅读页的更多操作中为文章归类。</p>
  </section>
</template>

<style scoped>
.category-manager { flex: 1; min-height: 0; overflow-y: auto; padding: 24px; color: #202330; background: #ffffff; font-size: 14px; scrollbar-color: #c7cad8 #ffffff; }
header, .category-row, li.default-category, .category-list-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
header { align-items: flex-start; margin-bottom: 28px; }
h2 { font-size: 22px; font-weight: 700; letter-spacing: -.02em; }
p { line-height: 1.7; }
header p, .category-form p, .category-info span, .category-list-heading span, .empty { color: #686d7c; }
header p { margin-top: 6px; }
button { min-height: 38px; padding: 8px 12px; border-radius: 8px; font-weight: 600; white-space: nowrap; transition: background 160ms ease; }
button:hover:not(:disabled) { background: #f0edff; }
button:disabled { opacity: .5; cursor: not-allowed; }
button:focus-visible, input:focus-visible { outline: 2px solid #6366f1; outline-offset: 3px; }
.category-form label { display: block; margin-bottom: 8px; font-weight: 600; }
.category-form > div { display: flex; gap: 8px; }
input { min-width: 0; flex: 1; height: 42px; padding: 0 12px; border: 1px solid #d9dce6; border-radius: 8px; background: #ffffff; color: #202330; caret-color: #4f46e5; }
input::placeholder { color: #73788b; }
.category-form p { margin-top: 8px; font-size: 12px; }
button.primary { background: #4f46e5; color: #ffffff; }
button.primary:hover:not(:disabled) { background: #4338ca; }
.error, .danger { color: #9b3531; }
.error { margin-top: 12px; }
.notice { min-height: 24px; margin: 8px 0 16px; }
.category-list-heading { padding-bottom: 12px; border-bottom: 1px solid #e6e7ed; }
h3 { font-weight: 600; }
ul { margin: 0; padding: 0; list-style: none; }
li { padding: 14px 0; border-bottom: 1px solid #e6e7ed; }
.category-info { display: grid; gap: 4px; min-width: 0; }
.category-info strong { overflow-wrap: anywhere; font-weight: 600; }
.category-info span { font-size: 12px; font-variant-numeric: tabular-nums; }
.category-actions, .delete-confirm > div { display: flex; gap: 4px; flex-shrink: 0; }
.delete-confirm { margin-top: 12px; padding: 14px; border-radius: 8px; background: #f6ece7; color: #79342f; }
.delete-confirm > div { justify-content: flex-end; margin-top: 8px; }
.empty { padding: 28px 0; }
::selection { background: #e0e7ff; color: #202330; }
@media (max-width: 639px) {
  .category-manager { padding: 20px 16px; }
  header { gap: 8px; }
  header p { max-width: 20ch; }
  header > button { padding-inline: 6px; }
  input { font-size: 16px; }
  .category-row { flex-wrap: wrap; gap: 8px; }
  .category-info { flex: 1 1 100%; }
  .default-category .category-info { flex: 1; }
  .category-actions { margin-left: -12px; }
  .category-form > div { flex-wrap: wrap; }
  .category-form input { flex-basis: 100%; }
}
@media (prefers-reduced-motion: reduce) { button { transition: none; } }
</style>
