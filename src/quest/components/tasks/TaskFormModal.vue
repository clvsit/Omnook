<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { CalendarDays, Check, ShieldAlert, X } from '@lucide/vue'

import { DIFFICULTY_REWARDS, PENALTY_PRESETS, TASK_TYPE_META } from '@/quest/constants/game'
import type { QuestTask, TaskDraft, TaskType } from '@/quest/types/game'
import { localDateKey } from '@/quest/utils/date'

const props = defineProps<{ open: boolean; task?: QuestTask | null }>()
const emit = defineEmits<{ close: []; save: [draft: TaskDraft] }>()

const weekdays = ['一', '二', '三', '四', '五', '六', '日']
const defaultRewards = (difficulty: TaskDraft['difficulty']) => DIFFICULTY_REWARDS[difficulty]
const blankDraft = (): TaskDraft => ({
  title: '',
  note: '',
  type: 'todo',
  difficulty: 'medium',
  xp: defaultRewards('medium').xp,
  coins: defaultRewards('medium').coins,
  plannedDate: localDateKey(),
  dueDate: null,
  weekdays: [1, 2, 3, 4, 5],
  targetCount: 1,
  penaltyEnabled: false,
  penaltyId: 'random',
})

const form = reactive<TaskDraft>(blankDraft())
const isEditing = computed(() => Boolean(props.task))

watch(
  () => [props.open, props.task] as const,
  () => {
    if (!props.open) return
    const source = props.task
    Object.assign(
      form,
      source
        ? {
            title: source.title,
            note: source.note,
            type: source.type,
            difficulty: source.difficulty,
            xp: source.xp ?? defaultRewards(source.difficulty).xp,
            coins: source.coins ?? defaultRewards(source.difficulty).coins,
            plannedDate: source.plannedDate,
            dueDate: source.dueDate,
            weekdays: [...source.weekdays],
            targetCount: source.targetCount,
            penaltyEnabled: source.penaltyEnabled ?? false,
            penaltyId: source.penaltyId ?? 'random',
          }
        : blankDraft(),
    )
  },
  { immediate: true },
)

const toggleWeekday = (day: number) => {
  form.weekdays = form.weekdays.includes(day)
    ? form.weekdays.filter((item) => item !== day)
    : [...form.weekdays, day].sort()
}

const onDifficultyChange = () => {
  const rewards = defaultRewards(form.difficulty)
  form.xp = rewards.xp
  form.coins = rewards.coins
}

const penaltyTriggerText = computed(() => {
  if (form.type === 'daily') return '计划日结束仍未完成时触发'
  if (form.type === 'habit') return '当天打卡次数低于目标时触发'
  return '超过截止日期仍未完成时触发'
})

const submit = () => {
  if (!form.title.trim()) return
  emit('save', {
    ...form,
    title: form.title.trim(),
    note: form.note.trim(),
    xp: Math.max(0, Math.round(Number(form.xp) || 0)),
    coins: Math.max(0, Math.round(Number(form.coins) || 0)),
    weekdays: [...form.weekdays],
  })
}
</script>

<template>
  <div class="modal" :class="{ 'modal-open': open }" role="dialog" aria-modal="true">
    <div class="modal-box task-modal-box">
      <header class="modal-heading">
        <div><p class="eyebrow">{{ isEditing ? 'EDIT QUEST' : 'NEW QUEST' }}</p><h2>{{ isEditing ? '编辑任务' : '发布新任务' }}</h2></div>
        <button class="modal-close" aria-label="关闭" @click="emit('close')"><X :size="20" /></button>
      </header>

      <form @submit.prevent="submit">
        <label class="field-label">任务名称</label>
        <input v-model="form.title" class="input input-bordered field-control" maxlength="80" placeholder="例如：专注阅读 20 分钟" autofocus />

        <label class="field-label">任务类型</label>
        <div class="type-selector">
          <button
            v-for="(meta, type) in TASK_TYPE_META"
            :key="type"
            type="button"
            :class="{ active: form.type === type }"
            @click="form.type = type as TaskType"
          >
            <strong>{{ meta.label }}</strong><span>{{ meta.description }}</span>
          </button>
        </div>

        <div class="form-grid">
          <div>
            <label class="field-label">任务难度</label>
            <select v-model="form.difficulty" class="select select-bordered field-control" @change="onDifficultyChange">
              <option v-for="(reward, key) in DIFFICULTY_REWARDS" :key="key" :value="key">
                {{ reward.label }}
              </option>
            </select>
          </div>
          <div>
            <label class="field-label">经验奖励</label>
            <input v-model.number="form.xp" type="number" min="0" max="999" class="input input-bordered field-control" />
          </div>
          <div>
            <label class="field-label">金币奖励</label>
            <input v-model.number="form.coins" type="number" min="0" max="999" class="input input-bordered field-control" />
          </div>
          <div v-if="form.type === 'habit'">
            <label class="field-label">每日目标次数</label>
            <input v-model.number="form.targetCount" type="number" min="1" max="99" class="input input-bordered field-control" />
          </div>
          <div v-else-if="form.type === 'todo'">
            <label class="field-label">计划日期</label>
            <div class="input-icon"><CalendarDays :size="15" /><input v-model="form.plannedDate" type="date" class="input input-bordered field-control" /></div>
          </div>
        </div>

        <div v-if="form.type === 'daily'">
          <label class="field-label">每周执行日</label>
          <div class="weekday-picker">
            <button
              v-for="(label, index) in weekdays"
              :key="label"
              type="button"
              :class="{ active: form.weekdays.includes(index + 1) }"
              @click="toggleWeekday(index + 1)"
            >{{ label }}</button>
          </div>
        </div>

        <label class="field-label">截止日期（可选）</label>
        <input v-model="form.dueDate" type="date" class="input input-bordered field-control" />

        <label class="field-label">任务备注（可选）</label>
        <textarea v-model="form.note" class="textarea textarea-bordered field-control" maxlength="1000" placeholder="写下完成标准或给自己的提示"></textarea>

        <section class="penalty-config" :class="{ enabled: form.penaltyEnabled }">
          <label class="penalty-switch-row">
            <span class="penalty-config-icon"><ShieldAlert :size="18" /></span>
            <span><strong>未按计划完成时启用惩罚</strong><small>{{ penaltyTriggerText }}</small></span>
            <input v-model="form.penaltyEnabled" type="checkbox" class="toggle toggle-error" />
          </label>
          <div v-if="form.penaltyEnabled" class="penalty-select-wrap">
            <label class="field-label">惩罚内容</label>
            <select v-model="form.penaltyId" class="select select-bordered field-control">
              <option value="random">每次从启用的惩罚中随机抽取</option>
              <option v-for="penalty in PENALTY_PRESETS" :key="penalty.id" :value="penalty.id">
                {{ penalty.icon }} {{ penalty.title }}
              </option>
            </select>
            <p>惩罚只会生成待办挑战，不扣除经验或金币；所有内容都应在自愿和安全的前提下完成。</p>
          </div>
        </section>

        <footer class="modal-actions">
          <button type="button" class="btn btn-ghost" @click="emit('close')">取消</button>
          <button type="submit" class="btn quest-primary"><Check :size="16" />{{ isEditing ? '保存修改' : '加入冒险' }}</button>
        </footer>
      </form>
    </div>
    <div class="modal-backdrop" @click="emit('close')"></div>
  </div>
</template>
