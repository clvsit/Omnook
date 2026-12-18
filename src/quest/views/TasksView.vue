<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Archive, CircleCheckBig, ListFilter, Plus, Search, Target } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import TaskCard from '@/quest/components/tasks/TaskCard.vue'
import TaskFormModal from '@/quest/components/tasks/TaskFormModal.vue'
import { useGameStore } from '@/quest/stores/game'
import type { QuestTask, TaskDraft, TaskType } from '@/quest/types/game'

const game = useGameStore()
const route = useRoute()
const search = ref(typeof route.query.q === 'string' ? route.query.q : '')
const typeFilter = ref<'all' | TaskType>('all')
const statusFilter = ref<'active' | 'completed' | 'archived'>('active')
const modalOpen = ref(false)
const editingTask = ref<QuestTask | null>(null)
const toast = ref('')

const filteredTasks = computed(() => {
  const query = search.value.trim().toLowerCase()
  return game.tasks.filter((task) => {
    const statusMatch = statusFilter.value === 'active'
      ? task.status !== 'archived' && !(task.type === 'todo' && task.status === 'completed')
      : statusFilter.value === 'completed'
        ? task.status === 'completed' || game.isDoneToday(task)
        : task.status === 'archived'
    const typeMatch = typeFilter.value === 'all' || task.type === typeFilter.value
    const queryMatch = !query || `${task.title} ${task.note}`.toLowerCase().includes(query)
    return statusMatch && typeMatch && queryMatch
  })
})

const stats = computed(() => ({
  active: game.tasks.filter((task) => task.status === 'active').length,
  focus: game.focusTasks.length,
  completed: game.tasks.filter((task) => task.status === 'completed').length,
  archived: game.tasks.filter((task) => task.status === 'archived').length,
}))

const notify = (message: string) => {
  toast.value = message
  window.setTimeout(() => (toast.value = ''), 2400)
}

const saveTask = (draft: TaskDraft) => {
  if (editingTask.value) game.updateTask(editingTask.value.id, draft)
  else game.addTask(draft)
  modalOpen.value = false
  notify(editingTask.value ? '修改已保存' : '任务已创建')
}

const edit = (task: QuestTask) => { editingTask.value = task; modalOpen.value = true }
const create = () => { editingTask.value = null; modalOpen.value = true }
const archive = (task: QuestTask) => { if (confirm(`归档「${task.title}」？`)) { game.archiveTask(task.id); notify('任务已归档') } }
const focus = (task: QuestTask) => { notify(game.toggleFocus(task.id) ? '今日重点已更新' : '今日重点最多三项') }
const complete = (task: QuestTask) => { game.checkInTask(task.id); notify(game.isDoneToday(task) ? '任务状态已更新' : '已撤销完成') }
</script>

<template>
  <div>
    <PageHeader eyebrow="QUEST LIBRARY" title="全部任务" description="整理你的冒险清单，让每一步都有清晰的方向。">
      <button class="btn quest-primary" @click="create"><Plus :size="17" />新建任务</button>
    </PageHeader>

    <section class="mini-stat-grid">
      <article><span class="stat-icon green"><ListFilter :size="18" /></span><div><strong>{{ stats.active }}</strong><small>进行中的任务</small></div></article>
      <article><span class="stat-icon gold"><Target :size="18" /></span><div><strong>{{ stats.focus }} / 3</strong><small>今日重点</small></div></article>
      <article><span class="stat-icon blue"><CircleCheckBig :size="18" /></span><div><strong>{{ stats.completed }}</strong><small>已完成的一次任务</small></div></article>
      <article><span class="stat-icon gray"><Archive :size="18" /></span><div><strong>{{ stats.archived }}</strong><small>归档任务</small></div></article>
    </section>

    <section class="content-panel tasks-panel">
      <div class="task-toolbar">
        <label class="search-box"><Search :size="16" /><input v-model="search" placeholder="搜索任务和备注" /></label>
        <div class="segmented-control">
          <button v-for="option in [{v:'all',l:'全部'}, {v:'daily',l:'每日'}, {v:'todo',l:'一次'}, {v:'habit',l:'习惯'}]" :key="option.v" :class="{ active: typeFilter === option.v }" @click="typeFilter = option.v as typeof typeFilter">{{ option.l }}</button>
        </div>
        <select v-model="statusFilter" class="select select-bordered compact-select">
          <option value="active">进行中</option><option value="completed">已完成</option><option value="archived">已归档</option>
        </select>
      </div>
      <div v-if="filteredTasks.length" class="task-list roomy">
        <TaskCard v-for="task in filteredTasks" :key="task.id" :task="task" show-focus @complete="complete" @edit="edit" @archive="archive" @focus="focus" />
      </div>
      <div v-else class="empty-panel compact"><Search :size="28" /><h3>没有找到符合条件的任务</h3><p>试试修改筛选条件，或者创建一项新任务。</p></div>
    </section>

    <TaskFormModal :open="modalOpen" :task="editingTask" @close="modalOpen = false" @save="saveTask" />
    <Transition name="toast"><div v-if="toast" class="toast-banner">{{ toast }}</div></Transition>
  </div>
</template>
