<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { CalendarDays, CheckCircle2, CloudSun, Coins, FileText, Save, Sparkles } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import { useGameStore } from '@/quest/stores/game'
import { formatLongDate, localDateKey } from '@/quest/utils/date'

const game = useGameStore()
const selectedDate = reactive({ value: localDateKey() })
const form = reactive({ wins: '', blockers: '', tomorrowFocus: '', notes: '' })
const saved = reactive({ visible: false })

const dayEvents = computed(() => game.events.filter((event) => event.localDate === selectedDate.value))
const dayXp = computed(() => dayEvents.value.reduce((sum, event) => sum + event.xpDelta, 0))
const dayCoins = computed(() => dayEvents.value.reduce((sum, event) => sum + Math.max(0, event.coinDelta), 0))

watch(
  () => selectedDate.value,
  (date) => {
    const review = game.reviews[date]
    Object.assign(form, review ?? { wins: '', blockers: '', tomorrowFocus: '', notes: '' })
  },
  { immediate: true },
)

const save = () => {
  game.saveReview({ date: selectedDate.value, ...form })
  saved.visible = true
  window.setTimeout(() => (saved.visible = false), 2200)
}
</script>

<template>
  <div>
    <PageHeader eyebrow="CAMPFIRE NOTES" title="每日复盘" description="在一天结束前停一会儿，把经历过的路变成下一次出发的地图。">
      <label class="date-control"><CalendarDays :size="16" /><input v-model="selectedDate.value" type="date" /></label>
    </PageHeader>

    <div class="review-layout">
      <section class="review-editor content-panel">
        <div class="review-date-heading"><span><CloudSun :size="22" /></span><div><p>{{ formatLongDate(new Date(`${selectedDate.value}T12:00:00`)) }}</p><h2>今天的冒险笔记</h2></div></div>
        <form @submit.prevent="save">
          <label class="review-field"><span><Sparkles :size="16" />今天做得好的事</span><textarea v-model="form.wins" placeholder="哪怕只是一件很小的事……"></textarea></label>
          <label class="review-field"><span><FileText :size="16" />遇到的阻碍</span><textarea v-model="form.blockers" placeholder="什么让行动变得困难？"></textarea></label>
          <label class="review-field"><span><CheckCircle2 :size="16" />明天最重要的事</span><textarea v-model="form.tomorrowFocus" placeholder="如果明天只推进一件事，会是什么？"></textarea></label>
          <label class="review-field"><span>✎ 自由记录</span><textarea v-model="form.notes" class="large" placeholder="支持 Markdown。写下任何想留下的想法……"></textarea></label>
          <div class="review-actions"><span>内容暂存于本地前端，接入后端后将生成 Markdown 文件。</span><button class="btn quest-primary"><Save :size="16" />保存复盘</button></div>
        </form>
      </section>

      <aside class="review-summary">
        <article class="day-summary-card">
          <p class="eyebrow">DAY SUMMARY</p><h2>今日小结</h2>
          <div class="summary-ring" :style="{ '--value': `${Math.min(100, dayEvents.length * 20)}%` }"><strong>{{ dayEvents.filter((e) => e.xpDelta > 0).length }}</strong><span>次行动</span></div>
          <div class="summary-stats"><div><Sparkles :size="16" /><strong>{{ dayXp }}</strong><span>经验</span></div><div><Coins :size="16" /><strong>{{ dayCoins }}</strong><span>金币</span></div></div>
        </article>
        <article class="reflection-tip"><span>“</span><p>复盘不是为了评价过去的自己，而是为了更温柔地理解下一步。</p></article>
      </aside>
    </div>
    <Transition name="toast"><div v-if="saved.visible" class="toast-banner"><CheckCircle2 :size="16" />今天的冒险笔记已保存</div></Transition>
  </div>
</template>
