<template>
  <div class="bm-folder-node">
    <div
      class="bm-folder"
      :class="{ 'is-active': selectedId === folder.id }"
      :style="{ paddingLeft: `${8 + depth * 14}px` }"
      @click="$emit('select', folder.id)"
    >
      <button
        v-if="hasChildren"
        type="button"
        class="bm-tree-toggle"
        :class="{ 'is-open': expanded }"
        title="展开或折叠"
        @click.stop="expanded = !expanded"
      >
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="bm-tree-spacer"></span>
      <svg class="bm-folder-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
        <path stroke-linecap="round" stroke-linejoin="round" d="M3 7v11a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-7l-2-3H5a2 2 0 0 0-2 2z" />
      </svg>
      <span class="bm-folder-name">{{ folder.name }}</span>
      <div class="bm-folder-actions">
        <button type="button" title="添加子目录" @click.stop="$emit('add-child', folder.id)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
          </svg>
        </button>
        <button type="button" title="重命名" @click.stop="$emit('rename', folder.id)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
        </button>
        <button type="button" class="is-danger" title="删除" @click.stop="$emit('delete', folder.id)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
          </svg>
        </button>
      </div>
    </div>
    <div v-if="expanded && hasChildren">
      <BookmarkFolderNode
        v-for="child in children"
        :key="child.id"
        :folder="child"
        :depth="depth + 1"
        :selected-id="selectedId"
        :all-folders="allFolders"
        @select="$emit('select', $event)"
        @add-child="$emit('add-child', $event)"
        @delete="$emit('delete', $event)"
        @rename="$emit('rename', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  folder: { type: Object, required: true },
  depth: { type: Number, default: 0 },
  selectedId: { type: String, default: null },
  allFolders: { type: Array, default: () => [] }
})

defineEmits(['select', 'add-child', 'rename', 'delete'])

const expanded = ref(true)
const children = computed(() => props.allFolders.filter(f => f.parentId === props.folder.id))
const hasChildren = computed(() => children.value.length > 0)
</script>

<style scoped>
.bm-folder {
  position: relative;
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 40px;
  margin-bottom: 2px;
  padding-top: 6px;
  padding-bottom: 6px;
  padding-right: 8px;
  border-radius: 6px;
  cursor: pointer;
}
.bm-folder:hover { background: #fffefb; }
.bm-folder.is-active { background: #fffefb; box-shadow: inset 0 0 0 2px #456748; }
.bm-tree-toggle, .bm-tree-spacer { width: 16px; height: 16px; flex-shrink: 0; }
.bm-tree-toggle { display: grid; place-items: center; color: #747b6d; }
.bm-tree-toggle.is-open { transform: rotate(90deg); }
.bm-tree-toggle svg { width: 12px; height: 12px; }
.bm-folder-icon { width: 16px; height: 16px; flex-shrink: 0; color: #747b6d; }
.bm-folder-name { min-width: 0; flex: 1; overflow: hidden; color: #414c3c; font-size: 14px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.bm-folder-actions { display: flex; gap: 1px; opacity: 0; }
.bm-folder:hover .bm-folder-actions, .bm-folder:focus-within .bm-folder-actions, .bm-folder.is-active .bm-folder-actions { opacity: 1; background: #fffefb; }
.bm-folder-actions button { display: grid; place-items: center; width: 22px; height: 22px; border-radius: 5px; color: #747b6d; }
.bm-folder-actions svg { width: 13px; height: 13px; }
.bm-folder-actions button:hover { background: #e7ebe0; color: #34563e; }
.bm-folder-actions .is-danger:hover { background: #f8e8e4; color: #a54435; }
@media (hover: none) { .bm-folder-actions { opacity: 1; } }
</style>
