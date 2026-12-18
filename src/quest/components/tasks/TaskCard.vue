<script setup lang="ts">
import { computed } from 'vue'
import { Archive, CalendarDays, Check, Ellipsis, Flag, Pencil, Plus, ShieldAlert } from '@lucide/vue'

import { DIFFICULTY_REWARDS } from '@/quest/constants/game'
import { useGameStore } from '@/quest/stores/game'
import type { QuestTask } from '@/quest/types/game'

const props = defineProps<{ task: QuestTask; showFocus?: boolean }>()
const emit = defineEmits<{
  complete: [task: QuestTask]
  edit: [task: QuestTask]
  archive: [task: QuestTask]
  focus: [task: QuestTask]
}>()

const game = useGameStore()
const reward = computed(() => {
  const meta = DIFFICULTY_REWARDS[props.task.difficulty]
  return {
    label: meta.label,
    xp: props.task.xp ?? meta.xp,
    coins: props.task.coins ?? meta.coins,
  }
})
const count = computed(() => game.checkInsToday(props.task))
const done = computed(() => game.isDoneToday(props.task))
const isFocus = computed(() => props.task.focusDate === game.today)
</script>

<template>
  <article class="quest-card" :class="{ done, 'habit-card': task.type === 'habit' }">
    <button
      class="quest-check"
      :class="{ checked: done }"
      :aria-label="done && task.type !== 'habit' ? '撤销完成' : '完成任务'"
      @click="emit('complete', task)"
    >
      <Plus v-if="task.type === 'habit' && !done" :size="17" />
      <Check v-else :size="17" :stroke-width="2.5" />
    </button>

    <div class="quest-copy">
      <div class="quest-title-row">
        <h3>{{ task.title }}</h3>
        <span v-if="isFocus" class="focus-tag"><Flag :size="11" fill="currentColor" /> 今日重点</span>
        <span v-if="task.penaltyEnabled" class="penalty-tag" title="未按计划完成会生成惩罚挑战"><ShieldAlert :size="11" /> 有惩罚</span>
      </div>
      <p>{{ task.note || '没有备注，跟着直觉出发吧。' }}</p>
      <div v-if="task.type === 'habit'" class="habit-progress">
        <span>{{ count }} / {{ task.targetCount }}</span>
        <div><i :style="{ width: `${Math.min(100, (count / task.targetCount) * 100)}%` }"></i></div>
      </div>
      <div v-else-if="task.dueDate" class="quest-date"><CalendarDays :size="12" /> 截止 {{ task.dueDate }}</div>
    </div>

    <div class="quest-loot">
      <span class="xp-chip">+{{ reward.xp }} XP</span>
      <span class="coin-chip"><i></i>{{ reward.coins }}</span>
    </div>

    <div class="dropdown dropdown-end">
      <button class="quest-more" tabindex="0" aria-label="任务操作"><Ellipsis :size="19" /></button>
      <ul tabindex="0" class="dropdown-content menu quest-menu z-10">
        <li v-if="showFocus"><button @click="emit('focus', task)"><Flag :size="14" />{{ isFocus ? '取消重点' : '设为重点' }}</button></li>
        <li><button @click="emit('edit', task)"><Pencil :size="14" />编辑任务</button></li>
        <li><button class="danger-item" @click="emit('archive', task)"><Archive :size="14" />归档任务</button></li>
      </ul>
    </div>
  </article>
</template>
