<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900 p-4 md:p-8">
    <div class="max-w-7xl mx-auto">
      <!-- 顶部状态栏 -->
      <div class="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-4">
          <div class="bg-white/10 backdrop-blur-sm rounded-xl px-4 py-2 flex items-center gap-2">
            <span class="text-amber-400 font-bold">回合:</span>
            <span class="text-white font-bold text-xl">{{ turn }}</span>
          </div>
          <div class="bg-white/10 backdrop-blur-sm rounded-xl px-4 py-2 flex items-center gap-2">
            <span class="text-green-400 font-bold">得分:</span>
            <span class="text-white font-bold text-xl">{{ score }}</span>
          </div>
        </div>
        <button @click="resetGame" class="px-4 py-2 bg-red-500/20 hover:bg-red-500/30 text-red-400 rounded-xl transition-all flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          重新开始
        </button>
      </div>

      <!-- 主游戏区域 -->
      <div class="flex flex-col lg:flex-row gap-6">
        <!-- 左侧敌人区域 -->
        <div class="lg:w-1/3">
          <div class="bg-white/10 backdrop-blur-md rounded-3xl shadow-2xl border border-white/20 overflow-hidden">
            <!-- 敌人信息 -->
            <div class="p-6 border-b border-white/10">
              <h2 class="text-2xl font-bold text-white mb-2">{{ currentEnemy.name }}</h2>
              <p class="text-gray-400 text-sm">{{ currentEnemy.description }}</p>
            </div>

            <!-- 敌人形象 -->
            <div class="relative h-64 md:h-80 bg-gradient-to-b from-purple-900/50 to-slate-900/50 flex items-center justify-center">
              <div class="absolute inset-0 bg-gradient-to-t from-red-500/20 to-transparent animate-pulse" v-if="enemyHit"></div>
              <div class="text-center">
                <div class="text-8xl mb-4 animate-bounce" :class="{ 'animate-ping': enemyHit }">{{ currentEnemy.emoji }}</div>
                <div class="text-4xl font-bold text-white">{{ currentEnemy.name }}</div>
              </div>
            </div>

            <!-- 敌人血量 -->
            <div class="p-6">
              <div class="flex items-center justify-between mb-2">
                <span class="text-red-400 font-semibold">HP</span>
                <span class="text-white font-bold">{{ enemyHp }} / {{ currentEnemy.maxHp }}</span>
              </div>
              <div class="h-4 bg-gray-700 rounded-full overflow-hidden">
                <div class="h-full bg-gradient-to-r from-red-500 to-red-600 transition-all duration-500"
                  :style="{ width: `${(enemyHp / currentEnemy.maxHp) * 100}%` }"></div>
              </div>
            </div>

            <!-- 敌人攻击提示 -->
            <div v-if="enemyAttacking" class="p-4 bg-red-500/20 border-t border-white/10">
              <p class="text-red-400 text-center font-semibold animate-pulse">敌人正在攻击!</p>
            </div>
          </div>

          <!-- 玩家状态 -->
          <div class="mt-6 bg-white/10 backdrop-blur-md rounded-3xl shadow-2xl border border-white/20 p-6">
            <h3 class="text-xl font-bold text-white mb-4">玩家状态</h3>
            
            <!-- 玩家血量 -->
            <div class="mb-4">
              <div class="flex items-center justify-between mb-2">
                <span class="text-green-400 font-semibold">HP</span>
                <span class="text-white font-bold">{{ playerHp }} / {{ playerMaxHp }}</span>
              </div>
              <div class="h-4 bg-gray-700 rounded-full overflow-hidden">
                <div class="h-full bg-gradient-to-r from-green-500 to-green-600 transition-all duration-500"
                  :style="{ width: `${(playerHp / playerMaxHp) * 100}%` }"></div>
              </div>
            </div>

            <!-- 护盾 -->
            <div class="mb-4">
              <div class="flex items-center justify-between mb-2">
                <span class="text-blue-400 font-semibold">护盾</span>
                <span class="text-white font-bold">{{ playerShield }}</span>
              </div>
              <div class="h-3 bg-gray-700 rounded-full overflow-hidden">
                <div class="h-full bg-gradient-to-r from-blue-500 to-blue-600 transition-all duration-500"
                  :style="{ width: `${Math.min(playerShield / 50 * 100, 100)}%` }"></div>
              </div>
            </div>

            <!-- 技能点 -->
            <div>
              <div class="flex items-center justify-between mb-2">
                <span class="text-purple-400 font-semibold">技能点</span>
                <span class="text-white font-bold">{{ skillPoints }}</span>
              </div>
              <div class="flex gap-1">
                <div v-for="i in 10" :key="i" class="w-6 h-6 rounded"
                  :class="i <= skillPoints ? 'bg-purple-500' : 'bg-gray-700'"></div>
              </div>
            </div>
          </div>
        </div>

        <!-- 右侧棋盘区域 -->
        <div class="lg:w-2/3">
          <div class="bg-white/10 backdrop-blur-md rounded-3xl shadow-2xl border border-white/20 overflow-hidden">
            <!-- 棋盘标题 -->
            <div class="p-6 border-b border-white/10 flex items-center justify-between">
              <h2 class="text-xl font-bold text-white">连连看棋盘</h2>
              <div class="flex items-center gap-4">
                <div class="flex items-center gap-2">
                  <div class="w-4 h-4 rounded-full bg-red-500"></div>
                  <span class="text-gray-300 text-sm">攻击</span>
                </div>
                <div class="flex items-center gap-2">
                  <div class="w-4 h-4 rounded-full bg-blue-500"></div>
                  <span class="text-gray-300 text-sm">防御</span>
                </div>
                <div class="flex items-center gap-2">
                  <div class="w-4 h-4 rounded-full bg-purple-500"></div>
                  <span class="text-gray-300 text-sm">技能</span>
                </div>
              </div>
            </div>

            <!-- 棋盘 -->
            <div class="p-6">
              <div class="grid gap-2" :style="{ gridTemplateColumns: `repeat(${boardSize}, minmax(0, 1fr))` }">
                <div v-for="(cell, index) in board" :key="index"
                  @click="selectCell(index)"
                  class="aspect-square rounded-xl cursor-pointer transition-all duration-200 flex items-center justify-center text-2xl font-bold"
                  :class="getCellClass(cell, index)">
                  <span v-if="cell.type === 'attack'" class="text-red-400">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
                    </svg>
                  </span>
                  <span v-else-if="cell.type === 'defense'" class="text-blue-400">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                    </svg>
                  </span>
                  <span v-else-if="cell.type === 'skill'" class="text-purple-400">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
                    </svg>
                  </span>
                </div>
              </div>
            </div>

            <!-- 当前选择信息 -->
            <div v-if="selectedCells.length > 0" class="p-6 border-t border-white/10">
              <div class="flex items-center justify-between">
                <div>
                  <span class="text-gray-400">已选择: </span>
                  <span class="text-white font-bold">{{ selectedCells.length }} 个</span>
                  <span class="text-gray-400 ml-4">类型: </span>
                  <span class="font-bold" :class="getTypeColor(currentChainType)">{{ getTypeName(currentChainType) }}</span>
                </div>
                <div class="flex gap-2">
                  <button @click="clearSelection" class="px-4 py-2 bg-gray-600 hover:bg-gray-500 text-white rounded-xl transition-all">
                    取消
                  </button>
                  <button @click="confirmChain" class="px-6 py-2 bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-white rounded-xl font-semibold transition-all">
                    确认连接
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- 战斗日志 -->
          <div class="mt-6 bg-white/10 backdrop-blur-md rounded-3xl shadow-2xl border border-white/20 p-6">
            <h3 class="text-lg font-bold text-white mb-4">战斗日志</h3>
            <div class="space-y-2 max-h-[200px] overflow-y-auto">
              <div v-for="(log, index) in battleLogs" :key="index"
                class="flex items-start gap-2 text-sm"
                :class="log.type === 'player' ? 'text-green-400' : log.type === 'enemy' ? 'text-red-400' : 'text-gray-400'">
                <span class="font-semibold">[{{ log.time }}]</span>
                <span>{{ log.message }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 胜利/失败弹窗 -->
      <div v-if="gameOver" class="fixed inset-0 bg-black/80 flex items-center justify-center z-50">
        <div class="bg-gradient-to-br from-slate-800 to-slate-900 rounded-3xl p-8 text-center max-w-md mx-4 border border-white/20">
          <div class="text-6xl mb-4">{{ victory ? '🎉' : '💀' }}</div>
          <h2 class="text-3xl font-bold text-white mb-4">{{ victory ? '胜利!' : '失败!' }}</h2>
          <p class="text-gray-400 mb-6">{{ victory ? '你击败了敌人!' : '你被敌人击败了...' }}</p>
          <div class="space-y-3">
            <div class="text-white">最终得分: <span class="text-amber-400 font-bold text-2xl">{{ score }}</span></div>
            <div class="text-white">回合数: <span class="text-purple-400 font-bold text-2xl">{{ turn }}</span></div>
          </div>
          <button @click="resetGame" class="mt-6 px-8 py-3 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-xl font-semibold hover:shadow-lg transition-all">
            再来一局
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

// 游戏配置
const boardSize = 8
const types = ['attack', 'defense', 'skill']

// 敌人列表
const enemies = [
  { name: '史莱姆', emoji: '🟢', maxHp: 50, attack: 5, description: '最基础的怪物' },
  { name: '哥布林', emoji: '👺', maxHp: 80, attack: 8, description: '狡猾的小怪物' },
  { name: '骷髅战士', emoji: '💀', maxHp: 120, attack: 12, description: '不死的战士' },
  { name: '火焰恶魔', emoji: '🔥', maxHp: 150, attack: 15, description: '来自地狱的火焰' },
  { name: '暗黑龙王', emoji: '🐉', maxHp: 200, attack: 20, description: '最终的BOSS' },
]

// 游戏状态
const board = ref([])
const selectedCells = ref([])
const currentChainType = ref(null)
const playerHp = ref(100)
const playerMaxHp = ref(100)
const playerShield = ref(0)
const skillPoints = ref(0)
const enemyHp = ref(0)
const enemyHit = ref(false)
const enemyAttacking = ref(false)
const currentEnemy = ref(enemies[0])
const enemyIndex = ref(0)
const turn = ref(1)
const score = ref(0)
const battleLogs = ref([])
const gameOver = ref(false)
const victory = ref(false)

// 初始化棋盘
const initBoard = () => {
  const newBoard = []
  for (let i = 0; i < boardSize * boardSize; i++) {
    newBoard.push({
      type: types[Math.floor(Math.random() * types.length)],
      selected: false
    })
  }
  board.value = newBoard
}

// 获取格子样式
const getCellClass = (cell, index) => {
  const classes = []
  
  if (cell.selected) {
    classes.push('ring-4 ring-white scale-110')
  }
  
  if (cell.type === 'attack') {
    classes.push(cell.selected ? 'bg-red-500' : 'bg-red-500/30 hover:bg-red-500/50')
  } else if (cell.type === 'defense') {
    classes.push(cell.selected ? 'bg-blue-500' : 'bg-blue-500/30 hover:bg-blue-500/50')
  } else if (cell.type === 'skill') {
    classes.push(cell.selected ? 'bg-purple-500' : 'bg-purple-500/30 hover:bg-purple-500/50')
  }
  
  return classes
}

// 获取类型颜色
const getTypeColor = (type) => {
  if (type === 'attack') return 'text-red-400'
  if (type === 'defense') return 'text-blue-400'
  if (type === 'skill') return 'text-purple-400'
  return 'text-white'
}

// 获取类型名称
const getTypeName = (type) => {
  if (type === 'attack') return '攻击'
  if (type === 'defense') return '防御'
  if (type === 'skill') return '技能'
  return '未知'
}

// 检查两个格子是否相邻
const isAdjacent = (index1, index2) => {
  const row1 = Math.floor(index1 / boardSize)
  const col1 = index1 % boardSize
  const row2 = Math.floor(index2 / boardSize)
  const col2 = index2 % boardSize
  
  return Math.abs(row1 - row2) <= 1 && Math.abs(col1 - col2) <= 1
}

// 选择格子
const selectCell = (index) => {
  if (gameOver.value) return
  
  const cell = board.value[index]
  
  // 如果已经选中，取消选中
  if (cell.selected) {
    const selectedIndex = selectedCells.value.indexOf(index)
    if (selectedIndex === selectedCells.value.length - 1) {
      cell.selected = false
      selectedCells.value.pop()
      if (selectedCells.value.length === 0) {
        currentChainType.value = null
      }
    }
    return
  }
  
  // 如果是第一个选中的格子
  if (selectedCells.value.length === 0) {
    cell.selected = true
    selectedCells.value.push(index)
    currentChainType.value = cell.type
    return
  }
  
  // 检查是否与上一个选中的格子相邻
  const lastIndex = selectedCells.value[selectedCells.value.length - 1]
  if (!isAdjacent(index, lastIndex)) {
    return
  }
  
  // 检查类型是否相同
  if (cell.type !== currentChainType.value) {
    return
  }
  
  // 选中格子
  cell.selected = true
  selectedCells.value.push(index)
}

// 清除选择
const clearSelection = () => {
  selectedCells.value.forEach(index => {
    board.value[index].selected = false
  })
  selectedCells.value = []
  currentChainType.value = null
}

// 确认连接
const confirmChain = () => {
  if (selectedCells.value.length < 3) {
    addLog('system', '至少需要连接3个相同的点!')
    clearSelection()
    return
  }
  
  const count = selectedCells.value.length
  const type = currentChainType.value
  
  // 计算效果
  const baseValue = count * 2
  const bonus = count > 5 ? Math.floor(count * 1.5) : 0
  const totalValue = baseValue + bonus
  
  // 应用效果
  if (type === 'attack') {
    enemyHp.value = Math.max(0, enemyHp.value - totalValue)
    enemyHit.value = true
    setTimeout(() => enemyHit.value = false, 500)
    addLog('player', `攻击造成 ${totalValue} 点伤害!`)
    score.value += totalValue * 10
  } else if (type === 'defense') {
    playerShield.value += totalValue
    addLog('player', `获得 ${totalValue} 点护盾!`)
    score.value += totalValue * 5
  } else if (type === 'skill') {
    skillPoints.value = Math.min(10, skillPoints.value + Math.floor(count / 2))
    addLog('player', `获得 ${Math.floor(count / 2)} 点技能点!`)
    score.value += count * 8
  }
  
  // 连击奖励
  if (count >= 5) {
    score.value += count * 20
    addLog('system', `连击奖励! +${count * 20} 分`)
  }
  
  // 移除已连接的格子并生成新的
  selectedCells.value.forEach(index => {
    board.value[index] = {
      type: types[Math.floor(Math.random() * types.length)],
      selected: false
    }
  })
  
  clearSelection()
  
  // 检查敌人是否死亡
  if (enemyHp.value <= 0) {
    handleEnemyDefeat()
    return
  }
  
  // 敌人回合
  setTimeout(() => enemyTurn(), 1000)
}

// 敌人回合
const enemyTurn = () => {
  if (gameOver.value) return
  
  enemyAttacking.value = true
  
  setTimeout(() => {
    let damage = currentEnemy.value.attack
    
    // 先扣除护盾
    if (playerShield.value > 0) {
      if (playerShield.value >= damage) {
        playerShield.value -= damage
        addLog('enemy', `护盾吸收了 ${damage} 点伤害!`)
      } else {
        const remaining = damage - playerShield.value
        playerShield.value = 0
        playerHp.value = Math.max(0, playerHp.value - remaining)
        addLog('enemy', `护盾吸收了 ${damage - remaining} 点伤害，受到 ${remaining} 点伤害!`)
      }
    } else {
      playerHp.value = Math.max(0, playerHp.value - damage)
      addLog('enemy', `${currentEnemy.value.name} 攻击造成 ${damage} 点伤害!`)
    }
    
    enemyAttacking.value = false
    turn.value++
    
    // 检查玩家是否死亡
    if (playerHp.value <= 0) {
      gameOver.value = true
      victory.value = false
      addLog('system', '你被击败了...')
    }
  }, 500)
}

// 处理敌人被击败
const handleEnemyDefeat = () => {
  addLog('player', `击败了 ${currentEnemy.value.name}!`)
  score.value += currentEnemy.value.maxHp * 5
  
  enemyIndex.value++
  
  if (enemyIndex.value >= enemies.length) {
    // 游戏胜利
    gameOver.value = true
    victory.value = true
    addLog('system', '恭喜你击败了所有敌人!')
  } else {
    // 下一个敌人
    currentEnemy.value = enemies[enemyIndex.value]
    enemyHp.value = currentEnemy.value.maxHp
    playerHp.value = Math.min(playerMaxHp.value, playerHp.value + 30)
    addLog('system', `新的敌人出现: ${currentEnemy.value.name}!`)
    
    // 恢复一些血量
    addLog('system', '恢复了 30 点生命值!')
  }
}

// 添加日志
const addLog = (type, message) => {
  const now = new Date()
  const time = `${now.getMinutes().toString().padStart(2, '0')}:${now.getSeconds().toString().padStart(2, '0')}`
  battleLogs.value.unshift({ type, message, time })
  if (battleLogs.value.length > 50) {
    battleLogs.value.pop()
  }
}

// 重置游戏
const resetGame = () => {
  initBoard()
  selectedCells.value = []
  currentChainType.value = null
  playerHp.value = 100
  playerShield.value = 0
  skillPoints.value = 0
  enemyIndex.value = 0
  currentEnemy.value = enemies[0]
  enemyHp.value = currentEnemy.value.maxHp
  turn.value = 1
  score.value = 0
  battleLogs.value = []
  gameOver.value = false
  victory.value = false
  addLog('system', '游戏开始! 连接3个或更多相同的点来攻击敌人!')
}

// 组件挂载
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
