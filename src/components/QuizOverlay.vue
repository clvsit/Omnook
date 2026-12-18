<template>
  <Teleport to="body">
    <div v-if="isActive" class="quiz-overlay">
      <!-- 背景遮罩 -->
      <div class="quiz-backdrop"></div>

      <!-- 答题内容区域 -->
      <div class="quiz-content">
        <!-- 头部警告 -->
        <div class="quiz-header">
          <div class="warning-icon">📚</div>
          <h2 class="quiz-title">答题解锁</h2>
          <p class="quiz-subtitle">答对题目即可继续观看视频</p>
        </div>

        <!-- 答题区域 -->
        <div class="quiz-body">
          <!-- 进度指示器 -->
          <div class="progress-indicator">
            <div class="progress-dots">
              <span
                v-for="(q, index) in totalQuestions"
                :key="index"
                class="progress-dot"
                :class="{
                  'active': index === currentQuestionIndex,
                  'correct': index < currentQuestionIndex && answeredCorrectly[index],
                  'wrong': index < currentQuestionIndex && !answeredCorrectly[index]
                }"
              ></span>
            </div>
            <span class="progress-text">{{ currentQuestionIndex + 1 }} / {{ totalQuestions }}</span>
          </div>

          <!-- 题目 -->
          <div class="question-container">
            <h3 class="question-text">{{ currentQuestion?.question }}</h3>

            <!-- 选项 -->
            <div class="options-list">
              <button
                v-for="(option, index) in currentQuestion?.options"
                :key="index"
                class="option-btn"
                :class="{
                  'selected': selectedOption === index,
                  'correct': showResult && index === currentQuestion?.correctAnswer,
                  'wrong': showResult && selectedOption === index && index !== currentQuestion?.correctAnswer
                }"
                :disabled="showResult"
                @click="selectOption(index)"
              >
                <span class="option-label">{{ ['A', 'B', 'C', 'D'][index] }}</span>
                <span class="option-text">{{ option }}</span>
              </button>
            </div>
          </div>

          <!-- 结果反馈 -->
          <div v-if="showResult" class="result-feedback" :class="{ 'is-correct': isAnswerCorrect }">
            <div class="result-icon">{{ isAnswerCorrect ? '✓' : '✗' }}</div>
            <p class="result-text">
              {{ isAnswerCorrect ? '回答正确！' : '回答错误，请重试' }}
            </p>
          </div>
        </div>

        <!-- 底部操作区 -->
        <div class="quiz-footer">
          <button
            v-if="!showResult"
            class="submit-btn"
            :disabled="selectedOption === null"
            @click="submitAnswer"
          >
            提交答案
          </button>
          <button
            v-else-if="!isAnswerCorrect"
            class="retry-btn"
            @click="retryQuestion"
          >
            重新答题
          </button>
          <button
            v-else-if="!isQuizComplete"
            class="next-btn"
            @click="nextQuestion"
          >
            下一题
          </button>
          <button
            v-else
            class="complete-btn"
            @click="completeQuiz"
          >
            完成答题，继续观看
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  isActive: {
    type: Boolean,
    default: false
  },
  questions: {
    type: Array,
    default: () => []
  },
  requiredCorrectCount: {
    type: Number,
    default: 3 // 默认需要答对3题
  }
})

const emit = defineEmits(['complete', 'update:isActive', 'fail'])

// 当前题目索引
const currentQuestionIndex = ref(0)
// 选中的选项
const selectedOption = ref(null)
// 是否显示结果
const showResult = ref(false)
// 当前答案是否正确
const isAnswerCorrect = ref(false)
// 记录每道题的回答情况
const answeredCorrectly = ref([])
// 连续错误次数
const wrongAttempts = ref(0)
// 最大允许错误次数
const maxWrongAttempts = 3

// 总题数
const totalQuestions = computed(() => props.questions.length)

// 当前题目
const currentQuestion = computed(() => {
  if (currentQuestionIndex.value < props.questions.length) {
    return props.questions[currentQuestionIndex.value]
  }
  return null
})

// 是否完成所有题目
const isQuizComplete = computed(() => {
  const correctCount = answeredCorrectly.value.filter(v => v).length
  return correctCount >= props.requiredCorrectCount
})

// 选择选项
const selectOption = (index) => {
  if (!showResult.value) {
    selectedOption.value = index
  }
}

// 提交答案
const submitAnswer = () => {
  if (selectedOption.value === null) return

  const correct = selectedOption.value === currentQuestion.value.correctAnswer
  isAnswerCorrect.value = correct
  showResult.value = true

  // 记录答题情况
  answeredCorrectly.value[currentQuestionIndex.value] = correct

  // 如果答错了，立即触发失败
  if (!correct) {
    setTimeout(() => {
      emit('fail')
      resetQuiz()
    }, 1500)
  }
}

// 重新答题
const retryQuestion = () => {
  selectedOption.value = null
  showResult.value = false
  isAnswerCorrect.value = false
}

// 下一题
const nextQuestion = () => {
  if (currentQuestionIndex.value < props.questions.length - 1) {
    currentQuestionIndex.value++
    selectedOption.value = null
    showResult.value = false
    isAnswerCorrect.value = false
  }
}

// 完成答题
const completeQuiz = () => {
  emit('complete')
  emit('update:isActive', false)
  resetQuiz()
}

// 重置答题状态
const resetQuiz = () => {
  currentQuestionIndex.value = 0
  selectedOption.value = null
  showResult.value = false
  isAnswerCorrect.value = false
  answeredCorrectly.value = []
  wrongAttempts.value = 0
}

// 当组件激活时重置状态
watch(() => props.isActive, (newVal) => {
  if (newVal) {
    resetQuiz()
  }
})
</script>

<style scoped>
.quiz-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 99999;
  display: flex;
  align-items: center;
  justify-content: center;
}

.quiz-backdrop {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(135deg, rgba(0, 0, 0, 0.95) 0%, rgba(20, 0, 40, 0.98) 100%);
  backdrop-filter: blur(10px);
}

.quiz-content {
  position: relative;
  z-index: 1;
  width: 90%;
  max-width: 600px;
  background: linear-gradient(145deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 24px;
  padding: 30px;
  box-shadow:
    0 25px 50px -12px rgba(0, 0, 0, 0.8),
    0 0 0 1px rgba(255, 255, 255, 0.1),
    0 0 100px rgba(147, 51, 234, 0.3);
  animation: quizSlideIn 0.5s ease-out;
}

@keyframes quizSlideIn {
  from {
    opacity: 0;
    transform: translateY(30px) scale(0.95);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.quiz-header {
  text-align: center;
  margin-bottom: 24px;
}

.warning-icon {
  font-size: 48px;
  margin-bottom: 12px;
  animation: bounce 2s infinite;
}

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-10px); }
}

.quiz-title {
  font-size: 24px;
  font-weight: 700;
  color: #fbbf24;
  margin-bottom: 8px;
}

.quiz-subtitle {
  font-size: 14px;
  color: #9ca3af;
}

/* 进度指示器 */
.progress-indicator {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
  padding: 0 10px;
}

.progress-dots {
  display: flex;
  gap: 8px;
}

.progress-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.2);
  transition: all 0.3s ease;
}

.progress-dot.active {
  background: #fbbf24;
  box-shadow: 0 0 10px rgba(251, 191, 36, 0.5);
  transform: scale(1.2);
}

.progress-dot.correct {
  background: #10b981;
}

.progress-dot.wrong {
  background: #ef4444;
}

.progress-text {
  font-size: 14px;
  color: #9ca3af;
  font-weight: 600;
}

/* 题目区域 */
.question-container {
  margin-bottom: 24px;
}

.question-text {
  font-size: 18px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 20px;
  line-height: 1.6;
}

.options-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.option-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  background: rgba(255, 255, 255, 0.05);
  border: 2px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  text-align: left;
}

.option-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.2);
  transform: translateX(5px);
}

.option-btn.selected {
  background: rgba(99, 102, 241, 0.2);
  border-color: #6366f1;
}

.option-btn.correct {
  background: rgba(16, 185, 129, 0.2);
  border-color: #10b981;
}

.option-btn.wrong {
  background: rgba(239, 68, 68, 0.2);
  border-color: #ef4444;
}

.option-btn:disabled {
  cursor: not-allowed;
}

.option-label {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  font-weight: 700;
  color: #9ca3af;
  flex-shrink: 0;
}

.option-btn.selected .option-label {
  background: #6366f1;
  color: #fff;
}

.option-btn.correct .option-label {
  background: #10b981;
  color: #fff;
}

.option-btn.wrong .option-label {
  background: #ef4444;
  color: #fff;
}

.option-text {
  font-size: 15px;
  color: #d1d5db;
}

/* 结果反馈 */
.result-feedback {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 16px;
  background: rgba(239, 68, 68, 0.2);
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 12px;
  margin-bottom: 20px;
  animation: resultPulse 0.5s ease;
}

.result-feedback.is-correct {
  background: rgba(16, 185, 129, 0.2);
  border-color: rgba(16, 185, 129, 0.3);
}

@keyframes resultPulse {
  0% { transform: scale(0.9); opacity: 0; }
  50% { transform: scale(1.05); }
  100% { transform: scale(1); opacity: 1; }
}

.result-icon {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #ef4444;
  border-radius: 50%;
  font-size: 18px;
  color: #fff;
  font-weight: 700;
}

.result-feedback.is-correct .result-icon {
  background: #10b981;
}

.result-text {
  font-size: 16px;
  font-weight: 600;
  color: #fca5a5;
}

.result-feedback.is-correct .result-text {
  color: #6ee7b7;
}

/* 底部按钮 */
.quiz-footer {
  display: flex;
  justify-content: center;
}

.submit-btn,
.retry-btn,
.next-btn,
.complete-btn {
  padding: 14px 32px;
  border: none;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
}

.submit-btn {
  background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
  color: #fff;
}

.submit-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(99, 102, 241, 0.4);
}

.submit-btn:disabled {
  background: rgba(255, 255, 255, 0.1);
  color: #6b7280;
  cursor: not-allowed;
}

.retry-btn {
  background: linear-gradient(135deg, #ef4444 0%, #f97316 100%);
  color: #fff;
}

.retry-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(239, 68, 68, 0.4);
}

.next-btn {
  background: linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%);
  color: #fff;
}

.next-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(59, 130, 246, 0.4);
}

.complete-btn {
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  color: #fff;
  animation: completePulse 2s infinite;
}

@keyframes completePulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.4); }
  50% { box-shadow: 0 0 0 10px rgba(16, 185, 129, 0); }
}

.complete-btn:hover {
  transform: translateY(-2px);
}
</style>
