<template>
  <nav class="mx-auto flex max-w-[1440px] gap-2 overflow-x-auto px-4 pt-4 sm:px-5 lg:px-10" aria-label="阅读工作区">
    <RouterLink v-for="item in [{ name: 'library', label: '书房与待读' }, { name: 'booklight-notes', label: '笔记与复习' }, { name: 'booklight-topics', label: '专题阅读' }, { name: 'booklight-sources', label: '在线来源' }]" :key="item.name" :to="{ name: item.name }" class="btn btn-ghost btn-sm shrink-0 rounded-full" exact-active-class="bg-primary/10 text-primary">{{ item.label }}</RouterLink>
  </nav>
</template>
