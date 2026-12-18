<template>
  <div class="novel-scope">
    <div v-if="disabled" class="novel-disabled">
      <p>NOVEL STUDIO</p>
      <h1>写作间已关闭</h1>
      <p>在 <code>model-config.json</code> 把 <code>novels.enabled</code> 设为 true 后再打开。</p>
      <RouterLink to="/home">返回工作台</RouterLink>
    </div>
    <RouterView v-else />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { getNovelStatus } from './api.js'

const disabled = ref(false)

onMounted(async () => {
  try {
    const data = await getNovelStatus()
    disabled.value = data.enabled === false
  } catch {
    disabled.value = false
  }
})
</script>

<style scoped>
.novel-scope {
  min-height: 100%;
}
.novel-disabled {
  max-width: 520px;
  padding: 48px 8px;
}
.novel-disabled > p:first-child {
  margin: 0;
  color: #b45309;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.16em;
}
.novel-disabled h1 {
  margin: 8px 0 12px;
  font-size: 28px;
  color: #1c1917;
}
.novel-disabled p {
  color: #57534e;
  font-size: 14px;
  line-height: 1.6;
}
.novel-disabled a {
  display: inline-flex;
  margin-top: 18px;
  color: #9a3412;
  font-weight: 700;
  text-decoration: none;
}
.novel-disabled code {
  font-size: 12px;
  background: #f5f5f4;
  padding: 1px 5px;
  border-radius: 4px;
}
</style>
