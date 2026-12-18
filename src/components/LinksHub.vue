<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Link } from '@lucide/vue'
import { useLinks } from '../composables/useLinks.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'

const hub = ref(null)
useVisualHeight(hub)
const { ready, error, activityError, status, load, flush, sync } = useLinks()
function retry() { (ready.value ? flush() : load()).catch(() => {}) }
let timer
function visibility() {
  if (document.hidden) flush().catch(() => {})
  else sync()
}
onMounted(() => {
  if (ready.value) sync()
  else load().catch(() => {})
  timer = window.setInterval(sync, 10000)
  window.addEventListener('focus', sync)
  window.addEventListener('pagehide', flush)
  document.addEventListener('visibilitychange', visibility)
})
onBeforeUnmount(() => {
  window.clearInterval(timer)
  window.removeEventListener('focus', sync)
  window.removeEventListener('pagehide', flush)
  document.removeEventListener('visibilitychange', visibility)
  flush().catch(() => {})
})
</script>

<template>
  <div ref="hub" class="links-hub">
    <header class="links-top">
      <div class="links-brand">
        <Link :size="20" />
        <span>链接</span>
        <span class="links-caption">常用网站与收藏</span>
      </div>
      <nav class="links-tabs" aria-label="链接视图">
        <RouterLink to="/links" exact-active-class="selected">快速访问</RouterLink>
        <RouterLink to="/links/all" exact-active-class="selected">全部收藏</RouterLink>
      </nav>
      <span class="links-status" role="status">{{ status }}</span>
    </header>
    <div v-if="error" class="links-error" role="alert">
      <span>{{ error }}</span>
      <button type="button" @click="retry">{{ ready ? '重试保存' : '重试加载' }}</button>
    </div>
    <div v-else-if="activityError" class="links-error" role="alert">
      <span>{{ activityError }}</span><button type="button" @click="sync">重试同步</button>
    </div>
    <div class="links-body">
      <RouterView v-if="ready" />
      <p v-else-if="!error" class="links-loading" role="status">正在加载链接库…</p>
    </div>
  </div>
</template>

<style scoped>
.links-hub {
  --ink: #202330;
  --muted: #686d7c;
  --line: #e6e7ed;
  display: flex;
  flex-direction: column;
  height: var(--visual-height, 100dvh);
  min-height: 560px;
  background: #f7f8fc;
  color: var(--ink);
}
.links-top {
  display: flex;
  align-items: center;
  gap: 22px;
  min-height: 72px;
  padding: 14px 24px;
  border-bottom: 1px solid var(--line);
}
.links-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 650;
  white-space: nowrap;
}
.links-brand svg { color: #4f46e5; }
.links-caption {
  padding-left: 14px;
  margin-left: 4px;
  border-left: 1px solid #d9dce6;
  color: var(--muted);
  font-size: 13px;
  font-weight: 400;
}
.links-tabs {
  display: flex;
  gap: 4px;
  padding: 3px;
  border-radius: 8px;
  background: #eaeaf3;
}
.links-tabs a {
  padding: 7px 14px;
  border-radius: 6px;
  color: #5d6273;
  font-size: 14px;
}
.links-tabs a.selected { background: #fff; color: #4338ca; font-weight: 600; box-shadow: 0 1px 2px #20233014; }
.links-tabs a:hover:not(.selected) { color: #202330; }
.links-status {
  margin-left: auto;
  color: var(--muted);
  font-size: 12px;
  white-space: nowrap;
}
.links-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 28px;
  background: #faf0db;
  color: #83522c;
  font-size: 14px;
}
.links-error button { color: #6a4320; text-decoration: underline; }
.links-body { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.links-body > :deep(*) { flex: 1; min-height: 0; }
.links-loading { padding: 48px 28px; color: var(--muted); }
.links-hub :is(a, button):focus-visible { outline: 2px solid #8178ed; outline-offset: 3px; }
@media (max-width: 900px) {
  .links-hub { height: max(560px, calc(var(--visual-height, 100dvh) - 64px)); }
  .links-top { gap: 12px; padding: 12px 16px; }
  .links-caption { display: none; }
}
@media (max-width: 640px) {
  .links-top { flex-wrap: wrap; row-gap: 6px; }
  .links-tabs a { padding-inline: 10px; }
  .links-status { margin-left: 0; }
}
</style>
