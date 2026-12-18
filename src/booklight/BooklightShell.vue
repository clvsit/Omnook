<script setup>
import { watch } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'

import AchievementToast from './components/AchievementToast.vue'
import { installGlobalErrorMonitoring, reportEvent } from './services/monitoring'
import { useAppStore } from './stores/app'
import './style.css'

installGlobalErrorMonitoring()

const route = useRoute()
const appStore = useAppStore()
const { theme } = storeToRefs(appStore)

watch(
  () => route.fullPath,
  () => reportEvent('page_view', { name: route.name, path: route.path }),
  { immediate: true },
)
</script>

<template>
  <div class="booklight-scope" :data-theme="theme">
    <RouterView :theme="theme" @toggle-theme="appStore.toggleTheme({ applyToDocument: false })" />
    <AchievementToast />
  </div>
</template>
