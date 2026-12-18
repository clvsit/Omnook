<script setup>
import { computed } from 'vue'

const props = defineProps({ book: { type: Object, required: true }, size: { type: String, default: 'md' } })
const covers = ['jade', 'clay', 'night', 'sun']
const compact = computed(() => ['xs', 'sm'].includes(props.size))
const cover = computed(() => {
  if (props.book.cover) return props.book.cover
  const hash = String(props.book.id || props.book.title).split('').reduce((sum, char) => sum + char.charCodeAt(0), 0)
  return covers[hash % covers.length]
})
</script>

<template>
  <div class="book-cover isolate" :class="[`cover-${cover}`, `book-cover-${size}`]">
    <img v-if="book.cover_path" :src="book.cover_path" :alt="`${book.title}封面`" class="absolute inset-0 h-full w-full object-cover" />
    <div v-else-if="compact" class="flex h-full items-end p-2">
      <span class="line-clamp-3 min-w-0 text-xs leading-tight wrap-break-word">{{ book.title }}</span>
    </div>
    <div v-else class="relative z-10 flex h-full flex-col justify-between gap-2 p-3 sm:p-5">
      <span aria-hidden="true" class="text-[0.6rem] tracking-[0.26em] opacity-70">BOOKLIGHT</span>
      <div>
        <div class="mb-3 h-px w-7 bg-current opacity-50"></div>
        <span class="book-cover-title line-clamp-3 wrap-break-word">{{ book.title }}</span>
        <p class="mt-2 truncate text-xs tracking-widest opacity-80">{{ book.author }}</p>
      </div>
      <span aria-hidden="true" class="text-right font-serif text-[0.62rem] opacity-70">私人藏书</span>
    </div>
  </div>
</template>
