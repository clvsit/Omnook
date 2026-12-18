<template>
  <header class="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
    <div>
      <div class="mb-2 flex items-center gap-2 text-sm font-bold tracking-[0.12em] text-indigo-600">
        <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-100">
          <slot name="icon" />
        </span>
        {{ eyebrow }}
      </div>
      <h1 class="text-3xl font-bold tracking-tight text-slate-900 md:text-4xl">{{ title }}</h1>
      <p class="mt-2 text-sm text-slate-500 md:text-base">{{ description }}</p>
    </div>

    <div class="flex flex-col gap-3 sm:flex-row sm:items-stretch">
      <slot name="actions" />
      <div class="grid grid-cols-3 gap-2">
        <div
          v-for="stat in stats"
          :key="stat.label"
          class="rounded-2xl border border-white/80 bg-white/75 px-4 py-2.5 shadow-sm backdrop-blur sm:min-w-24"
        >
          <p class="text-lg font-bold text-slate-800">{{ stat.value }}</p>
          <p class="text-[11px] text-slate-400">{{ stat.label }}</p>
        </div>
      </div>
    </div>
  </header>
</template>

<script setup>
defineProps({
  eyebrow: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, required: true },
  stats: { type: Array, default: () => [] },
})
</script>
