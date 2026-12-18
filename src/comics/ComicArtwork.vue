<template>
  <div>
    <div v-if="image && !unavailable" class="relative mx-auto w-fit max-w-full leading-none">
      <img
        :key="comicImageUrl(image, quality)"
        :src="comicImageUrl(image, quality)"
        :alt="label"
        :loading="eager ? 'eager' : 'lazy'"
        decoding="async"
        class="block h-auto max-w-full"
        @load="$emit('settled')"
        @error="onError"
      />
      <svg v-if="regions.length" aria-hidden="true" class="pointer-events-none absolute inset-0 size-full" viewBox="0 0 1 1" preserveAspectRatio="none">
        <polygon
          v-for="(region, index) in regions"
          :key="index"
          :points="region.map(pair => pair.join(',')).join(' ')"
          fill="#0f766e"
          fill-opacity=".2"
          stroke="#2dd4bf"
          stroke-width="2.5"
          vector-effect="non-scaling-stroke"
        />
      </svg>
    </div>
    <div v-else class="grid min-h-40 place-content-center rounded-lg bg-base-200 p-5 text-center opacity-75">无法加载{{ label }}</div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { comicImageUrl } from './comicImages.js'

const props = defineProps({
  image: Object,
  label: { type: String, required: true },
  quality: { type: String, default: 'preview' },
  regions: { type: Array, default: () => [] },
  eager: Boolean,
})
const unavailable = ref(false)
const emit = defineEmits(['settled', 'unavailable'])
watch(() => [props.image?.id, props.image?.imageVersion, props.quality], () => { unavailable.value = false })

function onError() {
  unavailable.value = true
  emit('unavailable')
  emit('settled')
}
</script>
