<template>
  <div :style="{ paddingLeft: depth * 16 + 'px' }" class="select-none">
    <div class="flex items-center group rounded-lg px-2 py-1.5 cursor-pointer transition-all duration-200 mb-0.5"
      :class="selectedId === category.id
        ? 'bg-gradient-to-r from-cyan-50 to-blue-50 border-l-4 border-cyan-500 shadow-sm'
        : 'hover:bg-gray-50'"
      @click="$emit('select', category.id)">
      <!-- 展开/折叠 -->
      <button v-if="category.children?.length" @click.stop="expanded = !expanded"
        class="w-5 h-5 flex items-center justify-center text-gray-400 hover:text-gray-600 mr-1 transition-transform"
        :class="{ 'rotate-90': expanded }">
        <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="w-5 mr-1"></span>

      <!-- 类目图标 -->
      <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 flex-shrink-0"
        :class="selectedId === category.id ? 'text-cyan-500' : 'text-gray-400'" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
      </svg>

      <!-- 类目名称 -->
      <span class="ml-2 text-sm font-medium truncate flex-1"
        :class="selectedId === category.id ? 'text-cyan-700' : 'text-gray-700'">
        {{ category.name }}
      </span>

      <!-- 操作按钮 -->
      <div class="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity ml-1">
        <button @click.stop="$emit('add-child', category.id)" class="text-gray-400 hover:text-cyan-500 p-0.5" title="添加子类目">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
        </button>
        <button @click.stop="$emit('rename', category.id)" class="text-gray-400 hover:text-blue-500 p-0.5" title="重命名">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
        </button>
        <button @click.stop="$emit('delete', category.id)" class="text-gray-400 hover:text-red-500 p-0.5" title="删除">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 子类目（递归） -->
    <div v-if="expanded && category.children?.length">
      <CategoryNode
        v-for="child in category.children"
        :key="child.id"
        :category="child"
        :depth="depth + 1"
        :selected-id="selectedId"
        @select="$emit('select', $event)"
        @add-child="$emit('add-child', $event)"
        @delete="$emit('delete', $event)"
        @rename="$emit('rename', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  category: { type: Object, required: true },
  depth: { type: Number, default: 0 },
  selectedId: { type: String, default: null }
})

defineEmits(['select', 'add-child', 'delete', 'rename'])

const expanded = ref(true)
</script>
