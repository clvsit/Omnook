<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900 p-4 md:p-8">
    <div class="max-w-4xl mx-auto">
      <!-- 游戏标题 -->
      <div class="text-center mb-8">
        <h1 class="text-4xl md:text-5xl font-bold bg-gradient-to-r from-amber-400 via-pink-500 to-purple-500 bg-clip-text text-transparent mb-3">
          {{ gameData.title || '文字冒险游戏' }}
        </h1>
        <p class="text-gray-400 text-lg">做出你的选择,决定你的命运</p>
      </div>

      <!-- 游戏主区域 -->
      <div class="bg-white/10 backdrop-blur-md rounded-3xl shadow-2xl border border-white/20 overflow-hidden">
        <!-- 进度条 -->
        <div class="bg-black/30 px-6 py-3 flex items-center justify-between">
          <div class="flex items-center gap-3">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span class="text-gray-300 text-sm">节点: {{ currentNode?.id || '-' }}</span>
          </div>
          <div class="flex items-center gap-2">
            <button @click="resetGame" class="px-3 py-1.5 bg-red-500/20 hover:bg-red-500/30 text-red-400 rounded-lg text-sm transition-all flex items-center gap-1">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              重新开始
            </button>
          </div>
        </div>

        <!-- 游戏内容区域 -->
        <div class="p-6 md:p-8">
          <!-- 节点标题 -->
          <div v-if="currentNode" class="mb-6">
            <h2 class="text-2xl md:text-3xl font-bold text-white mb-2">{{ currentNode.title }}</h2>
            <div class="h-1 w-20 bg-gradient-to-r from-amber-400 to-pink-500 rounded-full"></div>
          </div>

          <!-- 节点内容 -->
          <div v-if="currentNode" class="bg-black/30 rounded-2xl p-6 mb-8 min-h-[200px]">
            <p class="text-gray-200 leading-relaxed whitespace-pre-line text-lg">{{ currentNode.content }}</p>
          </div>

          <!-- 结局显示 -->
          <div v-if="isEnding" class="bg-gradient-to-r from-amber-500/20 to-pink-500/20 rounded-2xl p-6 mb-8 border border-amber-500/30">
            <div class="flex items-center gap-3 mb-3">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-8 w-8 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" />
              </svg>
              <h3 class="text-xl font-bold text-amber-400">故事结局</h3>
            </div>
            <p class="text-gray-300">你已经到达了这个故事的结局。感谢你的游玩!</p>
          </div>

          <!-- 选项区域 -->
          <div v-if="currentNode && currentNode.choices && currentNode.choices.length > 0" class="space-y-3">
            <p class="text-gray-400 text-sm mb-4">选择你的行动:</p>
            <button
              v-for="choice in currentNode.choices"
              :key="choice.option"
              @click="selectChoice(choice)"
              class="w-full group relative overflow-hidden bg-gradient-to-r from-indigo-600/80 to-purple-600/80 hover:from-indigo-500 hover:to-purple-500 text-white rounded-2xl p-5 transition-all duration-300 hover:shadow-lg hover:shadow-indigo-500/30 hover:scale-[1.02] border border-white/10"
            >
              <div class="absolute inset-0 bg-gradient-to-r from-amber-400/0 via-white/10 to-amber-400/0 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-700"></div>
              <div class="relative flex items-start gap-4">
                <div class="flex-shrink-0 w-10 h-10 rounded-xl bg-white/20 flex items-center justify-center font-bold text-lg">
                  {{ choice.option }}
                </div>
                <div class="flex-1">
                  <p class="text-lg font-medium">{{ choice.text }}</p>
                </div>
                <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6 text-white/50 group-hover:text-white group-hover:translate-x-1 transition-all" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                </svg>
              </div>
            </button>
          </div>

          <!-- 无选项提示 -->
          <div v-else-if="!isEnding" class="text-center py-12">
            <div class="w-20 h-20 mx-auto mb-4 rounded-full bg-amber-500/20 flex items-center justify-center">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-10 w-10 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" />
              </svg>
            </div>
            <p class="text-gray-300 text-lg">故事到此结束</p>
            <button @click="resetGame" class="mt-6 px-6 py-3 bg-gradient-to-r from-amber-500 to-pink-500 text-white rounded-xl font-semibold hover:shadow-lg hover:shadow-amber-500/30 transition-all">
              重新开始
            </button>
          </div>
        </div>
      </div>

      <!-- 历史记录 -->
      <div v-if="history.length > 0" class="mt-6 bg-white/10 backdrop-blur-md rounded-2xl shadow-xl border border-white/20 p-6">
        <h3 class="text-lg font-bold text-white mb-4 flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          选择历史
        </h3>
        <div class="space-y-2 max-h-[200px] overflow-y-auto">
          <div v-for="(item, index) in history" :key="index" class="flex items-start gap-3 text-sm">
            <span class="flex-shrink-0 w-6 h-6 rounded-full bg-purple-500/30 text-purple-300 flex items-center justify-center text-xs">{{ index + 1 }}</span>
            <span class="text-gray-300">{{ item }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import gameData from '../assets/data.json'

const currentNode = ref(null)
const history = ref([])
const isEnding = computed(() => {
  return currentNode.value && (!currentNode.value.choices || currentNode.value.choices.length === 0)
})

const loadNode = (nodeId) => {
  const node = gameData.nodes.find(n => n.id === nodeId)
  if (node) {
    currentNode.value = node
  }
}

const selectChoice = (choice) => {
  if (!choice.target) return

  history.value.push(`节点 ${currentNode.value.id}: ${choice.text}`)
  loadNode(choice.target)

  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const resetGame = () => {
  history.value = []
  if (gameData.nodes && gameData.nodes.length > 0) {
    loadNode(gameData.nodes[0].id)
  }
}

onMounted(() => {
  resetGame()
})
</script>

<style scoped>
::-webkit-scrollbar {
  width: 6px;
}

::-webkit-scrollbar-track {
  background: transparent;
}

::-webkit-scrollbar-thumb {
  background: linear-gradient(to bottom, #8b5cf6, #ec4899);
  border-radius: 3px;
}

::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(to bottom, #7c3aed, #db2777);
}
</style>
