<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { promptValueError, settleAppDialog, subscribeAppDialog } from '../composables/appDialog.js'

const request = ref(null)
const dialogEl = ref(null)
const inputEl = ref(null)
const confirmEl = ref(null)
let previousFocus = null
let unsubscribe = () => {}

onMounted(() => {
  unsubscribe = subscribeAppDialog((next) => {
    if (next && request.value?.id !== next.id) previousFocus = document.activeElement
    if (!next && request.value) {
      const back = previousFocus
      previousFocus = null
      nextTick(() => {
        if (back && document.contains(back)) back.focus()
      })
    }
    request.value = next
  })
  window.addEventListener('keydown', onKeydown, true)
})

onBeforeUnmount(() => {
  unsubscribe()
  window.removeEventListener('keydown', onKeydown, true)
})

watch(request, async (next) => {
  if (!next) return
  await nextTick()
  const field = next.mode === 'prompt' ? inputEl.value : confirmEl.value
  field?.focus()
})

function focusable() {
  const root = dialogEl.value
  if (!root) return []
  return [...root.querySelectorAll('button, input, textarea')].filter((element) => !element.disabled)
}

function onKeydown(event) {
  if (!request.value) return
  if (event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    dismiss()
    return
  }
  if (event.key !== 'Tab') return
  const items = focusable()
  if (!items.length) return
  const first = items[0]
  const last = items[items.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

function dismiss() {
  const current = request.value
  if (!current) return
  if (current.mode === 'alert') {
    settleAppDialog(current.id, { confirmed: true, value: '' })
    return
  }
  settleAppDialog(current.id, { confirmed: false, value: '' })
}

function confirm() {
  const current = request.value
  if (!current) return
  if (current.mode === 'prompt') {
    const error = promptValueError(current)
    current.error = error
    if (error) {
      inputEl.value?.focus()
      return
    }
    settleAppDialog(current.id, { confirmed: true, value: current.value.trim() })
    return
  }
  settleAppDialog(current.id, { confirmed: true, value: '' })
}
</script>

<template>
  <div v-if="request" class="app-dialog-mask" @mousedown.self="dismiss">
    <form
      ref="dialogEl"
      class="app-dialog"
      :class="'is-' + request.tone"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="'app-dialog-title-' + request.id"
      @submit.prevent="confirm"
    >
      <h2 :id="'app-dialog-title-' + request.id">{{ request.title }}</h2>
      <p v-if="request.message">{{ request.message }}</p>
      <label v-if="request.mode === 'prompt'" class="app-dialog-field">
        <span v-if="request.inputLabel">{{ request.inputLabel }}</span>
        <input
          ref="inputEl"
          v-model="request.value"
          type="text"
          :maxlength="request.maxLength || undefined"
          :placeholder="request.placeholder"
          :aria-invalid="request.error ? 'true' : 'false'"
          @input="request.error = ''"
        />
      </label>
      <p v-if="request.error" class="app-dialog-error" role="alert">{{ request.error }}</p>
      <div class="app-dialog-actions">
        <button v-if="request.mode !== 'alert'" type="button" @click="dismiss">{{ request.cancelText }}</button>
        <button ref="confirmEl" type="submit" class="app-dialog-confirm">{{ request.confirmText }}</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.app-dialog-mask {
  position: fixed;
  inset: 0;
  z-index: 100000;
  display: grid;
  place-items: center;
  padding: 20px;
  background: #18251b70;
}

.app-dialog {
  display: flex;
  flex-direction: column;
  gap: 14px;
  width: min(440px, 100%);
  padding: 22px;
  border-radius: 12px;
  background: #faf9f4;
  color: #294a34;
  box-shadow: 0 18px 40px rgb(24 37 27 / 22%);
}

.app-dialog h2 {
  font-size: 18px;
  font-weight: 650;
  line-height: 1.4;
}

.app-dialog p {
  color: #3e5144;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.app-dialog-field {
  display: grid;
  gap: 6px;
  font-size: 13px;
  font-weight: 650;
}

.app-dialog-field input {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #cbd5c1;
  border-radius: 8px;
  background: white;
  color: #26342a;
  font: 15px/1.5 "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  font-weight: 500;
}

.app-dialog-field input:focus {
  border-color: #54754b;
  outline: 2px solid #54754b55;
  outline-offset: 1px;
}

.app-dialog-error {
  color: #9f3a32;
  font-size: 13px;
}

.app-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.app-dialog button {
  padding: 8px 16px;
  border: 1px solid #a8b69b;
  border-radius: 8px;
  background: white;
  color: #294a34;
  font-size: 14px;
  font-weight: 650;
}

.app-dialog button:focus-visible {
  outline: 2px solid #54754b;
  outline-offset: 2px;
}

.app-dialog-confirm {
  background: #34563e;
  border-color: #34563e;
  color: white;
}

.app-dialog.is-danger .app-dialog-confirm {
  background: #9f3a32;
  border-color: #9f3a32;
}
</style>
