<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  CalendarCheck2,
  CheckCheck,
  ChevronRight,
  ClipboardList,
  Coins,
  Flame,
  Gift,
  MoonStar,
  NotebookPen,
  Settings,
} from '@lucide/vue'

import { levelTitle } from '@/quest/constants/game'
import { connectBackend } from '@/quest/api/sync'
import { useGameStore } from '@/quest/stores/game'

const route = useRoute()
const game = useGameStore()

onMounted(() => connectBackend(game))

const mainNav = [
  { to: '/plan-todo/today', label: '今日冒险', icon: CalendarCheck2 },
  { to: '/plan-todo/tasks', label: '全部任务', icon: ClipboardList },
  { to: '/plan-todo/history', label: '完成记录', icon: CheckCheck },
  { to: '/plan-todo/rewards', label: '奖惩中心', icon: Gift },
]

const secondaryNav = [
  { to: '/plan-todo/review', label: '每日复盘', icon: NotebookPen },
  { to: '/plan-todo/settings', label: '设置与数据', icon: Settings },
]

const activePath = computed(() => route.path)
</script>

<template>
  <div class="app-frame">
    <aside class="app-sidebar">
      <RouterLink class="brand" to="/plan-todo/today" aria-label="QuestDay 今日冒险">
        <span class="brand-rune">Q</span>
        <span class="brand-copy">
          <strong>QuestDay</strong>
          <small>LOCAL ADVENTURE</small>
        </span>
      </RouterLink>

      <nav class="sidebar-nav" aria-label="主要导航">
        <p class="nav-label">冒险手册</p>
        <RouterLink
          v-for="item in mainNav"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ active: activePath === item.to }"
        >
          <component :is="item.icon" :size="18" :stroke-width="1.8" />
          <span>{{ item.label }}</span>
          <ChevronRight class="nav-arrow" :size="14" />
        </RouterLink>

        <p class="nav-label secondary-label">旅人营地</p>
        <RouterLink
          v-for="item in secondaryNav"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ active: activePath === item.to }"
        >
          <component :is="item.icon" :size="18" :stroke-width="1.8" />
          <span>{{ item.label }}</span>
          <ChevronRight class="nav-arrow" :size="14" />
        </RouterLink>
      </nav>

      <div class="sidebar-player">
        <div class="avatar-mini">🧙</div>
        <div class="sidebar-player-copy">
          <strong>{{ game.player.nickname }}</strong>
          <span>Lv.{{ game.progress.level }} · {{ levelTitle(game.progress.level) }}</span>
        </div>
        <div class="mini-xp"><span :style="{ width: `${game.progress.percentage}%` }"></span></div>
      </div>

      <div class="streak-strip">
        <Flame :size="18" fill="currentColor" />
        <div><strong>{{ game.player.currentStreak }} 天</strong><small>连续行动中</small></div>
        <span>最佳 {{ game.player.longestStreak }}</span>
      </div>
    </aside>

    <div class="app-main">
      <header class="app-topbar">
        <RouterLink class="mobile-brand" to="/plan-todo/today"><span>Q</span> QuestDay</RouterLink>
        <div class="topbar-spacer"></div>
        <button class="quiet-icon" aria-label="切换主题" title="夜间主题将在后续版本开放">
          <MoonStar :size="18" />
        </button>
        <div class="coin-pill"><Coins :size="16" /><strong>{{ game.player.coins }}</strong><span>金币</span></div>
        <div class="level-pill"><span>LV.</span><strong>{{ game.progress.level }}</strong></div>
        <div class="topbar-xp">
          <div><span>成长进度</span><strong>{{ game.progress.current }} / {{ game.progress.needed }} XP</strong></div>
          <progress class="progress progress-success" :value="game.progress.current" :max="game.progress.needed"></progress>
        </div>
      </header>

      <main class="page-container">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>

    <nav class="mobile-nav" aria-label="移动端导航">
      <RouterLink
        v-for="item in mainNav"
        :key="item.to"
        :to="item.to"
        :class="{ active: activePath === item.to }"
      >
        <component :is="item.icon" :size="19" />
        <span>{{ item.label.slice(0, 2) }}</span>
      </RouterLink>
    </nav>
  </div>
</template>
