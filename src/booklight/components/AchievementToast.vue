<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Sparkles, Trophy, X } from '@lucide/vue'
import { useAchievementsStore } from '../stores/achievements'

const achievements = useAchievementsStore()
const visible = ref(false)
const unlocked = ref([])
const acknowledged = new Set()
let pollTimer
let hideTimer
let polling = false

async function dismiss() {
  clearTimeout(hideTimer)
  const items = [...unlocked.value]
  visible.value = false
  unlocked.value = []
  items.forEach((item) => acknowledged.add(item.key))
  await Promise.allSettled(items.map((item) => achievements.markSeen(item.key)))
}

async function poll() {
  if (polling || visible.value || document.visibilityState === 'hidden') return
  polling = true
  try {
    const summary = await achievements.load({ force: true })
    const unseen = summary.items.filter((item) => item.unlocked && !item.seen_at && !acknowledged.has(item.key))
    if (unseen.length) {
      unseen.forEach((item) => acknowledged.add(item.key))
      unlocked.value = unseen
      visible.value = true
      hideTimer = setTimeout(dismiss, 3500)
    }
  } catch {
    // 后端不可用时保持安静，下一轮自动重试。
  } finally {
    polling = false
  }
}

onMounted(() => {
  poll()
  pollTimer = setInterval(poll, 4500)
})
onBeforeUnmount(() => {
  clearInterval(pollTimer)
  clearTimeout(hideTimer)
})
</script>

<template>
  <Transition name="achievement-toast">
    <aside
      v-if="visible"
      class="fixed bottom-5 right-4 z-[80] w-[calc(100%-2rem)] max-w-sm rounded-2xl border border-primary/20 bg-base-100/95 p-4 shadow-2xl backdrop-blur-xl sm:right-6"
      role="status"
      aria-live="polite"
    >
      <div class="flex items-start gap-3">
        <span class="grid size-11 shrink-0 place-items-center rounded-full bg-primary/12 text-primary"><Sparkles :size="20" /></span>
        <div class="min-w-0 flex-1">
          <p class="text-[11px] font-semibold tracking-[0.15em] text-primary">微光已点亮</p>
          <h2 class="mt-1 font-serif text-lg font-semibold">
            {{ unlocked.length === 1 ? unlocked[0].name : `点亮了 ${unlocked.length} 项新成就` }}
          </h2>
          <p class="mt-1 line-clamp-2 text-xs leading-5 text-base-content/50">
            {{ unlocked.length === 1 ? unlocked[0].description : '阅读留下的每一点光，都已替你收藏。' }}
          </p>
          <RouterLink :to="{ name: 'achievements' }" class="btn btn-ghost btn-xs mt-2 -ml-2 rounded-full text-primary" @click="dismiss">
            <Trophy :size="13" /> 查看微光档案
          </RouterLink>
        </div>
        <button class="btn btn-ghost btn-circle btn-xs" aria-label="关闭成就提示" @click="dismiss"><X :size="14" /></button>
      </div>
    </aside>
  </Transition>
</template>

<style scoped>
.achievement-toast-enter-active,
.achievement-toast-leave-active { transition: opacity .22s ease, transform .22s ease; }
.achievement-toast-enter-from,
.achievement-toast-leave-to { opacity: 0; transform: translateY(12px); }
@media (prefers-reduced-motion: reduce) {
  .achievement-toast-enter-active,
  .achievement-toast-leave-active { transition: none; }
}
</style>
