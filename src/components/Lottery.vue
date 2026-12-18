<template>
  <div class="max-w-4xl mx-auto">
    <div class="bg-white/90 backdrop-blur-sm rounded-3xl shadow-xl border border-white/60 overflow-hidden p-6 md:p-10">
      <!-- 抽签区域 -->
      <div class="text-center">
        <!-- 步骤指示器 -->
        <div class="flex items-center justify-center mb-10">
          <div class="flex items-center">
            <div class="w-12 h-12 rounded-full flex items-center justify-center font-bold text-lg transition-all duration-500"
              :class="step >= 1 ? 'bg-gradient-to-r from-indigo-500 to-purple-600 text-white shadow-lg shadow-indigo-500/30' : 'bg-gray-200 text-gray-400'">
              1
            </div>
            <div class="w-20 h-1 mx-2 rounded-full transition-all duration-500"
              :class="step >= 2 ? 'bg-gradient-to-r from-indigo-500 to-purple-600' : 'bg-gray-200'"></div>
            <div class="w-12 h-12 rounded-full flex items-center justify-center font-bold text-lg transition-all duration-500"
              :class="step >= 2 ? 'bg-gradient-to-r from-purple-500 to-pink-600 text-white shadow-lg shadow-purple-500/30' : 'bg-gray-200 text-gray-400'">
              2
            </div>
            <div class="w-20 h-1 mx-2 rounded-full transition-all duration-500"
              :class="step >= 3 ? 'bg-gradient-to-r from-purple-500 to-pink-600' : 'bg-gray-200'"></div>
            <div class="w-12 h-12 rounded-full flex items-center justify-center font-bold text-lg transition-all duration-500"
              :class="step >= 3 ? 'bg-gradient-to-r from-pink-500 to-rose-600 text-white shadow-lg shadow-pink-500/30' : 'bg-gray-200 text-gray-400'">
              3
            </div>
          </div>
        </div>

        <!-- 第一步：抽取惩罚 -->
        <div v-if="step === 1" class="mb-8">
          <div class="mb-8">
            <h2 class="text-2xl md:text-3xl font-bold text-gray-800 mb-3">抽取您的惩罚</h2>
            <p class="text-gray-500">点击下方按钮，看看命运会给你什么挑战</p>
          </div>
          
          <div class="mb-10">
            <div class="inline-block relative">
              <div 
                class="w-72 h-72 md:w-96 md:h-96 rounded-3xl flex items-center justify-center text-3xl md:text-4xl font-bold shadow-2xl transition-all duration-500"
                :class="isSpinning ? 'animate-spin-slow bg-gradient-to-br from-red-400 via-orange-400 to-yellow-400 text-white' : 'bg-gradient-to-br from-red-50 via-orange-50 to-yellow-50 text-gray-400 border-4 border-dashed border-gray-200'"
              >
                <div v-if="isSpinning" class="flex flex-col items-center">
                  <svg class="w-16 h-16 mb-4 animate-bounce" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  <span>抽取中...</span>
                </div>
                <div v-else class="flex flex-col items-center">
                  <svg class="w-20 h-20 mb-4 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 8v13m0-13V6a2 2 0 112 2h-2zm0 0V5.5A2.5 2.5 0 109.5 8H12zm-7 4h14M5 12a2 2 0 110-4h14a2 2 0 110 4M5 12v7a2 2 0 002 2h10a2 2 0 002-2v-7" />
                  </svg>
                  <span>准备抽惩罚</span>
                </div>
              </div>
              <!-- 装饰性元素 -->
              <div class="absolute -top-4 -right-4 w-16 h-16 bg-gradient-to-r from-red-400 to-orange-500 rounded-full flex items-center justify-center text-white shadow-lg animate-pulse">
                <svg class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-.633-1.964-.633-2.732 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
              </div>
            </div>
          </div>

          <button 
            class="px-10 py-4 bg-gradient-to-r from-red-500 to-orange-600 text-white text-xl font-bold rounded-2xl shadow-lg shadow-red-500/30 transition-all duration-300 hover:scale-105 hover:shadow-xl disabled:opacity-60 disabled:cursor-not-allowed disabled:hover:scale-100 flex items-center gap-3 mx-auto"
            :disabled="isSpinning"
            @click="drawItem"
          >
            <svg v-if="!isSpinning" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" />
            </svg>
            <span>{{ isSpinning ? '抽取中...' : '开始抽惩罚' }}</span>
          </button>
        </div>

        <!-- 第二步：确认惩罚 -->
        <div v-else-if="step === 2" class="mb-8">
          <div class="mb-8">
            <h2 class="text-2xl md:text-3xl font-bold text-gray-800 mb-3">确认您的惩罚</h2>
            <p class="text-gray-500">准备好接受挑战了吗？</p>
          </div>

          <div class="mb-8">
            <!-- 已抽取惩罚展示 -->
            <div class="inline-flex items-center gap-3 px-6 py-3 bg-gradient-to-r from-red-50 to-orange-50 rounded-2xl border border-red-100 mb-8">
              <span class="text-gray-500">您抽取的惩罚：</span>
              <span class="text-2xl font-bold text-red-600">{{ currentItem }}</span>
              <svg class="w-6 h-6 text-red-500" fill="currentColor" viewBox="0 0 20 20">
                <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
              </svg>
            </div>

            <div class="relative">
              <div 
                class="w-72 h-72 md:w-96 md:h-96 rounded-3xl flex items-center justify-center text-4xl md:text-5xl font-bold shadow-2xl transition-all duration-500 mx-auto"
                :class="isSpinning ? 'animate-spin-slow bg-gradient-to-br from-orange-400 via-red-400 to-pink-400 text-white' : 'bg-gradient-to-br from-orange-50 via-red-50 to-pink-50 text-gray-400 border-4 border-dashed border-gray-200'"
              >
                <div v-if="isSpinning" class="flex flex-col items-center">
                  <svg class="w-20 h-20 mb-4 animate-bounce" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>确认中...</span>
                </div>
                <div v-else class="flex flex-col items-center">
                  <svg class="w-20 h-20 mb-4 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>?</span>
                </div>
              </div>
              <!-- 装饰性元素 -->
              <div class="absolute -top-4 -right-4 w-16 h-16 bg-gradient-to-r from-orange-400 to-red-500 rounded-full flex items-center justify-center text-white shadow-lg animate-pulse">
                <svg class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-.633-1.964-.633-2.732 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
              </div>
            </div>
          </div>

          <div class="flex flex-col sm:flex-row items-center justify-center gap-4">
            <button 
              class="px-10 py-4 bg-gradient-to-r from-orange-500 to-red-600 text-white text-xl font-bold rounded-2xl shadow-lg shadow-orange-500/30 transition-all duration-300 hover:scale-105 hover:shadow-xl disabled:opacity-60 disabled:cursor-not-allowed disabled:hover:scale-100 flex items-center gap-3"
              :disabled="isSpinning"
              @click="drawResult"
            >
              <svg v-if="!isSpinning" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 15l-2 5L9 9l11 4-5 2zm0 0l5 5M7.188 2.239l.777 2.897M5.136 7.965l-2.898-.777M13.95 4.05l-2.122 2.122m-5.657 5.656l-2.12 2.122" />
              </svg>
              <span>{{ isSpinning ? '确认中...' : '确认惩罚' }}</span>
            </button>
            <button 
              class="px-8 py-4 bg-gray-100 text-gray-600 text-lg font-semibold rounded-2xl transition-all duration-300 hover:bg-gray-200 hover:scale-105 flex items-center gap-2"
              @click="reset"
            >
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              重新抽取
            </button>
          </div>
        </div>

        <!-- 结果展示 -->
        <div v-else-if="step === 3" class="mb-8">
          <div class="mb-8">
            <h2 class="text-3xl md:text-4xl font-bold mb-3" :class="result === '惩罚' ? 'text-red-600' : 'text-gray-700'">
              {{ result === '惩罚' ? '� 您的惩罚已确认！' : '😊 幸运逃脱' }}
            </h2>
            <p class="text-gray-500 text-lg">{{ result === '惩罚' ? '勇敢面对挑战吧！' : '这次运气不错，下次可没这么幸运了！' }}</p>
          </div>

          <div class="mb-8">
            <!-- 已抽取惩罚展示 -->
            <div class="inline-flex items-center gap-3 px-6 py-3 bg-gradient-to-r from-red-50 to-orange-50 rounded-2xl border border-red-100 mb-8">
              <span class="text-gray-500">您的惩罚：</span>
              <span class="text-2xl font-bold text-red-600">{{ currentItem }}</span>
            </div>

            <div class="relative">
              <div 
                class="w-72 h-72 md:w-96 md:h-96 rounded-3xl flex items-center justify-center text-5xl md:text-6xl font-bold shadow-2xl mx-auto animate-result-pop"
                :class="result === '惩罚' ? 'bg-gradient-to-br from-red-400 via-orange-400 to-yellow-400 text-white' : 'bg-gradient-to-br from-gray-100 via-gray-200 to-gray-300 text-gray-600'"
              >
                <div class="flex flex-col items-center">
                  <span class="text-7xl mb-4">{{ result === '惩罚' ? '�' : '�' }}</span>
                  <span>{{ result }}</span>
                </div>
              </div>
              <!-- 惩罚特效 -->
              <div v-if="result === '惩罚'" class="absolute inset-0 pointer-events-none">
                <div class="absolute top-0 left-1/4 w-4 h-4 bg-red-400 rounded-full animate-ping"></div>
                <div class="absolute top-1/4 right-0 w-3 h-3 bg-orange-400 rounded-full animate-ping" style="animation-delay: 0.2s"></div>
                <div class="absolute bottom-1/4 left-0 w-3 h-3 bg-yellow-400 rounded-full animate-ping" style="animation-delay: 0.4s"></div>
                <div class="absolute bottom-0 right-1/4 w-4 h-4 bg-red-400 rounded-full animate-ping" style="animation-delay: 0.6s"></div>
              </div>
            </div>
          </div>

          <button 
            class="px-10 py-4 bg-gradient-to-r from-red-500 to-orange-600 text-white text-xl font-bold rounded-2xl shadow-lg shadow-red-500/30 transition-all duration-300 hover:scale-105 hover:shadow-xl flex items-center gap-3 mx-auto"
            @click="reset"
          >
            <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            再来一次
          </button>
        </div>
      </div>

      <!-- 惩罚列表 -->
      <div class="mt-12 pt-8 border-t border-gray-100">
        <div class="flex items-center justify-center gap-2 mb-6">
          <svg class="w-6 h-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-.633-1.964-.633-2.732 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <h3 class="text-xl font-bold text-gray-800">惩罚池</h3>
        </div>
        <div class="grid grid-cols-3 md:grid-cols-5 gap-3">
          <div 
            v-for="(item, index) in items" 
            :key="index"
            class="p-4 rounded-xl text-center cursor-pointer transition-all duration-300 hover:scale-105"
            :class="currentItem === item ? 'bg-gradient-to-r from-red-500 to-orange-600 text-white shadow-lg' : 'bg-gray-50 text-gray-600 hover:bg-gray-100'"
          >
            <span class="text-2xl mb-1 block">{{ getItemEmoji(item) }}</span>
            <span class="text-sm font-medium">{{ item }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'Lottery',
  data() {
    return {
      step: 1, // 1: 抽取惩罚, 2: 确认惩罚, 3: 显示结果
      isSpinning: false,
      currentItem: '',
      result: '',
      items: [
        '看视频30分钟', '练习舞蹈1小时', '穿女仆装', '穿旗袍', '穿水手服',
        '跳古风舞', '跳现代舞', '唱一首歌', '做10个俯卧撑', '做20个深蹲',
        '学一段新舞蹈', '穿洛丽塔服装', '跳宅舞', '穿JK制服', '表演一段才艺'
      ],
      itemEmojis: {
        '看视频30分钟': '🎬',
        '练习舞蹈1小时': '�',
        '穿女仆装': '👩‍🍳',
        '穿旗袍': '旗袍',
        '穿水手服': '�',
        '跳古风舞': '🎎',
        '跳现代舞': '🕺',
        '唱一首歌': '�',
        '做10个俯卧撑': '🏋️',
        '做20个深蹲': '💪',
        '学一段新舞蹈': '🌟',
        '穿洛丽塔服装': '�',
        '跳宅舞': '🎮',
        '穿JK制服': '🎀',
        '表演一段才艺': '�'
      }
    }
  },
  methods: {
    getItemEmoji(item) {
      return this.itemEmojis[item] || '🎁'
    },
    drawItem() {
      this.isSpinning = true
      
      // 模拟抽签动画
      setTimeout(() => {
        // 随机抽取一个物品
        const randomIndex = Math.floor(Math.random() * this.items.length)
        this.currentItem = this.items[randomIndex]
        this.isSpinning = false
        this.step = 2
      }, 2000)
    },
    drawResult() {
      this.isSpinning = true
      
      // 模拟抽惩罚动画
      setTimeout(() => {
        // 70%概率惩罚
        this.result = Math.random() > 0.3 ? '惩罚' : '幸运逃脱'
        this.isSpinning = false
        this.step = 3
      }, 2000)
    },
    reset() {
      this.step = 1
      this.currentItem = ''
      this.result = ''
    }
  }
}
</script>

<style scoped>
@keyframes spin-slow {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.animate-spin-slow {
  animation: spin-slow 1s linear infinite;
}

@keyframes result-pop {
  0% {
    transform: scale(0.5);
    opacity: 0;
  }
  50% {
    transform: scale(1.1);
  }
  100% {
    transform: scale(1);
    opacity: 1;
  }
}

.animate-result-pop {
  animation: result-pop 0.6s ease-out forwards;
}
</style>
