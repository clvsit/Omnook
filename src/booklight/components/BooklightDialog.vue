<script setup>
import { ref, watchEffect } from 'vue'

const props = defineProps({
  open: Boolean,
  dismissible: { type: Boolean, default: true },
})
const emit = defineEmits(['dismiss'])
const dialog = ref(null)

watchEffect(() => {
  const element = dialog.value
  if (!element) return
  if (props.open && !element.open) element.showModal()
  if (!props.open && element.open) element.close()
}, { flush: 'post' })

function dismiss() {
  if (props.dismissible) emit('dismiss')
}
</script>

<template>
  <dialog ref="dialog" class="modal booklight-dialog" @cancel.prevent="dismiss">
    <slot />
    <div class="modal-backdrop" aria-hidden="true" @click="dismiss"></div>
  </dialog>
</template>

<style scoped>
.booklight-dialog > :deep(.modal-box) {
  max-height: var(--booklight-dialog-max-height, calc(100dvh - 2rem));
}

</style>
