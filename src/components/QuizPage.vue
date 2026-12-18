<template>
  <div class="quiz-page">
    <div class="quiz-container">
      <!-- 头部 -->
      <div class="quiz-page-header">
        <div class="header-icon">🎯</div>
        <h1>知识挑战</h1>
        <p>答对题目获得奖励，答错将接受惩罚</p>
      </div>

      <!-- 答题区域 -->
      <div v-if="!isQuizFinished" class="quiz-game-area">
        <!-- 进度 -->
        <div class="quiz-progress">
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: progressPercent + '%' }"></div>
          </div>
          <span class="progress-text">题目 {{ currentIndex + 1 }} / {{ questions.length }}</span>
        </div>

        <!-- 题目 -->
        <div class="question-card">
          <h2 class="question-title">{{ currentQuestion?.question }}</h2>

          <div class="options-grid">
            <button
              v-for="(option, index) in currentQuestion?.options"
              :key="index"
              class="option-card"
              :class="{
                'selected': selectedOption === index,
                'correct': showAnswer && index === currentQuestion?.correctAnswer,
                'wrong': showAnswer && selectedOption === index && index !== currentQuestion?.correctAnswer
              }"
              :disabled="showAnswer"
              @click="selectOption(index)"
            >
              <span class="option-letter">{{ ['A', 'B', 'C', 'D'][index] }}</span>
              <span class="option-content">{{ option }}</span>
            </button>
          </div>
        </div>

        <!-- 答案反馈 -->
        <div v-if="showAnswer" class="answer-feedback" :class="{ 'correct': isCorrect, 'wrong': !isCorrect }">
          <div class="feedback-icon">{{ isCorrect ? '🎉' : '😅' }}</div>
          <p class="feedback-text">
            {{ isCorrect ? '回答正确！' : '回答错误，即将进入惩罚环节...' }}
          </p>
        </div>

        <!-- 操作按钮 -->
        <div class="action-area">
          <button
            v-if="!showAnswer"
            class="submit-answer-btn"
            :disabled="selectedOption === null"
            @click="submitAnswer"
          >
            确认答案
          </button>
        </div>
      </div>

      <!-- 完成状态 -->
      <div v-else class="quiz-complete">
        <div class="complete-icon">🏆</div>
        <h2>恭喜完成所有题目！</h2>
        <p>你答对了 {{ correctCount }} / {{ questions.length }} 道题</p>
        <button class="restart-btn" @click="restartQuiz">
          重新开始
        </button>
      </div>
    </div>

    <!-- 视频惩罚遮罩层 -->
    <PunishmentOverlay
      v-model:isActive="showPunishment"
      :punishmentVideoUrl="punishmentVideoUrl"
      @complete="onPunishmentComplete"
    />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import PunishmentOverlay from './PunishmentOverlay.vue'

import { MEDIA_API_BASE } from '../api/client.js'

const API_BASE = MEDIA_API_BASE

const props = defineProps({
  punishmentVideos: {
    type: Array,
    default: () => []
  }
})

// 题库
const questions = ref([
  {
    question: '视频库中包含哪种类型的视频？',
    options: ['电影片段', '舞蹈视频', '纪录片', '教育视频'],
    correctAnswer: 1
  },
  {
    question: '视频库中最常见的表演者是谁？',
    options: ['七毒喵', '十元酱', '慕慕有奶糖', '以上都是'],
    correctAnswer: 3
  },
  {
    question: '从提取的帧图片中，我们可以看到什么内容？',
    options: ['风景照片', '舞蹈场景', '动物世界', '美食制作'],
    correctAnswer: 1
  },
  {
    question: '视频库中的视频主要是什么风格？',
    options: ['古风', '现代流行', '民族舞', '街舞'],
    correctAnswer: 1
  },
  {
    question: '提取的帧图片是从哪里获取的？',
    options: ['电影', '视频文件', '网络图片', '摄像头'],
    correctAnswer: 1
  },
  {
    question: '视频库中包含哪种类型的服装？',
    options: ['旗袍', '女仆装', '水手服', '以上都是'],
    correctAnswer: 3
  },
  {
    question: '提取的帧图片文件名中包含什么信息？',
    options: ['时间戳', '视频名称', '表演者姓名', '视频长度'],
    correctAnswer: 0
  },
  {
    question: '视频库中的视频主要是什么格式？',
    options: ['MP4', 'AVI', 'MOV', 'WMV'],
    correctAnswer: 0
  },
  {
    question: '提取的帧图片保存在哪个目录？',
    options: ['src/assets', 'public', 'my_extracted_frames', 'video_frames'],
    correctAnswer: 2
  },
  {
    question: '视频库中是否包含竖屏视频？',
    options: ['是的', '不是', '不确定', '只有横屏'],
    correctAnswer: 0
  }
])

// 状态
const currentIndex = ref(0)
const selectedOption = ref(null)
const showAnswer = ref(false)
const isCorrect = ref(false)
const isQuizFinished = ref(false)
const correctCount = ref(0)
const showPunishment = ref(false)
const punishmentVideoUrl = ref('')

// 计算属性
const currentQuestion = computed(() => questions.value[currentIndex.value])
const progressPercent = computed(() => ((currentIndex.value + 1) / questions.value.length) * 100)

// 选择选项
const selectOption = (index) => {
  if (!showAnswer.value) {
    selectedOption.value = index
  }
}

// 提交答案
const submitAnswer = () => {
  if (selectedOption.value === null) return

  const correct = selectedOption.value === currentQuestion.value.correctAnswer
  isCorrect.value = correct
  showAnswer.value = true

  if (correct) {
    correctCount.value++
    // 答对了，2秒后进入下一题
    setTimeout(() => {
      nextQuestion()
    }, 1500)
  } else {
    // 答错了，触发视频惩罚
    setTimeout(() => {
      triggerPunishment()
    }, 1500)
  }
}

// 下一题
const nextQuestion = () => {
  if (currentIndex.value < questions.value.length - 1) {
    currentIndex.value++
    selectedOption.value = null
    showAnswer.value = false
    isCorrect.value = false
  } else {
    isQuizFinished.value = true
  }
}

// 触发视频惩罚
const triggerPunishment = () => {
  if (props.punishmentVideos.length === 0) {
    // 如果没有惩罚视频，直接跳过
    nextQuestion()
    return
  }

  // 随机选择一个惩罚视频
  const randomIndex = Math.floor(Math.random() * props.punishmentVideos.length)
  const video = props.punishmentVideos[randomIndex]

  // 构建视频URL
  punishmentVideoUrl.value = getVideoPath(video)
  showPunishment.value = true
}

// 获取视频路径
const getVideoPath = (videoName) => {
  return `${API_BASE}/api/video/file/${encodeURIComponent(videoName)}`
}

// 惩罚完成回调
const onPunishmentComplete = () => {
  showPunishment.value = false
  // 惩罚完成后进入下一题
  nextQuestion()
}

// 重新开始
const restartQuiz = () => {
  currentIndex.value = 0
  selectedOption.value = null
  showAnswer.value = false
  isCorrect.value = false
  isQuizFinished.value = false
  correctCount.value = 0
  showPunishment.value = false

  // 打乱题目顺序
  shuffleQuestions()
}

// 打乱题目
const shuffleQuestions = () => {
  for (let i = questions.value.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [questions.value[i], questions.value[j]] = [questions.value[j], questions.value[i]]
  }
}

// 初始化打乱题目
shuffleQuestions()
</script>

<style scoped>
.quiz-page {
  min-height: 100%;
  padding: 20px;
}

.quiz-container {
  max-width: 800px;
  margin: 0 auto;
  background: linear-gradient(145deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 24px;
  padding: 40px;
  box-shadow:
    0 25px 50px -12px rgba(0, 0, 0, 0.5),
    0 0 0 1px rgba(255, 255, 255, 0.1);
}

.quiz-page-header {
  text-align: center;
  margin-bottom: 40px;
}

.header-icon {
  font-size: 64px;
  margin-bottom: 16px;
  animation: bounce 2s infinite;
}

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-10px); }
}

.quiz-page-header h1 {
  font-size: 32px;
  font-weight: 700;
  color: #fbbf24;
  margin-bottom: 8px;
}

.quiz-page-header p {
  font-size: 16px;
  color: #9ca3af;
}

/* 进度条 */
.quiz-progress {
  margin-bottom: 30px;
}

.progress-bar {
  width: 100%;
  height: 8px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 4px;
  overflow: hidden;
  margin-bottom: 10px;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #6366f1 0%, #8b5cf6 100%);
  border-radius: 4px;
  transition: width 0.5s ease;
}

.progress-text {
  font-size: 14px;
  color: #9ca3af;
  text-align: center;
  display: block;
}

/* 题目卡片 */
.question-card {
  background: rgba(255, 255, 255, 0.05);
  border-radius: 20px;
  padding: 30px;
  margin-bottom: 30px;
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.question-title {
  font-size: 22px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 24px;
  line-height: 1.5;
}

/* 选项网格 */
.options-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.option-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.05);
  border: 2px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  text-align: left;
}

.option-card:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.2);
  transform: translateY(-2px);
}

.option-card.selected {
  background: rgba(99, 102, 241, 0.2);
  border-color: #6366f1;
}

.option-card.correct {
  background: rgba(16, 185, 129, 0.2);
  border-color: #10b981;
}

.option-card.wrong {
  background: rgba(239, 68, 68, 0.2);
  border-color: #ef4444;
}

.option-card:disabled {
  cursor: not-allowed;
}

.option-letter {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 10px;
  font-weight: 700;
  font-size: 18px;
  color: #9ca3af;
  flex-shrink: 0;
}

.option-card.selected .option-letter {
  background: #6366f1;
  color: #fff;
}

.option-card.correct .option-letter {
  background: #10b981;
  color: #fff;
}

.option-card.wrong .option-letter {
  background: #ef4444;
  color: #fff;
}

.option-content {
  font-size: 16px;
  color: #d1d5db;
}

/* 答案反馈 */
.answer-feedback {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 20px;
  border-radius: 12px;
  margin-bottom: 20px;
  animation: feedbackSlideIn 0.5s ease;
}

.answer-feedback.correct {
  background: rgba(16, 185, 129, 0.2);
  border: 1px solid rgba(16, 185, 129, 0.3);
}

.answer-feedback.wrong {
  background: rgba(239, 68, 68, 0.2);
  border: 1px solid rgba(239, 68, 68, 0.3);
}

@keyframes feedbackSlideIn {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.feedback-icon {
  font-size: 32px;
}

.feedback-text {
  font-size: 18px;
  font-weight: 600;
  color: #fff;
}

/* 操作区域 */
.action-area {
  display: flex;
  justify-content: center;
}

.submit-answer-btn {
  padding: 16px 48px;
  background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
  border: none;
  border-radius: 12px;
  color: #fff;
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
}

.submit-answer-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(99, 102, 241, 0.4);
}

.submit-answer-btn:disabled {
  background: rgba(255, 255, 255, 0.1);
  color: #6b7280;
  cursor: not-allowed;
}

/* 完成状态 */
.quiz-complete {
  text-align: center;
  padding: 40px;
}

.complete-icon {
  font-size: 80px;
  margin-bottom: 20px;
  animation: trophyBounce 1s ease infinite;
}

@keyframes trophyBounce {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}

.quiz-complete h2 {
  font-size: 28px;
  font-weight: 700;
  color: #fbbf24;
  margin-bottom: 12px;
}

.quiz-complete p {
  font-size: 18px;
  color: #9ca3af;
  margin-bottom: 30px;
}

.restart-btn {
  padding: 16px 40px;
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  border: none;
  border-radius: 12px;
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
}

.restart-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(16, 185, 129, 0.4);
}

/* 响应式 */
@media (max-width: 640px) {
  .quiz-container {
    padding: 24px;
  }

  .options-grid {
    grid-template-columns: 1fr;
  }

  .quiz-page-header h1 {
    font-size: 24px;
  }
}
</style>
