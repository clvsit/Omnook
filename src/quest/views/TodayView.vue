<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, CalendarDays, CheckCircle2, Coins, Flag, Plus, Sparkles, Swords } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import TaskCard from '@/quest/components/tasks/TaskCard.vue'
import TaskFormModal from '@/quest/components/tasks/TaskFormModal.vue'
import { TASK_TYPE_META, levelTitle } from '@/quest/constants/game'
import { useGameStore } from '@/quest/stores/game'
import type { QuestTask, TaskDraft, TaskType } from '@/quest/types/game'
import { formatLongDate } from '@/quest/utils/date'

const game = useGameStore()
const modalOpen = ref(false)
const editingTask = ref<QuestTask | null>(null)
const toast = ref('')
let toastTimer: number | undefined

const greeting = computed(() => {
  const hour = new Date().getHours()
  return hour < 11 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : '晚上好'
})

const groupedTasks = computed(() => {
  const order: TaskType[] = ['daily', 'todo', 'habit']
  return order
    .map((type) => ({ type, title: TASK_TYPE_META[type].label, tasks: game.todayTasks.filter((task) => task.type === type) }))
    .filter((group) => group.tasks.length)
})

const showToast = (message: string) => {
  toast.value = message
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => (toast.value = ''), 2600)
}

const openCreate = () => {
  editingTask.value = null
  modalOpen.value = true
}

const openEdit = (task: QuestTask) => {
  editingTask.value = task
  modalOpen.value = true
}

const saveTask = (draft: TaskDraft) => {
  if (editingTask.value) {
    game.updateTask(editingTask.value.id, draft)
    showToast('任务修改已保存')
  } else {
    game.addTask(draft)
    showToast('新任务已加入冒险清单')
  }
  modalOpen.value = false
}

const completeTask = (task: QuestTask) => {
  const wasDone = game.isDoneToday(task)
  const event = game.checkInTask(task.id)
  if (wasDone && task.type !== 'habit') showToast('已撤销任务完成')
  else if (event && 'xpDelta' in event) showToast(event.xpDelta ? `任务完成 · +${event.xpDelta} XP · +${event.coinDelta} 金币` : '打卡已记录')
}

const toggleFocus = (task: QuestTask) => {
  if (!game.toggleFocus(task.id)) showToast('今日重点最多只能选择三项')
  else showToast(task.focusDate === game.today ? '已设为今日重点' : '已取消今日重点')
}

const archiveTask = (task: QuestTask) => {
  if (!window.confirm(`确定归档「${task.title}」吗？`)) return
  game.archiveTask(task.id)
  showToast('任务已归档')
}
</script>

<template>
  <div class="today-view">
    <PageHeader
      :eyebrow="formatLongDate()"
      :title="`${greeting}，${game.player.nickname}`"
      description="今天不需要完美，只需要让世界前进一点。"
    >
      <button class="btn quest-primary" @click="openCreate"><Plus :size="17" />新建任务</button>
    </PageHeader>

    <section class="adventure-hero">
      <div class="adventure-copy">
        <div class="chapter-badge"><Swords :size="13" /> 今日章节 · {{ String(game.progress.level).padStart(2, '0') }}</div>
        <p class="hero-kicker">THE ROAD AWAITS</p>
        <h2>每完成一小步，<br /><em>你的世界就前进一点。</em></h2>
        <p class="hero-description">选一项最值得推进的任务。冒险不始于远方，而始于你此刻做出的选择。</p>
        <div class="hero-metrics">
          <div><strong>{{ game.todayStats.completed }}</strong><span>今日行动</span></div>
          <div><strong>{{ game.todayStats.coins }}</strong><span>今日金币</span></div>
          <div><strong>{{ game.todayStats.rate }}%</strong><span>计划进度</span></div>
        </div>
      </div>
      <div class="hero-world" aria-hidden="true">
        <div class="world-sun"></div><div class="world-cloud one"></div><div class="world-cloud two"></div>
        <div class="world-mountain far"></div><div class="world-mountain near"></div><div class="world-path"></div>
        <div class="hero-character">🧙</div>
        <div class="character-label"><span>{{ game.player.nickname }}</span><strong>{{ levelTitle(game.progress.level) }}</strong></div>
      </div>
    </section>

    <section class="focus-section">
      <div class="section-title-row">
        <div><p class="eyebrow">TODAY'S FOCUS</p><h2>今日重点</h2></div>
        <RouterLink to="/plan-todo/tasks" class="text-link">调整重点 <ArrowRight :size="14" /></RouterLink>
      </div>
      <div class="focus-grid">
        <article v-for="(task, index) in game.focusTasks" :key="task.id" class="focus-card" :class="{ complete: game.isDoneToday(task) }">
          <span class="focus-number">0{{ index + 1 }}</span>
          <div class="focus-icon"><CheckCircle2 v-if="game.isDoneToday(task)" :size="20" /><Flag v-else :size="20" /></div>
          <h3>{{ task.title }}</h3><p>{{ task.note }}</p>
          <button @click="completeTask(task)">{{ game.isDoneToday(task) ? '已完成' : '开始行动' }}<ArrowRight :size="14" /></button>
        </article>
        <button v-for="slot in Math.max(0, 3 - game.focusTasks.length)" :key="`empty-${slot}`" class="focus-card empty" @click="openCreate">
          <span><Plus :size="20" /></span><strong>添加一项重点</strong><small>今天最值得推进的事情</small>
        </button>
      </div>
    </section>

    <section class="quest-log-section">
      <div class="section-title-row">
        <div><p class="eyebrow">QUEST LOG</p><h2>今日任务</h2></div>
        <div class="today-summary"><CalendarDays :size="15" /> {{ game.todayTasks.length }} 项计划</div>
      </div>
      <div v-if="groupedTasks.length" class="task-groups">
        <div v-for="group in groupedTasks" :key="group.type" class="task-group">
          <header><h3>{{ group.title }}</h3><span>{{ group.tasks.length }} 项</span></header>
          <div class="task-list">
            <TaskCard
              v-for="task in group.tasks"
              :key="task.id"
              :task="task"
              show-focus
              @complete="completeTask"
              @edit="openEdit"
              @focus="toggleFocus"
              @archive="archiveTask"
            />
          </div>
        </div>
      </div>
      <div v-else class="empty-panel"><Sparkles :size="30" /><h3>今天的冒险日志还是空白</h3><p>写下一件想完成的小事，就从那里开始。</p><button class="btn quest-primary" @click="openCreate"><Plus :size="16" />创建任务</button></div>
    </section>

    <TaskFormModal :open="modalOpen" :task="editingTask" @close="modalOpen = false" @save="saveTask" />
    <Transition name="toast"><div v-if="toast" class="toast-banner"><Coins :size="16" />{{ toast }}</div></Transition>
  </div>
</template>
