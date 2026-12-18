<template>
  <Teleport to="body">
    <div v-if="isActive" class="punishment-overlay">
      <!-- 全屏视频容器 -->
      <div class="fullscreen-video-wrapper" ref="fullscreenContainer">
        <video
          ref="punishmentVideoPlayer"
          class="fullscreen-video"
          :src="punishmentVideoUrl"
          controls
          autoplay
          playsinline
          preload="metadata"
          @play="onPunishmentPlay"
          @pause="onPunishmentPause"
          @ended="onPunishmentEnded"
          @timeupdate="onPunishmentTimeUpdate"
          @loadedmetadata="onVideoLoaded"
        ></video>

        <div id="click" @click="clickEnter"></div>

        <!-- 顶部警告信息 -->
        <div class="punishment-header">
          <div class="warning-icon">⚠️</div>
          <div class="warning-text">
            <h2>检测到频繁切换视频</h2>
            <p>请完整观看完这个视频</p>
          </div>
        </div>

        <!-- 底部进度和状态 -->
        <div class="punishment-footer">
          <!-- 进度条 -->
          <div class="progress-container">
            <div class="progress-bar">
              <div class="progress-fill" :style="{ width: watchProgress + '%' }"></div>
            </div>
            <p class="progress-text">
              {{ formatTime(currentWatchTime) }} / {{ formatTime(videoDuration) }}
            </p>
          </div>

          <!-- 观看状态 -->
          <div class="status-badge" :class="{ 'is-complete': isVideoComplete }">
            <span v-if="!isVideoComplete">👀 强制观看中...</span>
            <span v-else>✓ 观看完成，即将关闭...</span>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, onUnmounted, watch } from 'vue'

const props = defineProps({
  isActive: {
    type: Boolean,
    default: false
  },
  punishmentVideoUrl: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['complete', 'update:isActive'])

// 引用
const fullscreenContainer = ref(null)
const punishmentVideoPlayer = ref(null)

// 观看状态
const currentWatchTime = ref(0)
const videoDuration = ref(0)
const isWatching = ref(false)
const isVideoComplete = ref(false)
let resumeTimer = null
let completionTimer = null
let activationTimer = null
let fullscreenTimer = null
let releasingMedia = false

// 计算观看进度
const watchProgress = computed(() => {
  if (videoDuration.value <= 0) return 0
  return Math.min((currentWatchTime.value / videoDuration.value) * 100, 100)
})

// 格式化时间
const formatTime = (seconds) => {
  if (!seconds || isNaN(seconds)) return '00:00'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

// 进入全屏模式
const enterFullscreen = async () => {
  const container = fullscreenContainer.value
  if (!container) return

  // 检查是否已经在全屏状态
  const isFullscreen = document.fullscreenElement ||
    document.webkitFullscreenElement ||
    document.mozFullScreenElement ||
    document.msFullscreenElement

  if (isFullscreen) return

  try {
    if (container.requestFullscreen) {
      await container.requestFullscreen()
    } else if (container.webkitRequestFullscreen) {
      await container.webkitRequestFullscreen()
    } else if (container.mozRequestFullScreen) {
      await container.mozRequestFullScreen()
    } else if (container.msRequestFullscreen) {
      await container.msRequestFullscreen()
    }
  } catch (error) {
    // 静默处理错误，避免控制台报错
    console.log('全屏请求被阻止（需要用户交互）')
  }
}

// 退出全屏模式
const exitFullscreen = async () => {
  try {
    if (document.exitFullscreen) {
      await document.exitFullscreen()
    } else if (document.webkitExitFullscreen) {
      await document.webkitExitFullscreen()
    } else if (document.mozCancelFullScreen) {
      await document.mozCancelFullScreen()
    } else if (document.msExitFullscreen) {
      await document.msExitFullscreen()
    }
  } catch (error) {
    console.log('退出全屏失败:', error)
  }
}

// 视频元数据加载完成
const onVideoLoaded = () => {
  if (punishmentVideoPlayer.value) {
    videoDuration.value = punishmentVideoPlayer.value.duration || 0
  }
}

// 播放事件
const onPunishmentPlay = () => {
  isWatching.value = true
}

// 暂停事件 - 自动恢复播放
const onPunishmentPause = () => {
  isWatching.value = false
  if (!releasingMedia && !isVideoComplete.value && punishmentVideoPlayer.value) {
    clearTimeout(resumeTimer)
    resumeTimer = setTimeout(() => {
      punishmentVideoPlayer.value?.play().catch(() => {})
    }, 100)
  }
}

// 播放结束事件 - 视频完整播放完毕
const onPunishmentEnded = () => {
  isWatching.value = false
  isVideoComplete.value = true
  currentWatchTime.value = videoDuration.value

  // 延迟2秒后自动关闭
  clearTimeout(completionTimer)
  completionTimer = setTimeout(() => {
    completePunishment()
  }, 2000)
}

// 时间更新事件
const onPunishmentTimeUpdate = () => {
  if (punishmentVideoPlayer.value) {
    currentWatchTime.value = punishmentVideoPlayer.value.currentTime || 0

    // 检查是否播放完成
    if (videoDuration.value > 0 && currentWatchTime.value >= videoDuration.value - 0.5) {
      if (!isVideoComplete.value) {
        isVideoComplete.value = true
        clearTimeout(completionTimer)
        completionTimer = setTimeout(() => {
          completePunishment()
        }, 2000)
      }
    }
  }
}

// 完成惩罚
const completePunishment = async () => {
  // 退出全屏
  await exitFullscreen()

  // 暂停视频
  releasePunishmentVideo()

  // 重置状态
  currentWatchTime.value = 0
  videoDuration.value = 0
  isWatching.value = false
  isVideoComplete.value = false

  // 触发完成事件
  emit('complete')
  emit('update:isActive', false)
}

const clearMediaTimers = () => {
  clearTimeout(resumeTimer)
  clearTimeout(completionTimer)
  clearTimeout(activationTimer)
  clearTimeout(fullscreenTimer)
  resumeTimer = completionTimer = activationTimer = fullscreenTimer = null
}

const releasePunishmentVideo = () => {
  const player = punishmentVideoPlayer.value
  if (!player) return
  releasingMedia = true
  try {
    player.pause()
    player.removeAttribute('src')
    player.load()
  } catch {
    // DOM 销毁期间忽略媒体释放错误。
  } finally {
    releasingMedia = false
  }
}

// 当惩罚激活时自动全屏并播放
watch(() => props.isActive, async (newVal) => {
  if (newVal) {
    isVideoComplete.value = false
    currentWatchTime.value = 0

    // 等待DOM更新
    clearTimeout(activationTimer)
    activationTimer = setTimeout(async () => {
      // 先进入全屏
      await enterFullscreen()

      // 然后播放视频
      if (punishmentVideoPlayer.value) {
        punishmentVideoPlayer.value.play().catch(() => {})
      }
    }, 100)
  } else {
    clearMediaTimers()
    releasePunishmentVideo()
  }
})

// 监听全屏变化，防止用户退出全屏
let fullscreenRetryCount = 0
const MAX_FULLSCREEN_RETRIES = 3

const handleFullscreenChange = () => {
  if (!props.isActive) return

  const isFullscreen = document.fullscreenElement ||
    document.webkitFullscreenElement ||
    document.mozFullScreenElement ||
    document.msFullscreenElement

  // 如果不在全屏状态且惩罚还在进行，尝试重新进入全屏
  if (!isFullscreen && !isVideoComplete.value) {
    // 限制重试次数，避免无限循环
    if (fullscreenRetryCount < MAX_FULLSCREEN_RETRIES) {
      fullscreenRetryCount++
      // 使用 setTimeout 给用户一点时间来触发交互
      clearTimeout(fullscreenTimer)
      fullscreenTimer = setTimeout(() => {
        enterFullscreen()
      }, 10)
    }
    document.getElementById('click')?.click()
  } else if (isFullscreen) {
    // 成功进入全屏，重置计数器
    fullscreenRetryCount = 0
  }
}

// 阻止鼠标右键菜单
const handleContextMenu = (e) => {
  e.preventDefault()
  return false
}

// 阻止页面可见性变化（防止切换标签页）
const handleVisibilityChange = () => {
  if (document.hidden && props.isActive && !isVideoComplete.value) {
    // 页面被隐藏时，尝试保持全屏
    enterFullscreen()
  }
}

// 组件挂载时添加全屏监听和键盘监听
watch(() => props.isActive, (newVal) => {
  if (newVal) {
    document.addEventListener('fullscreenchange', handleFullscreenChange)
    document.addEventListener('webkitfullscreenchange', handleFullscreenChange)
    document.addEventListener('mozfullscreenchange', handleFullscreenChange)
    document.addEventListener('MSFullscreenChange', handleFullscreenChange)
    // 添加键盘禁用
    addKeyboardBlocker()
    // 添加右键菜单禁用
    document.addEventListener('contextmenu', handleContextMenu, true)
    // 添加页面可见性监听
    document.addEventListener('visibilitychange', handleVisibilityChange)
  } else {
    document.removeEventListener('fullscreenchange', handleFullscreenChange)
    document.removeEventListener('webkitfullscreenchange', handleFullscreenChange)
    document.removeEventListener('mozfullscreenchange', handleFullscreenChange)
    document.removeEventListener('MSFullscreenChange', handleFullscreenChange)
    // 移除键盘禁用
    removeKeyboardBlocker()
    // 移除右键菜单禁用
    document.removeEventListener('contextmenu', handleContextMenu, true)
    // 移除页面可见性监听
    document.removeEventListener('visibilitychange', handleVisibilityChange)
  }
})

// 禁用键盘事件
const handleKeyDown = (e) => {
  // 特别处理 ESC 键（全屏退出键）
  if (e.key === 'Escape' || e.keyCode === 27) {
    console.log('用户尝试退出全屏，已阻止')
    e.preventDefault()
    e.stopPropagation()
    // 尝试重新进入全屏（如果允许的话）
    try {
      enterFullscreen()
    } catch (err) {
      // 忽略错误
    }
    return false
  }

  // 阻止所有其他键盘事件
  e.preventDefault()
  e.stopPropagation()
  return false
}

// 添加键盘监听
const addKeyboardBlocker = () => {
  document.addEventListener('keydown', handleKeyDown, true)
  document.addEventListener('keypress', handleKeyDown, true)
  document.addEventListener('keyup', handleKeyDown, true)
}

// 移除键盘监听
const removeKeyboardBlocker = () => {
  document.removeEventListener('keydown', handleKeyDown, true)
  document.removeEventListener('keypress', handleKeyDown, true)
  document.removeEventListener('keyup', handleKeyDown, true)
}

// 组件卸载时清理
onUnmounted(() => {
  clearMediaTimers()
  releasePunishmentVideo()
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
  document.removeEventListener('webkitfullscreenchange', handleFullscreenChange)
  document.removeEventListener('mozfullscreenchange', handleFullscreenChange)
  document.removeEventListener('MSFullscreenChange', handleFullscreenChange)
  removeKeyboardBlocker()
  document.removeEventListener('contextmenu', handleContextMenu, true)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
})
</script>

<style scoped>
.punishment-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 99999;
  background: #000;
}

.fullscreen-video-wrapper {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background: #000;
  display: flex;
  flex-direction: column;
}

.fullscreen-video {
  flex: 1;
  width: 100%;
  height: 100%;
  object-fit: contain;
  background: #000;
}

/* 顶部警告信息 */
.punishment-header {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  padding: 20px 30px;
  background: linear-gradient(to bottom, rgba(0, 0, 0, 0.9) 0%, rgba(0, 0, 0, 0.6) 60%, transparent 100%);
  display: flex;
  align-items: center;
  gap: 15px;
  z-index: 10;
  pointer-events: none;
}

.warning-icon {
  font-size: 36px;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.1); opacity: 0.8; }
}

.warning-text h2 {
  font-size: 20px;
  font-weight: 700;
  color: #fbbf24;
  margin: 0;
  text-shadow: 0 2px 4px rgba(0, 0, 0, 0.8);
}

.warning-text p {
  font-size: 14px;
  color: #d1d5db;
  margin: 4px 0 0 0;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.8);
}

/* 底部进度和状态 */
.punishment-footer {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 30px;
  background: linear-gradient(to top, rgba(0, 0, 0, 0.9) 0%, rgba(0, 0, 0, 0.6) 60%, transparent 100%);
  z-index: 10;
  pointer-events: none;
}

.progress-container {
  margin-bottom: 15px;
}

.progress-bar {
  width: 100%;
  height: 6px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 3px;
  overflow: hidden;
  margin-bottom: 8px;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #f59e0b 0%, #ef4444 50%, #10b981 100%);
  border-radius: 3px;
  transition: width 0.3s ease;
  box-shadow: 0 0 10px rgba(245, 158, 11, 0.5);
}

.progress-text {
  text-align: center;
  color: #9ca3af;
  font-size: 14px;
  margin: 0;
  font-variant-numeric: tabular-nums;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 10px 20px;
  background: rgba(239, 68, 68, 0.3);
  border: 1px solid rgba(239, 68, 68, 0.5);
  border-radius: 20px;
  color: #fca5a5;
  font-size: 14px;
  font-weight: 600;
  backdrop-filter: blur(10px);
  transition: all 0.3s ease;
  margin: 0 auto;
  display: block;
  width: fit-content;
}

.status-badge.is-complete {
  background: rgba(16, 185, 129, 0.3);
  border-color: rgba(16, 185, 129, 0.5);
  color: #6ee7b7;
}

/* 全屏时的样式优化 */
:fullscreen .fullscreen-video-wrapper {
  width: 100vw;
  height: 100vh;
}

:-webkit-full-screen .fullscreen-video-wrapper {
  width: 100vw;
  height: 100vh;
}

:-moz-full-screen .fullscreen-video-wrapper {
  width: 100vw;
  height: 100vh;
}

:-ms-fullscreen .fullscreen-video-wrapper {
  width: 100vw;
  height: 100vh;
}
</style>
