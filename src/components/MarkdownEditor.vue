<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 p-4 md:p-8">
    <div class="max-w-7xl mx-auto">
      <div class="flex flex-col lg:flex-row gap-6">
        <!-- 文章列表侧边栏 -->
        <aside class="lg:w-72 flex-shrink-0">
          <div class="bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 overflow-hidden">
            <!-- 标题栏 -->
            <div class="bg-gradient-to-r from-blue-500 to-indigo-600 p-5">
              <h2 class="text-lg font-bold text-white flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                </svg>
                文章列表
              </h2>
              <p class="text-blue-100 text-sm mt-1">{{ articles.length }} 篇文章</p>
            </div>

            <!-- 新建按钮 -->
            <div class="p-4 border-b border-gray-100">
              <button @click="createArticle"
                class="w-full py-2.5 bg-gradient-to-r from-blue-500 to-indigo-600 text-white rounded-xl font-medium hover:shadow-lg hover:shadow-blue-500/30 transition-all flex items-center justify-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
                </svg>
                新建文章
              </button>
            </div>

            <!-- 搜索框 -->
            <div class="px-4 py-3 border-b border-gray-100">
              <div class="relative">
                <input v-model="searchQuery" type="text" placeholder="搜索文章..."
                  class="w-full pl-10 pr-4 py-2.5 bg-gray-50 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 transition-all text-sm" />
                <svg xmlns="http://www.w3.org/2000/svg"
                  class="h-4 w-4 absolute left-3.5 top-1/2 transform -translate-y-1/2 text-gray-400" fill="none"
                  viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
              </div>
            </div>

            <!-- 文章列表 -->
            <div class="p-3 max-h-[500px] overflow-y-auto">
              <div class="space-y-1">
                <div v-for="article in filteredArticles" :key="article.name"
                  class="flex items-center p-3 rounded-xl cursor-pointer transition-all duration-200 group"
                  :class="currentArticle?.name === article.name
                    ? 'bg-gradient-to-r from-blue-50 to-indigo-50 border-l-4 border-blue-500 shadow-sm'
                    : 'hover:bg-gray-50'"
                  @click="selectArticle(article)">
                  <div class="flex-1 min-w-0">
                    <h3 class="font-medium text-gray-800 truncate text-sm">{{ article.title }}</h3>
                    <p class="text-xs text-gray-400 mt-0.5">{{ formatDate(article.mtime) }}</p>
                  </div>
                  <button @click.stop="confirmDelete(article)"
                    class="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg hover:bg-red-50 text-gray-400 hover:text-red-500 transition-all ml-2"
                    title="删除">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                  </button>
                </div>
                <div v-if="filteredArticles.length === 0" class="text-center py-8 text-gray-400 text-sm">
                  {{ searchQuery ? '没有匹配的文章' : '暂无文章，点击上方新建' }}
                </div>
              </div>
            </div>
          </div>
        </aside>

        <!-- 编辑区域 -->
        <main class="flex-1 min-w-0">
          <div v-if="currentArticle" class="bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 overflow-hidden">
            <!-- 工具栏 -->
            <div class="border-b border-gray-200 px-6 py-3 flex items-center justify-between bg-white/50">
              <div class="flex items-center gap-3 flex-1 min-w-0">
                <input v-model="articleTitle" @blur="handleTitleChange"
                  class="text-lg font-semibold text-gray-800 bg-transparent border-none focus:outline-none focus:ring-0 flex-1 min-w-0"
                  placeholder="输入文章标题" />
                <span v-if="hasUnsavedChanges" class="text-xs text-amber-500 bg-amber-50 px-2 py-1 rounded-full">未保存</span>
              </div>
              <div class="flex items-center gap-2 ml-4">
                <!-- 视图切换 -->
                <div class="flex bg-gray-100 rounded-lg p-0.5">
                  <button @click="viewMode = 'edit'"
                    class="px-3 py-1.5 text-xs font-medium rounded-md transition-all"
                    :class="viewMode === 'edit' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'">
                    编辑
                  </button>
                  <button @click="viewMode = 'split'"
                    class="px-3 py-1.5 text-xs font-medium rounded-md transition-all"
                    :class="viewMode === 'split' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'">
                    分屏
                  </button>
                  <button @click="viewMode = 'preview'"
                    class="px-3 py-1.5 text-xs font-medium rounded-md transition-all"
                    :class="viewMode === 'preview' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'">
                    预览
                  </button>
                </div>
                <!-- 保存按钮 -->
                <button @click="saveArticle"
                  class="px-4 py-2 bg-gradient-to-r from-blue-500 to-indigo-600 text-white rounded-xl text-sm font-medium hover:shadow-lg hover:shadow-blue-500/30 transition-all flex items-center gap-1.5">
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
                  </svg>
                  保存
                </button>
              </div>
            </div>

            <!-- 编辑器/预览区域 -->
            <div class="flex" :class="viewMode === 'split' ? '' : ''">
              <!-- 编辑区 -->
              <div v-show="viewMode !== 'preview'" class="flex-1 min-w-0" :class="viewMode === 'split' ? 'border-r border-gray-200' : ''">
                <textarea v-model="editorContent" @input="onContentChange"
                  class="w-full h-[600px] p-6 bg-transparent resize-none focus:outline-none font-mono text-sm text-gray-800 leading-relaxed"
                  placeholder="在此输入 Markdown 内容..."
                  spellcheck="false"></textarea>
              </div>
              <!-- 预览区 -->
              <div v-show="viewMode !== 'edit'" class="flex-1 min-w-0 overflow-y-auto">
                <div class="prose prose-sm max-w-none p-6 h-[600px] overflow-y-auto" v-html="renderedContent"></div>
              </div>
            </div>
          </div>

          <!-- 空状态 -->
          <div v-else class="bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 p-16 text-center">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 text-gray-300 mx-auto mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
            </svg>
            <h3 class="text-lg font-medium text-gray-500 mb-2">选择或新建一篇文章</h3>
            <p class="text-gray-400 text-sm">从左侧列表选择已有文章，或点击「新建文章」开始创作</p>
          </div>
        </main>
      </div>
    </div>

    <!-- 删除确认弹窗 -->
    <div v-if="deleteTarget" class="fixed inset-0 bg-black/40 backdrop-blur-sm flex items-center justify-center z-50" @click.self="deleteTarget = null">
      <div class="bg-white rounded-2xl shadow-2xl p-6 w-96 max-w-[90vw]">
        <h3 class="text-lg font-bold text-gray-800 mb-2">确认删除</h3>
        <p class="text-gray-500 text-sm mb-6">确定要删除「{{ deleteTarget.title }}」吗？此操作不可撤销。</p>
        <div class="flex gap-3 justify-end">
          <button @click="deleteTarget = null"
            class="px-4 py-2 text-gray-600 bg-gray-100 rounded-xl text-sm font-medium hover:bg-gray-200 transition-all">
            取消
          </button>
          <button @click="deleteArticle(deleteTarget)"
            class="px-4 py-2 text-white bg-red-500 rounded-xl text-sm font-medium hover:bg-red-600 transition-all">
            删除
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import MarkdownIt from 'markdown-it'

import { MEDIA_API_BASE } from '../api/client.js'

const API_BASE = MEDIA_API_BASE

const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
  breaks: true
})

// 状态
const articles = ref([])
const currentArticle = ref(null)
const editorContent = ref('')
const articleTitle = ref('')
const searchQuery = ref('')
const viewMode = ref('split') // edit | split | preview
const hasUnsavedChanges = ref(false)
const deleteTarget = ref(null)

// 过滤文章列表
const filteredArticles = computed(() => {
  if (!searchQuery.value) return articles.value
  const q = searchQuery.value.toLowerCase()
  return articles.value.filter(a => a.title.toLowerCase().includes(q))
})

// 渲染 Markdown
const renderedContent = computed(() => {
  return md.render(editorContent.value)
})

// 格式化日期
const formatDate = (dateStr) => {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const hour = String(d.getHours()).padStart(2, '0')
  const min = String(d.getMinutes()).padStart(2, '0')
  return `${month}-${day} ${hour}:${min}`
}

// 加载文章列表
const loadArticles = async () => {
  try {
    const res = await fetch(`${API_BASE}/api/articles`)
    const data = await res.json()
    articles.value = data.articles || []
  } catch (e) {
    console.error('加载文章列表失败:', e)
  }
}

// 选择文章
const selectArticle = async (article) => {
  if (hasUnsavedChanges.value && currentArticle.value) {
    const ok = confirm('当前文章有未保存的更改，是否放弃？')
    if (!ok) return
  }
  currentArticle.value = article
  articleTitle.value = article.title
  try {
    const res = await fetch(`${API_BASE}/api/articles/${encodeURIComponent(article.name)}`)
    const data = await res.json()
    editorContent.value = data.content || ''
    hasUnsavedChanges.value = false
  } catch (e) {
    console.error('读取文章失败:', e)
    editorContent.value = ''
  }
}

// 新建文章
const createArticle = async () => {
  if (hasUnsavedChanges.value && currentArticle.value) {
    const ok = confirm('当前文章有未保存的更改，是否放弃？')
    if (!ok) return
  }
  const title = '未命名文章'
  try {
    const res = await fetch(`${API_BASE}/api/articles`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, content: '# ' + title + '\n\n' })
    })
    const data = await res.json()
    if (data.success) {
      await loadArticles()
      const newArticle = articles.value.find(a => a.name === data.article.name)
      if (newArticle) {
        await selectArticle(newArticle)
      }
    }
  } catch (e) {
    console.error('新建文章失败:', e)
  }
}

// 保存文章
const saveArticle = async () => {
  if (!currentArticle.value) return
  try {
    const res = await fetch(`${API_BASE}/api/articles/${encodeURIComponent(currentArticle.value.name)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content: editorContent.value })
    })
    const data = await res.json()
    if (data.success) {
      hasUnsavedChanges.value = false
      await loadArticles()
      const updated = articles.value.find(a => a.name === data.article.name)
      if (updated) {
        currentArticle.value = updated
      }
    }
  } catch (e) {
    console.error('保存文章失败:', e)
  }
}

// 标题变更（重命名）
const handleTitleChange = async () => {
  if (!currentArticle.value) return
  const newTitle = articleTitle.value.trim()
  if (!newTitle) return
  if (newTitle === currentArticle.value.title) return
  try {
    const res = await fetch(`${API_BASE}/api/articles/${encodeURIComponent(currentArticle.value.name)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ newTitle })
    })
    const data = await res.json()
    if (data.success) {
      await loadArticles()
      const updated = articles.value.find(a => a.name === data.article.name)
      if (updated) {
        currentArticle.value = updated
      }
    }
  } catch (e) {
    console.error('重命名失败:', e)
  }
}

// 内容变更
const onContentChange = () => {
  hasUnsavedChanges.value = true
}

// 删除确认
const confirmDelete = (article) => {
  deleteTarget.value = article
}

// 删除文章
const deleteArticle = async (article) => {
  try {
    await fetch(`${API_BASE}/api/articles/${encodeURIComponent(article.name)}`, { method: 'DELETE' })
    if (currentArticle.value?.name === article.name) {
      currentArticle.value = null
      editorContent.value = ''
      articleTitle.value = ''
      hasUnsavedChanges.value = false
    }
    await loadArticles()
  } catch (e) {
    console.error('删除文章失败:', e)
  }
  deleteTarget.value = null
}

// 快捷键保存
const handleKeydown = (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === 's') {
    e.preventDefault()
    if (currentArticle.value) {
      saveArticle()
    }
  }
}

onMounted(() => {
  loadArticles()
  window.addEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
/* Markdown 预览样式 */
:deep(.prose) {
  color: #374151;
}

:deep(.prose h1) {
  font-size: 1.75em;
  font-weight: 700;
  margin-top: 0;
  margin-bottom: 0.5em;
  line-height: 1.3;
  color: #111827;
}

:deep(.prose h2) {
  font-size: 1.4em;
  font-weight: 600;
  margin-top: 1.5em;
  margin-bottom: 0.5em;
  line-height: 1.3;
  color: #1f2937;
  border-bottom: 1px solid #e5e7eb;
  padding-bottom: 0.3em;
}

:deep(.prose h3) {
  font-size: 1.2em;
  font-weight: 600;
  margin-top: 1.2em;
  margin-bottom: 0.4em;
  color: #374151;
}

:deep(.prose p) {
  margin-top: 0.6em;
  margin-bottom: 0.6em;
  line-height: 1.75;
}

:deep(.prose ul),
:deep(.prose ol) {
  padding-left: 1.5em;
  margin-top: 0.5em;
  margin-bottom: 0.5em;
}

:deep(.prose li) {
  margin-top: 0.25em;
  margin-bottom: 0.25em;
  line-height: 1.75;
}

:deep(.prose blockquote) {
  border-left: 4px solid #6366f1;
  padding: 0.5em 1em;
  margin: 1em 0;
  background: #eef2ff;
  border-radius: 0 8px 8px 0;
  color: #4338ca;
}

:deep(.prose code) {
  background: #f3f4f6;
  padding: 0.15em 0.4em;
  border-radius: 4px;
  font-size: 0.9em;
  color: #dc2626;
}

:deep(.prose pre) {
  background: #1e293b;
  color: #e2e8f0;
  border-radius: 12px;
  padding: 1em;
  overflow-x: auto;
  margin: 1em 0;
}

:deep(.prose pre code) {
  background: transparent;
  color: inherit;
  padding: 0;
  font-size: 0.85em;
}

:deep(.prose a) {
  color: #4f46e5;
  text-decoration: underline;
  text-underline-offset: 2px;
}

:deep(.prose img) {
  max-width: 100%;
  border-radius: 8px;
  margin: 1em 0;
}

:deep(.prose table) {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
}

:deep(.prose th),
:deep(.prose td) {
  border: 1px solid #e5e7eb;
  padding: 0.5em 0.75em;
  text-align: left;
}

:deep(.prose th) {
  background: #f9fafb;
  font-weight: 600;
}

:deep(.prose hr) {
  border: none;
  border-top: 2px solid #e5e7eb;
  margin: 2em 0;
}

textarea {
  tab-size: 2;
}
</style>
