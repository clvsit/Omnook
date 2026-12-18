<template>
  <section class="novel-shelf">
    <header class="novel-shelf-head">
      <div>
        <p>NOVEL STUDIO</p>
        <h1>写小说</h1>
        <p>以一部小说为工作单元：先设定，再大纲，再逐章写。没有密钥也能手写。</p>
      </div>
      <button type="button" class="novel-primary" @click="openCreate">新建小说</button>
    </header>

    <p v-if="error" class="novel-notice">{{ error }}</p>
    <p v-else-if="loading" class="novel-quiet">正在打开书架…</p>

    <div v-else-if="!projects.length" class="novel-empty">
      <span>墨</span>
      <h2>还没有故事</h2>
      <p>从一句话设定开始。保存大纲后会生成空章节，可以先手写正文。</p>
      <button type="button" class="novel-primary" @click="openCreate">写下第一部</button>
    </div>

    <div v-else class="novel-grid">
      <RouterLink v-for="project in projects" :key="project.id" class="novel-card" :to="`/novel/${project.id}`">
        <small>{{ project.genre || '未分类' }}</small>
        <h2>{{ project.title }}</h2>
        <p>{{ project.premise || '还没有一句话设定。' }}</p>
        <span>{{ statusLabel(project.status) }}</span>
      </RouterLink>
    </div>

    <div v-if="createOpen" class="novel-modal" @click.self="createOpen = false">
      <form class="novel-dialog" @submit.prevent="submitCreate">
        <h2>新建小说</h2>
        <label>标题<input v-model="draft.title" required maxlength="200" /></label>
        <label>类型<input v-model="draft.genre" maxlength="80" placeholder="都市奇幻" /></label>
        <label>一句话设定<textarea v-model="draft.premise" rows="3" placeholder="渡口售票员发现每张过期船票都通向别人没做完的一生。"></textarea></label>
        <label>计划章数<input v-model.number="draft.targetChapters" type="number" min="1" max="200" /></label>
        <p v-if="createError" class="novel-notice">{{ createError }}</p>
        <div class="novel-dialog-actions">
          <button type="button" @click="createOpen = false">取消</button>
          <button type="submit" class="novel-primary" :disabled="creating">{{ creating ? '创建中…' : '创建' }}</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createNovelProject, listNovelProjects } from '../api.js'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const projects = ref([])
const createOpen = ref(false)
const creating = ref(false)
const createError = ref('')
const draft = reactive({ title: '', genre: '', premise: '', targetChapters: 12 })

function statusLabel(status) {
  return { drafting: '写作中', paused: '暂停', completed: '已完稿' }[status] || status
}

function openCreate() {
  draft.title = ''
  draft.genre = ''
  draft.premise = ''
  draft.targetChapters = 12
  createError.value = ''
  createOpen.value = true
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await listNovelProjects()
    projects.value = data.projects || []
  } catch (err) {
    error.value = err.message || '小说服务暂时连不上'
  } finally {
    loading.value = false
  }
}

async function submitCreate() {
  creating.value = true
  createError.value = ''
  try {
    const data = await createNovelProject({
      title: draft.title.trim(),
      genre: draft.genre.trim() || null,
      premise: draft.premise.trim() || null,
      targetChapters: draft.targetChapters || 12,
      language: 'zh-CN',
    })
    createOpen.value = false
    await router.push(`/novel/${data.project.id}`)
  } catch (err) {
    createError.value = err.message || '创建失败'
  } finally {
    creating.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.novel-shelf { width: 100%; }
.novel-shelf-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}
.novel-shelf-head p:first-child {
  margin: 0;
  color: #b45309;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.16em;
}
.novel-shelf h1 {
  margin: 8px 0 8px;
  font-size: clamp(28px, 4vw, 40px);
  letter-spacing: -0.04em;
  color: #1c1917;
}
.novel-shelf-head p:last-of-type {
  margin: 0;
  color: #78716c;
  font-size: 15px;
  max-width: 38rem;
}
.novel-primary {
  border: 0;
  border-radius: 12px;
  padding: 10px 16px;
  background: #9a3412;
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}
.novel-notice {
  padding: 12px 14px;
  border-radius: 12px;
  background: #fff1f2;
  color: #9f1239;
  font-size: 13px;
}
.novel-quiet { color: #78716c; font-size: 14px; }
.novel-empty {
  padding: 36px 32px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 12px 32px rgba(120, 53, 15, 0.06);
}
.novel-empty > span {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  margin-bottom: 16px;
  border-radius: 16px;
  background: #fff7ed;
  color: #c2410c;
  font-size: 20px;
  font-weight: 800;
}
.novel-empty h2 { margin: 0 0 8px; font-size: 20px; }
.novel-empty p { margin: 0 0 18px; color: #57534e; max-width: 36rem; }
.novel-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 14px;
}
.novel-card {
  display: grid;
  gap: 8px;
  padding: 18px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.82);
  text-decoration: none;
  color: inherit;
  box-shadow: 0 10px 24px rgba(120, 53, 15, 0.05);
}
.novel-card small { color: #c2410c; font-size: 11px; font-weight: 800; }
.novel-card h2 { margin: 0; font-size: 18px; }
.novel-card p {
  margin: 0;
  color: #57534e;
  font-size: 13px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.novel-card span { color: #a8a29e; font-size: 12px; }
.novel-modal {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: grid;
  place-items: center;
  background: rgba(28, 25, 23, 0.35);
}
.novel-dialog {
  width: min(480px, calc(100vw - 32px));
  display: grid;
  gap: 12px;
  padding: 22px;
  border-radius: 20px;
  background: #fff;
}
.novel-dialog h2 { margin: 0; }
.novel-dialog label {
  display: grid;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #78716c;
}
.novel-dialog input,
.novel-dialog textarea {
  border: 1px solid #e7e5e4;
  border-radius: 10px;
  padding: 8px 10px;
  font: inherit;
  color: #1c1917;
}
.novel-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
.novel-dialog-actions button {
  border: 0;
  border-radius: 10px;
  padding: 8px 12px;
  background: #f5f5f4;
  cursor: pointer;
}
</style>
