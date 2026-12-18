<script setup>
import { computed, nextTick, ref } from 'vue'
import { ArrowLeft, ArrowRight, Check, CircleCheck, CircleX, RotateCcw, X } from '@lucide/vue'
import { createRound, isCorrect } from '../utils/brainQuiz.js'

const round = ref(createRound())
const index = ref(0)
const answers = ref([])
const selected = ref([])
const heading = ref(null)
const action = ref(null)
const current = computed(() => round.value[index.value])
const submitted = computed(() => answers.value.length > index.value)
const score = computed(() => answers.value.filter(a => a.right).length)

function choose(value) {
  if (submitted.value) return
  if (current.value.type !== '多选题') selected.value = [value]
  else if (selected.value.includes(value)) selected.value = selected.value.filter(v => v !== value)
  else selected.value.push(value)
}

function advance() {
  if (current.value && !submitted.value) {
    if (!selected.value.length) return
    answers.value.push({ values: selected.value, right: isCorrect(current.value, selected.value) })
    nextTick(() => action.value?.scrollIntoView({ block: 'nearest' }))
    return
  }
  if (current.value) index.value++
  else {
    round.value = createRound(round.value)
    answers.value = []
    index.value = 0
  }
  selected.value = []
  nextTick(() => heading.value?.focus())
}
</script>

<template>
  <section class="quiz">
    <RouterLink class="back" to="/brain-quiz"><ArrowLeft :size="17" />返回题库</RouterLink>
    <header class="mast">
      <h1>智力问答</h1>
      <span class="seal">中国<br>国学</span>
      <span class="score">已答对 <b>{{ score }}</b> 题</span>
    </header>
    <div class="paper">
      <ol class="steps" aria-label="本轮答题进度">
        <li v-for="(q, i) in round" :key="i" :aria-current="i === index ? 'step' : undefined"
          :class="answers[i] ? (answers[i].right ? 'right' : 'wrong') : { active: i === index }">
          <span class="sr-only">第 {{ i + 1 }} 题{{ answers[i] ? (answers[i].right ? '答对' : '答错') : '未答' }}</span>
        </li>
      </ol>
      <template v-if="current">
        <div class="meta">第 {{ index + 1 }} / {{ round.length }} 题 <span>{{ current.type }}</span></div>
        <h2 ref="heading" tabindex="-1" id="quiz-prompt">{{ current.prompt }}</h2>
        <p v-if="current.type === '多选题'" class="note">请选择所有正确选项，少选或多选均不得分。</p>
        <div class="options" role="group" aria-labelledby="quiz-prompt">
          <button v-for="(value, i) in current.options" :key="value" :aria-pressed="selected.includes(value)"
            :disabled="submitted" :class="{
              chosen: !submitted && selected.includes(value),
              right: submitted && current.correct.includes(value),
              wrong: submitted && selected.includes(value) && !current.correct.includes(value)
            }" @click="choose(value)">
            <span class="letter">{{ 'ABCD'[i] }}</span>{{ value }}
            <span class="mark">
              <template v-if="submitted && current.correct.includes(value)">
                <span v-if="!selected.includes(value)">漏选</span><Check :size="18" />
              </template>
              <X v-else-if="submitted && selected.includes(value)" :size="18" />
              <Check v-else-if="selected.includes(value)" :size="18" />
            </span>
          </button>
        </div>
        <div role="status">
          <div v-if="submitted" class="feedback">
            <strong :class="answers[index].right ? 'good' : 'bad'">
              <CircleCheck v-if="answers[index].right" :size="20" /><CircleX v-else :size="20" />
              {{ answers[index].right ? '答对了' : '回答有误' }}
            </strong>
            <p>正确答案为{{ current.correct.join('、') }}。{{ current.explanation }}</p>
          </div>
        </div>
      </template>
      <template v-else>
        <h2 ref="heading" tabindex="-1">本轮答对 {{ score }} / {{ round.length }} 题</h2>
        <details v-for="(q, i) in round" :key="i" :open="!answers[i].right">
          <summary><span :class="answers[i].right ? 'good' : 'bad'">{{ answers[i].right ? '答对' : '答错' }}</span>{{ q.prompt }}</summary>
          <p>你的答案：{{ answers[i].values.join('、') }}</p>
          <p v-if="!answers[i].right">正确答案：{{ q.correct.join('、') }}</p>
          <p>{{ q.explanation }}</p>
        </details>
      </template>
      <footer>
        <button ref="action" class="primary" :disabled="!!current && !selected.length" @click="advance">
          <template v-if="!current"><RotateCcw :size="18" />再来一轮</template>
          <template v-else>{{ !submitted ? '提交答案' : index === round.length - 1 ? '查看成绩' : '下一题' }}<ArrowRight :size="18" /></template>
        </button>
      </footer>
    </div>
  </section>
</template>

<style scoped>
.back { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin-bottom: 10px; color: #176555; font-size: 14px; }
.back:hover { text-decoration: underline; }
.quiz { max-width: 800px; margin: 0 auto; color: #202e32; font-variant-numeric: tabular-nums; }
.mast, h1, .meta, button, .mark, strong { display: flex; align-items: center; }
.mast { gap: 14px; margin-bottom: 22px; }
h1 { font-size: 30px; font-weight: 750; }
.seal { border: 1px solid; padding: 2px 3px; color: #a63725; font: bold 14px/1.08 SimSun, serif; border-radius: 4px; }
.score { margin-left: auto; color: #52616a; font-size: 14px; }
.score b { color: #176555; font-size: 20px; margin: 0 3px; }
.paper { padding: clamp(20px, 4vw, 44px); border: 1px solid #dfe5e5; border-radius: 16px; background: white; }
.steps { display: flex; gap: 7px; margin-bottom: 30px; }
.steps li { flex: 1; height: 5px; border-radius: 3px; background: #e7ecec; }
.steps .active { background: #80b7ab; }
.steps .right { background: #167561; }
.steps .wrong { background: #c85a40; }
.meta { gap: 14px; color: #59666e; font-size: 14px; }
.meta span { color: #176555; border-left: 1px solid #d7dddd; padding-left: 14px; font-weight: bold; }
h2 { margin-top: 16px; font: 700 clamp(21px, 2.2vw, 27px)/1.65 'Songti SC', SimSun, serif; outline: none; text-wrap: pretty; }
.note { margin-top: 8px; font-size: 14px; color: #59666e; }
.options { display: grid; gap: 12px; margin-top: 26px; }
.options button { text-align: left; gap: 14px; padding: 12px 18px; border: 1px solid #dce3e4; border-radius: 10px; min-height: 60px; font-size: 17px; transition: background-color .16s, border-color .16s; }
.letter { display: grid; place-items: center; flex: 0 0 30px; height: 30px; background: #eef2f4; color: #52616a; border-radius: 7px; font-size: 15px; font-weight: 600; }
.mark { margin-left: auto; gap: 6px; white-space: nowrap; font-size: 14px; }
.options button:disabled { cursor: default; }
.options .chosen, .options .right { border-color: #217564; background: #eff9f5; color: #135c4c; }
.chosen .letter, .right .letter { background: #176555; color: white; }
.options .wrong { border-color: #c35c49; background: #fff5f1; color: #a03928; }
.wrong .letter { background: #ac432e; color: white; }
.feedback { margin-top: 24px; }
strong { gap: 7px; }
.good { color: #176555; }
.bad { color: #a03928; }
.feedback p, details p { margin-top: 8px; color: #43545e; line-height: 1.85; }
details { padding: 18px 0; border-bottom: 1px solid #e3e9ea; }
summary { cursor: pointer; line-height: 1.8; font-weight: 600; }
summary span { margin-right: 12px; font-size: 14px; }
.primary { justify-content: center; gap: 10px; margin: 28px 0 0 auto; min-height: 46px; min-width: 154px; border-radius: 9px; background: #176555; color: white; font-weight: 600; }
.primary:disabled { background: #e7edee; color: #54646c; }
:is(button, summary):focus-visible { outline: 3px solid #438f80; outline-offset: 3px; }
@media (hover: hover) {
  .options button:enabled:hover { border-color: #217564; background: #f0f8f6; }
  .primary:enabled:hover { background: #104f42; }
}
@media (max-width: 560px) {
  h1 { font-size: 25px; }
  .mast { gap: 10px; margin-bottom: 16px; }
  .steps { margin-bottom: 22px; }
  .options button { padding: 10px 12px; gap: 9px; font-size: 16px; min-height: 54px; }
  .primary { width: 100%; margin-top: 22px; }
}
@media (prefers-reduced-motion: reduce) {
  .options button { transition: none; }
}
</style>
