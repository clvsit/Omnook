<script setup>
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { Moon, Search, Sun, Trophy, Upload } from '@lucide/vue'
import BrandMark from './BrandMark.vue'
import { useAchievementsStore } from '../stores/achievements'

defineProps({ theme: String, search: String, showUpload: { type: Boolean, default: true } })
defineEmits(['toggle-theme', 'open-upload', 'update:search'])
const achievements = useAchievementsStore()
const { summary } = storeToRefs(achievements)
const hasUnseen = computed(() => summary.value?.items.some((item) => item.unlocked && !item.seen_at))
</script>

<template>
  <header class="sticky top-0 z-30 border-b border-base-300/70 bg-base-100/88 backdrop-blur-xl">
    <div class="mx-auto flex h-18 max-w-[1440px] items-center gap-2 px-4 sm:gap-4 sm:px-5 lg:px-10">
      <BrandMark />
      <div v-if="search !== undefined" class="ml-auto hidden w-full max-w-sm md:block">
        <label class="input input-ghost h-10 w-full rounded-full bg-base-200/65 focus-within:bg-base-200">
          <Search :size="17" class="opacity-45" />
          <input
            :value="search"
            type="search"
            aria-label="搜索书名或作者"
            placeholder="搜索书名或作者"
            class="text-sm"
            @input="$emit('update:search', $event.target.value)"
          />
        </label>
      </div>
      <RouterLink :to="{ name: 'achievements' }" class="btn btn-ghost btn-sm relative h-10 rounded-full px-3" :class="search === undefined ? 'ml-auto' : 'ml-auto md:ml-0'" active-class="bg-primary/10 text-primary" aria-label="微光档案">
        <Trophy :size="17" />
        <span class="hidden lg:inline">微光档案</span>
        <span v-if="hasUnseen" class="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-primary" aria-label="有新成就"></span>
      </RouterLink>
      <button v-if="showUpload" class="btn btn-primary btn-sm h-10 rounded-full px-3 sm:px-4" aria-label="添加内容" @click="$emit('open-upload')">
        <Upload :size="16" />
        <span class="hidden sm:inline">添加内容</span>
      </button>
      <button class="btn btn-ghost btn-circle btn-sm" aria-label="切换主题" @click="$emit('toggle-theme')">
        <Sun v-if="theme === 'booknight'" :size="18" />
        <Moon v-else :size="18" />
      </button>
    </div>
  </header>
</template>
