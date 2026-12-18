<template>
  <div class="im-folder-node">
    <div
      class="im-cat-item"
      :class="{ 'im-cat-active': selectedId === folder.id }"
      :style="{ paddingLeft: `${10 + depth * 14}px` }"
      @click="$emit('select', folder.id)"
      @keydown.enter.self="$emit('select', folder.id)"
      @keydown.space.prevent.self="$emit('select', folder.id)"
      tabindex="0"
      :aria-label="folder.name"
    >
      <button
        v-if="folder.children?.length"
        type="button"
        class="im-tree-toggle"
        :class="{ 'is-open': expanded }"
        title="展开/折叠"
        @click.stop="expanded = !expanded"
      >
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="im-tree-spacer"></span>
      <svg class="im-folder-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 7v11a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-7l-2-3H5a2 2 0 0 0-2 2z" /></svg>
      <div class="min-w-0 flex-1">
        <h3 class="im-cat-name">{{ folder.name }}</h3>
        <p class="im-cat-count">{{ folder.totalImageCount || 0 }} 张</p>
      </div>
      <div class="im-cat-actions">
        <button type="button" class="im-icon-btn" title="新建子目录" @click.stop="$emit('add-child', folder.id)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
          </svg>
        </button>
        <button type="button" class="im-icon-btn" title="编辑" @click.stop="$emit('edit', folder)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
        </button>
        <button type="button" class="im-icon-btn im-danger" title="删除目录" @click.stop="$emit('delete', folder)">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
          </svg>
        </button>
      </div>
    </div>
    <template v-if="expanded">
      <ImageFolderNode
        v-for="child in folder.children"
        :key="child.id"
        :folder="child"
        :depth="depth + 1"
        :selected-id="selectedId"
        @select="$emit('select', $event)"
        @add-child="$emit('add-child', $event)"
        @edit="$emit('edit', $event)"
        @delete="$emit('delete', $event)"
      />
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  folder: { type: Object, required: true },
  depth: { type: Number, default: 0 },
  selectedId: { type: String, default: null },
})

defineEmits(['select', 'add-child', 'edit', 'delete'])

const expanded = ref(true)
</script>

<style scoped>
.im-cat-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  margin-bottom: 3px;
  border: 1px solid transparent;
}
.im-cat-active {
  background: var(--im-active);
  color: var(--im-accent);
}
.im-tree-toggle, .im-tree-spacer { width: 16px; height: 16px; flex-shrink: 0; }
.im-tree-toggle {
  display: grid;
  place-items: center;
  color: var(--im-muted);
  transition: transform 0.15s ease;
}
.im-tree-toggle.is-open { transform: rotate(90deg); }
.im-tree-toggle svg { width: 12px; height: 12px; }
.im-cat-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.im-cat-name { font-size: 14px; font-weight: 600; color: inherit; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-cat-count { font-size: 12px; color: var(--im-muted); margin-top: 1px; }
.im-cat-actions { display: flex; gap: 2px; opacity: 0; }
.im-cat-item:hover .im-cat-actions, .im-cat-item:focus-within .im-cat-actions { opacity: 1; }
.im-icon-btn {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--im-muted);
}
.im-icon-btn svg { width: 13px; height: 13px; }
.im-icon-btn:hover { background: rgba(0, 0, 0, 0.06); color: #6b7280; }
.im-icon-btn.im-danger:hover { background: rgba(244, 63, 94, 0.1); color: #e11d48; }
.im-folder-icon { width: 18px; height: 18px; flex-shrink: 0; color: var(--im-muted); }
.im-cat-actions { position: absolute; right: 4px; background: transparent; border-radius: 5px; }
.im-cat-item { position: relative; min-height: 46px; }
.im-cat-item:not(.im-cat-active):hover { background: #f7f8fc; }
.im-cat-item:hover .im-cat-actions,
.im-cat-active .im-cat-actions { background: var(--im-active); }
.im-cat-active :is(.im-folder-icon, .im-cat-count) { color: inherit; }
.im-cat-item:focus-visible { outline: 2px solid var(--im-accent); outline-offset: -2px; }
@media (hover: none) { .im-cat-actions { position: static; opacity: 1; } }
</style>
