<template>
  <section class="penalty-settings">
    <h2>提前退出惩罚</h2><p>用于全站观看任务中的退出转盘。可在开始挑战前调整列表，抽签后结果固定。</p>
    <details><summary>管理惩罚列表（{{ options.length }} 项）</summary>
      <div v-for="(item, index) in options" :key="item.id" class="penalty-edit-row">
        <label>名称<input v-model="item.label" maxlength="40" :aria-label="`惩罚 ${index + 1} 名称`" /></label><label>类别<input v-model="item.category" maxlength="20" /></label><label>权重<input v-model.number="item.weight" type="number" min="0" max="1000" /></label><button :aria-label="`删除惩罚 ${index + 1}`" @click="options.splice(index, 1)">删除</button>
        <label class="penalty-details">具体任务<textarea v-model="item.details" maxlength="300" rows="2"></textarea></label>
      </div>
      <div class="penalty-actions"><button :disabled="options.length >= 24" @click="add">添加惩罚</button><button class="save-penalties" @click="save">保存惩罚列表</button></div><p class="penalty-hint">至少保留两项有效条目，权重为 0 的条目不参与。修改后记得保存。</p>
    </details>
    <p v-if="message" role="status">{{ message }}</p>
    <h3>我的惩罚任务</h3><p v-if="!tasks.length" class="penalty-hint">暂无任务。接受退出惩罚后会记录在这里。</p>
    <ul v-else class="penalty-tasks"><li v-for="task in tasks" :key="task.id"><div class="task-heading"><label><input type="checkbox" :checked="task.completed" @change="completeTask(task.id, $event.target.checked)" /><strong :class="{ done: task.completed }">{{ task.label }}</strong></label><button v-if="task.completed" type="button" class="delete-task" :aria-label="`删除已完成任务：${task.label}`" @click="deleteTask(task.id)">删除</button></div><p>{{ task.details }}</p><small>{{ new Date(task.acceptedAt).toLocaleString('zh-CN') }} · {{ task.videoTitle }}</small></li></ul>
  </section>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { DEFAULT_EXIT_PENALTIES, PENALTY_LIST_KEY, PENALTY_TASKS_KEY, readPenaltyTasks, validPenaltyList } from '../utils/exitPenalties.js'
const options = ref(DEFAULT_EXIT_PENALTIES.map(item => ({ ...item })))
const tasks = ref([])
const message = ref('')
function load() {
  try { const saved = JSON.parse(localStorage.getItem(PENALTY_LIST_KEY) || 'null'); if (validPenaltyList(saved)) options.value = saved; tasks.value = readPenaltyTasks(localStorage) }
  catch { message.value = '读取本地惩罚设置失败，请检查浏览器存储。' }
}
function add() { options.value.push({ id: crypto.randomUUID(), label: '', category: '自定义', details: '', weight: 1 }) }
function save() {
  if (!validPenaltyList(options.value)) { message.value = '请填写名称和具体任务，权重设为 0–1000，至少保留两项权重大于 0 的惩罚。'; return }
  try { localStorage.setItem(PENALTY_LIST_KEY, JSON.stringify(options.value)); message.value = '惩罚列表已保存。' }
  catch { message.value = '保存失败，请检查浏览器存储空间。' }
}
function completeTask(id, completed) {
  try {
    const latest = readPenaltyTasks(localStorage)
    const task = latest.find(item => item.id === id)
    if (task) { task.completed = completed; task.completedAt = completed ? Date.now() : null }
    localStorage.setItem(PENALTY_TASKS_KEY, JSON.stringify(latest))
    tasks.value = latest
  } catch { message.value = '任务状态保存失败，请重试。' }
}
function deleteTask(id) {
  try {
    const latest = readPenaltyTasks(localStorage)
    const next = latest.filter(task => task.id !== id || !task.completed)
    localStorage.setItem(PENALTY_TASKS_KEY, JSON.stringify(next))
    tasks.value = next
    message.value = next.length < latest.length ? '已完成任务已删除。' : '任务状态已更新，只有已完成任务可以删除。'
  } catch { message.value = '任务删除失败，请重试。' }
}
function sync(event) { if (event.key === PENALTY_TASKS_KEY) { try { tasks.value = readPenaltyTasks(localStorage) } catch {} } }
onMounted(() => { load(); window.addEventListener('storage', sync) })
onBeforeUnmount(() => window.removeEventListener('storage', sync))
</script>

<style scoped>
.penalty-settings { margin-top: 32px; padding-top: 24px; border-top: 1px solid #e2e8f0; color: #172033; }
h2 { font-size: 20px; font-weight: 750; } h3 { margin-top: 24px; font-size: 16px; font-weight: 700; }
p, small { color: #64748b; font-size: 12px; line-height: 1.9; margin-top: 8px; }
details { margin-top: 16px; } summary { cursor: pointer; font-size: 14px; font-weight: 600; padding: 10px 0; }
.penalty-edit-row { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) 80px 60px; gap: 12px; padding: 16px 0; border-bottom: 1px solid #e2e8f0; align-items: end; }
.penalty-edit-row label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: #64748b; min-width: 0; }
input:not([type=checkbox]), textarea { width: 100%; min-width: 0; padding: 10px; border: 1px solid #e2e8f0; border-radius: 8px; background: white; color: #172033; font-size: 13px; }
.penalty-details { grid-column: 1 / -1; } textarea { resize: vertical; }
button { padding: 10px 12px; border: 1px solid #ddd6fe; border-radius: 8px; background: white; color: #6d28d9; font-size: 12px; cursor: pointer; }
button:disabled { opacity: .45; cursor: not-allowed; }
.penalty-actions { display: flex; gap: 10px; margin-top: 16px; flex-wrap: wrap; }
.save-penalties { background: #6d28d9; color: white; }
.penalty-tasks { list-style: none; padding: 0; margin: 10px 0 0; }
.penalty-tasks li { padding: 14px 0; border-bottom: 1px solid #e2e8f0; }
.penalty-tasks label { display: flex; gap: 10px; align-items: center; font-size: 14px; }
.task-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.task-heading label { min-width: 0; overflow-wrap: anywhere; }
.task-heading input, .delete-task { flex-shrink: 0; }
button.delete-task { color: #be123c; border-color: #fecdd3; }
button.delete-task:hover { background: #fff1f2; }
.penalty-tasks input { accent-color: #6d28d9; width: 17px; height: 17px; }
.done { color: #64748b; text-decoration: line-through; }
:is(button, input, textarea, summary):focus-visible { outline: 3px solid #a78bfa; outline-offset: 3px; }
@media (max-width: 600px) { .penalty-edit-row { grid-template-columns: minmax(0, 1fr) 80px 60px; } .penalty-edit-row label:first-child { grid-column: 1 / -1; } }
</style>
