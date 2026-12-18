<script setup>
defineProps({ compact: Boolean })
</script>

<template>
  <RouterLink :to="{ name: 'library' }" class="group flex items-center gap-3" aria-label="返回我的书房">
    <span class="brand-mark" aria-hidden="true">
      <span class="brand-page"></span>
      <span class="brand-light"></span>
    </span>
    <span v-if="!compact" class="text-[1.05rem] font-semibold tracking-[0.12em] text-base-content">BOOKLIGHT</span>
  </RouterLink>
</template>
