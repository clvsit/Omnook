<script setup>
import { ArrowRight } from '@lucide/vue'
import { questions } from '../utils/brainQuiz.js'
</script>

<template>
  <section class="banks">
    <h1>智力问答</h1>
    <p>选择题库，开始答题。</p>
    <RouterLink class="bank" :to="{ name: 'guoxueQuiz' }">
      <div class="cover" aria-hidden="true"><span>國學</span></div>
      <div>
        <h2>中国国学</h2>
        <p>从先秦典籍到唐宋诗文，答完每题即可查看解析。</p>
        <p class="info">共 {{ questions.length }} 题 · 每轮 5 题 · 单选、多选、判断</p>
        <strong>开始答题 <ArrowRight :size="18" /></strong>
      </div>
    </RouterLink>
  </section>
</template>

<style scoped>
.banks { max-width: 800px; margin: 0 auto; color: #202e32; }
h1 { font-size: 30px; font-weight: 750; }
p { margin-top: 6px; color: #53646a; line-height: 1.75; }
.bank { display: flex; align-items: center; gap: 32px; margin-top: 26px; padding: 32px; border: 1px solid #dfe5e5; border-radius: 16px; background: white; }
.bank:hover { border-color: #388373; }
.bank:focus-visible { outline: 3px solid #438f80; outline-offset: 3px; }
.cover { flex: none; width: 126px; height: 174px; background: #19594f; border-radius: 3px 7px 7px 3px; padding: 14px; box-shadow: inset 9px 0 #134a42, inset 11px 0 #40776e; }
.cover span { display: block; margin-left: auto; writing-mode: vertical-rl; padding: 10px 4px; background: #faf3df; color: #233d36; font: bold 23px/1.25 SimSun, serif; letter-spacing: 5px; border: 3px double #9d855c; }
h2 { font: bold 26px/1.5 'Songti SC', SimSun, serif; }
.info { font-size: 14px; }
strong { display: inline-flex; align-items: center; gap: 10px; color: #176555; margin-top: 20px; }
@media (max-width: 600px) {
  .bank { align-items: start; padding: 20px 16px; gap: 16px; }
  .cover { width: 64px; height: 94px; padding: 7px; }
  .cover span { font-size: 16px; padding: 6px 1px; }
  h2 { font-size: 22px; }
  p { font-size: 14px; }
}
</style>
