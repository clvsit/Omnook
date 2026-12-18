<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Compartment, EditorState } from '@codemirror/state'
import { EditorView, keymap, placeholder } from '@codemirror/view'
import { defaultKeymap, history, historyKeymap, undo, redo } from '@codemirror/commands'
import { markdown } from '@codemirror/lang-markdown'

const props = defineProps({ modelValue: { type: String, default: '' }, disabled: Boolean })
const emit = defineEmits(['update:modelValue', 'save'])
const root = ref(null)
const editable = new Compartment()
let view
onMounted(() => {
  view = new EditorView({ parent: root.value, state: EditorState.create({
    doc: props.modelValue,
    extensions: [history(), markdown(), EditorView.lineWrapping,
      editable.of([EditorView.editable.of(!props.disabled), EditorState.readOnly.of(props.disabled)]),
      placeholder('在这里填写译文，也可以点击「AI 翻译并填入」。支持 Markdown。'),
      EditorView.contentAttributes.of({ 'aria-label': '译文编辑器', spellcheck: 'true' }),
      keymap.of([{ key: 'Mod-s', run: () => { emit('save'); return true } }, ...defaultKeymap, ...historyKeymap]),
      EditorView.updateListener.of(update => { if (update.docChanged) emit('update:modelValue', update.state.doc.toString()) }),
    ]
  }) })
})
watch(() => props.modelValue, text => {
  if (view && text !== view.state.doc.toString()) view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } })
})
watch(() => props.disabled, disabled => view?.dispatch({ effects: editable.reconfigure([EditorView.editable.of(!disabled), EditorState.readOnly.of(disabled)]) }))
onBeforeUnmount(() => view?.destroy())
defineExpose({ undo: () => view && undo(view), redo: () => view && redo(view), focus: () => view?.focus() })
</script>

<template><div ref="root" class="translation-code-editor"></div></template>

<style scoped>
.translation-code-editor { height: 100%; min-height: 0; }
.translation-code-editor :deep(.cm-editor) { height: 100%; background: transparent; color: inherit; font-size: 16px; }
.translation-code-editor :deep(.cm-scroller) { overflow: auto; font-family: "PingFang SC", "Microsoft YaHei", sans-serif; line-height: 1.9; }
.translation-code-editor :deep(.cm-content) { padding: 24px; min-height: 100%; caret-color: currentColor; }
.translation-code-editor :deep(.cm-line) { padding: 0; }
.translation-code-editor :deep(.cm-placeholder) { color: var(--translation-muted, #63705e); white-space: pre-wrap; }
.translation-code-editor :deep(.cm-focused) { outline: 2px solid #54754b; outline-offset: -2px; }
.translation-code-editor :deep(.cm-selectionBackground), .translation-code-editor :deep(.cm-focused .cm-selectionBackground) { background: #86a57440; }
</style>
