<script setup>
import { storeToRefs } from 'pinia'
import { useAppStore } from './stores/app'
import AchievementToast from './components/AchievementToast.vue'

const appStore = useAppStore()
const { theme } = storeToRefs(appStore)
appStore.applyTheme()
</script>

<template>
  <div class="booklight-scope" :data-theme="theme">
    <RouterView :theme="theme" @toggle-theme="appStore.toggleTheme" />
    <AchievementToast />
  </div>
</template>
