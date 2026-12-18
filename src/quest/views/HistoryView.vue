<script setup lang="ts">
import { computed } from 'vue'
import { Check, Coins, Flame, Gift, RotateCcw, Sparkles, TrendingUp } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import { useGameStore } from '@/quest/stores/game'
import { localDateKey, relativeDay } from '@/quest/utils/date'

const game = useGameStore()

const lastSevenDays = computed(() => {
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date()
    date.setDate(date.getDate() - (6 - index))
    const key = localDateKey(date)
    const events = game.events.filter((event) => event.localDate === key && event.xpDelta > 0)
    return {
      key,
      label: new Intl.DateTimeFormat('zh-CN', { weekday: 'short' }).format(date),
      count: events.length,
      xp: events.reduce((sum, event) => sum + event.xpDelta, 0),
    }
  })
})

const maxCount = computed(() => Math.max(1, ...lastSevenDays.value.map((day) => day.count)))
const weekEvents = computed(() => game.events.filter((event) => lastSevenDays.value.some((day) => day.key === event.localDate)))
const weekXp = computed(() => weekEvents.value.reduce((sum, event) => sum + event.xpDelta, 0))
const weekCoins = computed(() => weekEvents.value.reduce((sum, event) => sum + Math.max(0, event.coinDelta), 0))

const groupedEvents = computed(() => {
  const groups = new Map<string, typeof game.events>()
  game.events.forEach((event) => {
    const existing = groups.get(event.localDate) ?? []
    existing.push(event)
    groups.set(event.localDate, existing)
  })
  return Array.from(groups.entries()).sort(([a], [b]) => b.localeCompare(a))
})

const eventIcon = (type: string) => {
  if (type === 'reward_redeemed') return Gift
  if (type === 'task_uncompleted') return RotateCcw
  if (type === 'habit_checked') return Sparkles
  return Check
}
</script>

<template>
  <div>
    <PageHeader eyebrow="ADVENTURE RECORDS" title="完成记录" description="回头看看，你已经比想象中走得更远。" />

    <section class="history-overview">
      <div class="history-metrics">
        <article><span><TrendingUp :size="18" /></span><div><strong>{{ weekEvents.filter((e) => e.xpDelta > 0).length }}</strong><small>近 7 天行动</small></div></article>
        <article><span><Sparkles :size="18" /></span><div><strong>{{ weekXp }}</strong><small>获得经验</small></div></article>
        <article><span><Coins :size="18" /></span><div><strong>{{ weekCoins }}</strong><small>获得金币</small></div></article>
        <article><span><Flame :size="18" /></span><div><strong>{{ game.player.currentStreak }} 天</strong><small>连续行动</small></div></article>
      </div>

      <article class="activity-chart content-panel">
        <header><div><p class="eyebrow">LAST 7 DAYS</p><h2>一周行动节奏</h2></div><span>每根柱代表当天有效行动</span></header>
        <div class="bar-chart">
          <div v-for="day in lastSevenDays" :key="day.key" class="bar-column" :class="{ today: day.key === game.today }">
            <span class="bar-value">{{ day.count || '' }}</span>
            <div class="bar-track"><i :style="{ height: `${Math.max(day.count ? 18 : 3, (day.count / maxCount) * 100)}%` }"></i></div>
            <strong>{{ day.label }}</strong>
          </div>
        </div>
      </article>
    </section>

    <section class="timeline-section">
      <div class="section-title-row"><div><p class="eyebrow">TIMELINE</p><h2>冒险足迹</h2></div><span class="soft-badge">共 {{ game.events.length }} 条记录</span></div>
      <div class="timeline-list">
        <div v-for="[date, events] in groupedEvents" :key="date" class="timeline-day">
          <div class="timeline-date"><strong>{{ relativeDay(date) }}</strong><span>{{ date }}</span></div>
          <div class="timeline-events">
            <article v-for="event in events" :key="event.id" class="timeline-event" :class="event.type">
              <span class="event-icon"><component :is="eventIcon(event.type)" :size="16" /></span>
              <div><strong>{{ event.title }}</strong><p>{{ event.detail }} · {{ new Date(event.occurredAt).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }}</p></div>
              <div class="event-delta">
                <span v-if="event.xpDelta" :class="{ negative: event.xpDelta < 0 }">{{ event.xpDelta > 0 ? '+' : '' }}{{ event.xpDelta }} XP</span>
                <span v-if="event.coinDelta" class="coins" :class="{ negative: event.coinDelta < 0 }">{{ event.coinDelta > 0 ? '+' : '' }}{{ event.coinDelta }} 金币</span>
              </div>
            </article>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
