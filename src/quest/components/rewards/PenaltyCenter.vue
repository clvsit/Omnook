<script setup lang="ts">
import { computed } from 'vue'
import { AlertTriangle, Check, CheckCircle2, Clock3, RefreshCw, ShieldAlert } from '@lucide/vue'

import { useGameStore } from '@/quest/stores/game'

const emit = defineEmits<{ notify: [message: string] }>()
const game = useGameStore()

const completedRecords = computed(() =>
  game.penaltyRecords.filter((record) => record.status === 'completed').slice(0, 6),
)

const complete = (id: string, title: string) => {
  if (game.completePenalty(id)) emit('notify', `惩罚挑战「${title}」已完成`)
}

const evaluate = () => {
  const before = game.pendingPenalties.length
  game.evaluatePenalties()
  const added = game.pendingPenalties.length - before
  emit('notify', added ? `发现 ${added} 条新的惩罚挑战` : '当前没有遗漏的新惩罚')
}
</script>

<template>
  <div class="penalty-center">
    <section class="penalty-banner">
      <div class="penalty-banner-icon"><ShieldAlert :size="28" /></div>
      <div><p>待完成惩罚</p><strong>{{ game.pendingPenalties.length }}</strong><span>项挑战等待处理</span></div>
      <div class="penalty-banner-copy">
        <AlertTriangle :size="18" />
        <p>周期任务漏做、习惯次数不足或一次任务超时后自动生成。</p>
      </div>
      <button class="penalty-check-button" @click="evaluate"><RefreshCw :size="15" />检查规则</button>
    </section>

    <section class="pending-penalties">
      <div class="section-title-row">
        <div><p class="eyebrow">PENDING CHALLENGES</p><h2>待完成惩罚</h2></div>
        <span class="soft-badge">{{ game.pendingPenalties.length }} 项</span>
      </div>
      <div v-if="game.pendingPenalties.length" class="penalty-record-list">
        <article v-for="record in game.pendingPenalties" :key="record.id" class="penalty-record-card">
          <span class="penalty-record-icon">{{ record.penaltyIcon }}</span>
          <div class="penalty-record-copy">
            <p><Clock3 :size="13" />{{ record.sourceDate }} 触发</p>
            <h3>{{ record.penaltyTitle }}</h3>
            <span>来源：{{ record.taskTitle }}</span>
            <small>{{ record.reason }}</small>
          </div>
          <button class="btn penalty-complete-button" @click="complete(record.id, record.penaltyTitle)"><Check :size="16" />完成惩罚</button>
        </article>
      </div>
      <div v-else class="penalty-empty">
        <CheckCircle2 :size="30" /><h3>没有待完成的惩罚</h3><p>计划执行得很好，继续保持当前节奏。</p>
      </div>
    </section>

    <section class="penalty-library-section">
      <div class="section-title-row"><div><p class="eyebrow">PENALTY POOL</p><h2>惩罚内容池</h2></div><span class="section-hint">任务可指定其中一项，也可以随机抽取</span></div>
      <div class="penalty-preset-grid">
        <article v-for="penalty in game.penalties" :key="penalty.id" class="penalty-preset-card" :class="{ disabled: !penalty.enabled }">
          <span>{{ penalty.icon }}</span>
          <div><h3>{{ penalty.title }}</h3><p>{{ penalty.description }}</p></div>
          <label><input :checked="penalty.enabled" type="checkbox" class="toggle toggle-error" @change="game.setPenaltyEnabled(penalty.id, ($event.target as HTMLInputElement).checked)" /><small>{{ penalty.enabled ? '启用' : '停用' }}</small></label>
        </article>
      </div>
    </section>

    <section v-if="completedRecords.length" class="penalty-history-section">
      <div class="section-title-row"><div><p class="eyebrow">COMPLETED</p><h2>已完成惩罚</h2></div></div>
      <div class="penalty-history-list">
        <article v-for="record in completedRecords" :key="record.id"><span>{{ record.penaltyIcon }}</span><div><strong>{{ record.penaltyTitle }}</strong><small>{{ record.taskTitle }}</small></div><CheckCircle2 :size="17" /></article>
      </div>
    </section>
  </div>
</template>
