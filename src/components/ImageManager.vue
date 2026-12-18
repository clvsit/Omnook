<template>
  <div class="flex gap-6 h-[calc(100vh-200px)] min-h-[500px]">
    <!-- 左侧：类目树 -->
    <div class="w-72 flex-shrink-0 bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 overflow-hidden flex flex-col">
      <div class="bg-gradient-to-r from-cyan-500 to-blue-600 p-4">
        <h2 class="text-lg font-bold text-white flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
          </svg>
          图片类目
        </h2>
      </div>
      <div class="p-3 border-b border-gray-100">
        <button @click="addRootCategory" class="w-full px-3 py-2 bg-gradient-to-r from-cyan-500 to-blue-600 text-white rounded-lg text-sm font-medium hover:shadow-lg transition-all flex items-center justify-center gap-1">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
          添加类目
        </button>
      </div>
      <div class="flex-1 overflow-y-auto p-2">
        <div v-if="categories.length === 0" class="text-center py-10 text-gray-400">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-12 w-12 mx-auto mb-2 opacity-50" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
          </svg>
          <p class="text-sm">暂无类目</p>
          <p class="text-xs mt-1">点击上方按钮添加</p>
        </div>
        <CategoryNode
          v-for="cat in categories"
          :key="cat.id"
          :category="cat"
          :depth="0"
          :selected-id="selectedCategoryId"
          @select="selectCategory"
          @add-child="addChildCategory"
          @delete="deleteCategory"
          @rename="renameCategory"
        />
      </div>
    </div>

    <!-- 右侧：Prompt 列表 + 图片展示 -->
    <div class="flex-1 flex gap-4 min-w-0">
      <!-- Prompt 列表 -->
      <div class="w-64 flex-shrink-0 bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 overflow-hidden flex flex-col">
        <div class="bg-gradient-to-r from-violet-500 to-purple-600 p-4">
          <h2 class="text-lg font-bold text-white flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z" />
            </svg>
            Prompt 列表
          </h2>
        </div>
        <div class="p-3 border-b border-gray-100">
          <button @click="addPrompt" :disabled="!selectedCategoryId"
            class="w-full px-3 py-2 bg-gradient-to-r from-violet-500 to-purple-600 text-white rounded-lg text-sm font-medium hover:shadow-lg transition-all flex items-center justify-center gap-1 disabled:opacity-40 disabled:cursor-not-allowed">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
            </svg>
            添加 Prompt
          </button>
        </div>
        <div class="flex-1 overflow-y-auto p-2">
          <div v-if="!selectedCategoryId" class="text-center py-10 text-gray-400">
            <p class="text-sm">请先选择一个类目</p>
          </div>
          <div v-else-if="currentPrompts.length === 0" class="text-center py-10 text-gray-400">
            <p class="text-sm">暂无 Prompt</p>
            <p class="text-xs mt-1">点击上方按钮添加</p>
          </div>
          <div v-for="prompt in currentPrompts" :key="prompt.id"
            @click="selectPrompt(prompt)"
            class="group p-3 rounded-xl cursor-pointer transition-all duration-200 mb-1"
            :class="selectedPromptId === prompt.id
              ? 'bg-gradient-to-r from-violet-50 to-purple-50 border-l-4 border-violet-500 shadow-sm'
              : 'hover:bg-gray-50'">
            <div class="flex items-start justify-between gap-2">
              <div class="flex-1 min-w-0">
                <div v-if="editingPromptId === prompt.id" class="flex gap-1">
                  <input v-model="editingPromptName" @keyup.enter="savePromptName(prompt)"
                    @keyup.escape="cancelEditPrompt"
                    class="flex-1 px-2 py-1 text-sm border border-violet-300 rounded focus:outline-none focus:ring-1 focus:ring-violet-500" />
                  <button @click.stop="savePromptName(prompt)" class="text-green-500 hover:text-green-700 p-1">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
                    </svg>
                  </button>
                  <button @click.stop="cancelEditPrompt" class="text-gray-400 hover:text-gray-600 p-1">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
                <template v-else>
                  <h3 class="font-semibold text-sm text-gray-800 truncate">{{ prompt.name }}</h3>
                  <p v-if="prompt.description" class="text-xs text-gray-400 truncate mt-0.5">{{ prompt.description }}</p>
                </template>
              </div>
              <div v-if="editingPromptId !== prompt.id" class="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                <button @click.stop="startEditPrompt(prompt)" class="text-gray-400 hover:text-violet-500 p-1" title="编辑">
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                  </svg>
                </button>
                <button @click.stop="deletePrompt(prompt)" class="text-gray-400 hover:text-red-500 p-1" title="删除">
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              </div>
            </div>
            <div class="flex items-center gap-2 mt-1.5">
              <span class="text-xs text-gray-400">{{ prompt.imageCount || 0 }} 张图片</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 图片展示区 -->
      <div class="flex-1 bg-white/90 backdrop-blur-sm rounded-2xl shadow-xl border border-white/60 overflow-hidden flex flex-col min-w-0">
        <div class="bg-gradient-to-r from-rose-500 to-pink-600 p-4 flex items-center justify-between">
          <h2 class="text-lg font-bold text-white flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
            图片管理
          </h2>
          <div class="flex items-center gap-2">
            <button @click="toggleImageView" :disabled="!selectedPromptId"
              class="px-3 py-1.5 bg-white/20 hover:bg-white/30 text-white rounded-lg text-sm transition-all disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1">
              <svg v-if="imageView === 'grid'" xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" />
              </svg>
              <svg v-else xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
              </svg>
              {{ imageView === 'grid' ? '列表' : '网格' }}
            </button>
            <button @click="importImages" :disabled="!selectedPromptId"
              class="px-3 py-1.5 bg-white/20 hover:bg-white/30 text-white rounded-lg text-sm transition-all disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
              </svg>
              导入图片
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto p-4">
          <div v-if="!selectedPromptId" class="flex items-center justify-center h-full text-gray-400">
            <div class="text-center">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 mx-auto mb-3 opacity-40" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <p class="text-lg">请选择一个 Prompt</p>
              <p class="text-sm mt-1">选择左侧类目和 Prompt 后查看图片</p>
            </div>
          </div>

          <div v-else-if="images.length === 0" class="flex items-center justify-center h-full text-gray-400">
            <div class="text-center">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 mx-auto mb-3 opacity-40" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <p class="text-lg">暂无图片</p>
              <p class="text-sm mt-1">点击"导入图片"按钮添加</p>
            </div>
          </div>

          <!-- 网格视图 -->
          <div v-else-if="imageView === 'grid'" class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            <div v-for="img in images" :key="img.name"
              class="group relative rounded-xl overflow-hidden border border-gray-100 hover:shadow-lg transition-all duration-300 cursor-pointer bg-gray-50"
              @click="previewImage(img)">
              <div class="aspect-square overflow-hidden">
                <img :src="imageDataUrls.get(img.path)" :alt="img.name"
                  class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  loading="lazy" />
              </div>
              <div class="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                <div class="absolute bottom-0 left-0 right-0 p-3">
                  <p class="text-white text-xs truncate">{{ img.name }}</p>
                  <div class="flex items-center gap-2 mt-1.5">
                    <button @click.stop="showInFolder(img)" class="text-white/80 hover:text-white p-1" title="在文件夹中显示">
                      <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                      </svg>
                    </button>
                    <button @click.stop="deleteImage(img)" class="text-white/80 hover:text-red-400 p-1" title="删除">
                      <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 列表视图 -->
          <div v-else class="space-y-2">
            <div v-for="img in images" :key="img.name"
              class="flex items-center p-3 rounded-xl hover:bg-gray-50 transition-all duration-200 group cursor-pointer"
              @click="previewImage(img)">
              <div class="w-16 h-16 rounded-lg overflow-hidden bg-gray-100 flex-shrink-0 mr-4">
                <img :src="imageDataUrls.get(img.path)" :alt="img.name"
                  class="w-full h-full object-cover" loading="lazy" />
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-medium text-gray-800 truncate">{{ img.name }}</p>
                <p class="text-xs text-gray-400 mt-0.5">{{ img.path }}</p>
              </div>
              <div class="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity ml-3">
                <button @click.stop="showInFolder(img)" class="text-gray-400 hover:text-blue-500 p-1.5" title="在文件夹中显示">
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                  </svg>
                </button>
                <button @click.stop="deleteImage(img)" class="text-gray-400 hover:text-red-500 p-1.5" title="删除">
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 图片预览弹窗 -->
    <div v-if="previewVisible" class="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-8" @click="previewVisible = false">
      <div class="relative max-w-[90vw] max-h-[90vh]" @click.stop>
        <img :src="previewDataUrl" class="max-w-full max-h-[85vh] object-contain rounded-lg shadow-2xl" />
        <div class="absolute top-3 right-3 flex gap-2">
          <button @click="showInFolder(previewImageItem)" class="w-10 h-10 bg-white/20 hover:bg-white/30 backdrop-blur-sm rounded-full flex items-center justify-center text-white transition-all" title="在文件夹中显示">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
            </svg>
          </button>
          <button @click="previewVisible = false" class="w-10 h-10 bg-white/20 hover:bg-white/30 backdrop-blur-sm rounded-full flex items-center justify-center text-white transition-all">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div class="absolute bottom-3 left-1/2 -translate-x-1/2 bg-black/50 backdrop-blur-sm rounded-full px-4 py-2 text-white text-sm">
          {{ previewImageItem?.name }}
        </div>
      </div>
    </div>

    <!-- 类目编辑弹窗 -->
    <div v-if="categoryEditVisible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="categoryEditVisible = false">
      <div class="bg-white rounded-2xl shadow-2xl p-6 w-96" @click.stop>
        <h3 class="text-lg font-bold text-gray-800 mb-4">{{ categoryEditIsNew ? '添加类目' : '编辑类目' }}</h3>
        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-600 mb-1">类目名称</label>
            <input v-model="categoryEditName" ref="categoryEditInput"
              @keyup.enter="saveCategoryEdit"
              class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-cyan-500/50 focus:border-cyan-500" placeholder="输入类目名称" />
          </div>
        </div>
        <div class="flex justify-end gap-2 mt-6">
          <button @click="categoryEditVisible = false" class="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-all">取消</button>
          <button @click="saveCategoryEdit" class="px-4 py-2 bg-gradient-to-r from-cyan-500 to-blue-600 text-white rounded-lg hover:shadow-lg transition-all">保存</button>
        </div>
      </div>
    </div>

    <!-- Prompt 编辑弹窗 -->
    <div v-if="promptEditVisible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="promptEditVisible = false">
      <div class="bg-white rounded-2xl shadow-2xl p-6 w-96" @click.stop>
        <h3 class="text-lg font-bold text-gray-800 mb-4">{{ promptEditIsNew ? '添加 Prompt' : '编辑 Prompt' }}</h3>
        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-600 mb-1">Prompt 名称</label>
            <input v-model="promptEditName" ref="promptEditInput"
              @keyup.enter="savePromptEdit"
              class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500" placeholder="输入 Prompt 名称" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-600 mb-1">描述（可选）</label>
            <textarea v-model="promptEditDesc" rows="3"
              class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500 resize-none" placeholder="输入 Prompt 描述"></textarea>
          </div>
        </div>
        <div class="flex justify-end gap-2 mt-6">
          <button @click="promptEditVisible = false" class="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-all">取消</button>
          <button @click="savePromptEdit" class="px-4 py-2 bg-gradient-to-r from-violet-500 to-purple-600 text-white rounded-lg hover:shadow-lg transition-all">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import CategoryNode from './CategoryNode.vue'

const api = window.electronAPI

// ========== 类目数据 ==========
const categories = ref([])
const selectedCategoryId = ref(null)

// ========== Prompt 数据 ==========
const selectedPromptId = ref(null)
const images = ref([])
const imageDataUrls = ref(new Map())
const imageView = ref('grid')

// ========== 类目编辑 ==========
const categoryEditVisible = ref(false)
const categoryEditName = ref('')
const categoryEditIsNew = ref(false)
const categoryEditParentId = ref(null)
const categoryEditTargetId = ref(null)
const categoryEditInput = ref(null)

// ========== Prompt 编辑 ==========
const promptEditVisible = ref(false)
const promptEditName = ref('')
const promptEditDesc = ref('')
const promptEditIsNew = ref(false)
const promptEditTargetId = ref(null)
const promptEditInput = ref(null)

// ========== Prompt 行内编辑 ==========
const editingPromptId = ref(null)
const editingPromptName = ref('')

// ========== 图片预览 ==========
const previewVisible = ref(false)
const previewDataUrl = ref('')
const previewImageItem = ref(null)

// 生成唯一 ID
const genId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8)

// 查找类目（递归）
const findCategory = (cats, id) => {
  for (const cat of cats) {
    if (cat.id === id) return cat
    if (cat.children?.length) {
      const found = findCategory(cat.children, id)
      if (found) return found
    }
  }
  return null
}

// 查找父类目
const findParentCategory = (cats, id, parent = null) => {
  for (const cat of cats) {
    if (cat.id === id) return parent
    if (cat.children?.length) {
      const found = findParentCategory(cat.children, id, cat)
      if (found !== undefined) return found
    }
  }
  return undefined
}

// 当前选中类目
const currentCategory = computed(() => {
  if (!selectedCategoryId.value) return null
  return findCategory(categories.value, selectedCategoryId.value)
})

// 当前类目下的 prompts
const currentPrompts = computed(() => {
  return currentCategory.value?.prompts || []
})

// 当前选中的 prompt
const currentPrompt = computed(() => {
  if (!selectedPromptId.value) return null
  return currentPrompts.value.find(p => p.id === selectedPromptId.value)
})

// ========== 类目操作 ==========
const addRootCategory = () => {
  categoryEditIsNew.value = true
  categoryEditName.value = ''
  categoryEditParentId.value = null
  categoryEditTargetId.value = null
  categoryEditVisible.value = true
  nextTick(() => categoryEditInput.value?.focus())
}

const addChildCategory = (parentId) => {
  categoryEditIsNew.value = true
  categoryEditName.value = ''
  categoryEditParentId.value = parentId
  categoryEditTargetId.value = null
  categoryEditVisible.value = true
  nextTick(() => categoryEditInput.value?.focus())
}

const renameCategory = (catId) => {
  const cat = findCategory(categories.value, catId)
  if (!cat) return
  categoryEditIsNew.value = false
  categoryEditName.value = cat.name
  categoryEditParentId.value = null
  categoryEditTargetId.value = catId
  categoryEditVisible.value = true
  nextTick(() => categoryEditInput.value?.focus())
}

const deleteCategory = (catId) => {
  const parent = findParentCategory(categories.value, catId)
  if (parent === undefined) {
    // 根级类目
    categories.value = categories.value.filter(c => c.id !== catId)
  } else if (parent) {
    parent.children = parent.children.filter(c => c.id !== catId)
  }
  if (selectedCategoryId.value === catId) {
    selectedCategoryId.value = null
    selectedPromptId.value = null
  }
  saveCategories()
}

const saveCategoryEdit = () => {
  if (!categoryEditName.value.trim()) return
  if (categoryEditIsNew.value) {
    const newCat = { id: genId(), name: categoryEditName.value.trim(), children: [], prompts: [] }
    if (categoryEditParentId.value) {
      const parent = findCategory(categories.value, categoryEditParentId.value)
      if (parent) {
        if (!parent.children) parent.children = []
        parent.children.push(newCat)
      }
    } else {
      categories.value.push(newCat)
    }
  } else {
    const cat = findCategory(categories.value, categoryEditTargetId.value)
    if (cat) cat.name = categoryEditName.value.trim()
  }
  categoryEditVisible.value = false
  saveCategories()
}

const selectCategory = (catId) => {
  selectedCategoryId.value = catId
  selectedPromptId.value = null
}

// ========== Prompt 操作 ==========
const addPrompt = () => {
  promptEditIsNew.value = true
  promptEditName.value = ''
  promptEditDesc.value = ''
  promptEditTargetId.value = null
  promptEditVisible.value = true
  nextTick(() => promptEditInput.value?.focus())
}

const startEditPrompt = (prompt) => {
  editingPromptId.value = prompt.id
  editingPromptName.value = prompt.name
}

const cancelEditPrompt = () => {
  editingPromptId.value = null
  editingPromptName.value = ''
}

const savePromptName = (prompt) => {
  if (!editingPromptName.value.trim()) return
  prompt.name = editingPromptName.value.trim()
  editingPromptId.value = null
  editingPromptName.value = ''
  saveCategories()
}

const deletePrompt = (prompt) => {
  if (!currentCategory.value) return
  currentCategory.value.prompts = currentCategory.value.prompts.filter(p => p.id !== prompt.id)
  if (selectedPromptId.value === prompt.id) {
    selectedPromptId.value = null
  }
  saveCategories()
}

const savePromptEdit = () => {
  if (!promptEditName.value.trim() || !currentCategory.value) return
  if (promptEditIsNew.value) {
    const newPrompt = {
      id: genId(),
      name: promptEditName.value.trim(),
      description: promptEditDesc.value.trim(),
      imageCount: 0
    }
    currentCategory.value.prompts.push(newPrompt)
  } else {
    const prompt = currentCategory.value.prompts.find(p => p.id === promptEditTargetId.value)
    if (prompt) {
      prompt.name = promptEditName.value.trim()
      prompt.description = promptEditDesc.value.trim()
    }
  }
  promptEditVisible.value = false
  saveCategories()
}

const selectPrompt = async (prompt) => {
  selectedPromptId.value = prompt.id
  await loadImages()
}

// ========== 图片操作 ==========
const loadImages = async () => {
  if (!selectedCategoryId.value || !selectedPromptId.value) {
    images.value = []
    imageDataUrls.value = new Map()
    return
  }
  try {
    const imgs = await api.imageGetImages({
      categoryId: selectedCategoryId.value,
      promptId: selectedPromptId.value
    })
    images.value = imgs
    // 加载图片预览
    const urlMap = new Map()
    for (const img of imgs) {
      try {
        const dataUrl = await api.imageReadAsDataURL(img.path)
        if (dataUrl) urlMap.set(img.path, dataUrl)
      } catch { /* ignore */ }
    }
    imageDataUrls.value = urlMap
    // 更新图片计数
    const cat = findCategory(categories.value, selectedCategoryId.value)
    if (cat) {
      const prompt = cat.prompts?.find(p => p.id === selectedPromptId.value)
      if (prompt) {
        prompt.imageCount = imgs.length
        saveCategories()
      }
    }
  } catch (e) {
    console.error('加载图片失败:', e)
  }
}

const importImages = async () => {
  if (!selectedCategoryId.value || !selectedPromptId.value) return
  try {
    const filePaths = await api.imageSelectFiles()
    if (!filePaths?.length) return
    await api.imageImportImages({
      categoryId: selectedCategoryId.value,
      promptId: selectedPromptId.value,
      filePaths
    })
    await loadImages()
  } catch (e) {
    console.error('导入图片失败:', e)
  }
}

const deleteImage = async (img) => {
  if (!selectedCategoryId.value || !selectedPromptId.value) return
  try {
    await api.imageDeleteImage({
      categoryId: selectedCategoryId.value,
      promptId: selectedPromptId.value,
      fileName: img.name
    })
    await loadImages()
  } catch (e) {
    console.error('删除图片失败:', e)
  }
}

const showInFolder = (img) => {
  api.imageShowInFolder(img.path)
}

const previewImage = async (img) => {
  previewImageItem.value = img
  if (imageDataUrls.value.has(img.path)) {
    previewDataUrl.value = imageDataUrls.value.get(img.path)
  } else {
    previewDataUrl.value = await api.imageReadAsDataURL(img.path) || ''
  }
  previewVisible.value = true
}

const toggleImageView = () => {
  imageView.value = imageView.value === 'grid' ? 'list' : 'grid'
}

// ========== 数据持久化 ==========
const saveCategories = async () => {
  try {
    await api.imageSaveCategories(categories.value)
  } catch (e) {
    console.error('保存类目失败:', e)
  }
}

const loadCategories = async () => {
  try {
    const data = await api.imageGetCategories()
    categories.value = data || []
  } catch (e) {
    console.error('加载类目失败:', e)
  }
}

// 监听类目选择变化
watch(selectedCategoryId, () => {
  selectedPromptId.value = null
  images.value = []
  imageDataUrls.value = new Map()
})

onMounted(() => {
  loadCategories()
})
</script>
