<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArchiveRestore, Database, Download, FileJson, FolderOpen, HardDrive, Info, RotateCcw, Save, ShieldCheck, Upload } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import { api } from '@/quest/api/client'
import { useGameStore } from '@/quest/stores/game'

const IMPORT_LIMIT = 8_000_000

const game = useGameStore()
const nickname = ref(game.player.nickname)
const toast = ref('')
const importing = ref(false)
const importInput = ref<HTMLInputElement | null>(null)
const dataSize = computed(() => new Blob([JSON.stringify(game.exportState())]).size)

const notify = (message: string) => { toast.value = message; window.setTimeout(() => (toast.value = ''), 2300) }
const saveProfile = () => { game.updateNickname(nickname.value); notify('个人设置已保存') }
const exportData = () => {
  const blob = new Blob([JSON.stringify({ schema_version: 1, exported_at: new Date().toISOString(), ...game.exportState() }, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `questday-export-${game.today}.json`
  link.click()
  URL.revokeObjectURL(url)
  notify('数据导出已开始')
}
async function importQuestFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || importing.value || !game.backendConnected) return
  if (file.size > IMPORT_LIMIT) {
    notify('导入文件超过 8MB')
    return
  }
  let payload: unknown
  try {
    payload = JSON.parse(await file.text())
  } catch {
    notify('这份文件不是 JSON')
    return
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    notify('这份文件不是 QuestDay 数据')
    return
  }
  importing.value = true
  try {
    const preview = await api.validateImport(payload)
    if (!confirm(`将导入 ${preview.tasks} 个任务、${preview.events} 条记录，并替换当前数据。导入前会自动备份。`)) return
    await api.importState(payload)
    const state = await api.bootstrap()
    game.hydrate(state)
    nickname.value = state.player.nickname
    notify('已导入 QuestDay 数据')
  } catch (error) {
    notify(error instanceof Error ? error.message : '导入失败')
  } finally {
    importing.value = false
  }
}
const reset = () => { if (confirm('确定恢复前端演示数据吗？当前浏览器中的修改会被清空。')) { game.resetDemo(); nickname.value = game.player.nickname; notify('演示数据已恢复') } }
</script>

<template>
  <div>
    <PageHeader eyebrow="SETTINGS & DATA" title="设置与数据" description="管理你的旅人身份、本地数据与应用偏好。" />

    <div class="settings-layout">
      <section class="settings-main">
        <article class="settings-card content-panel">
          <header><span class="settings-icon"><Info :size="19" /></span><div><h2>旅人资料</h2><p>这些信息只保留在你的本地设备上。</p></div></header>
          <div class="settings-body">
            <label class="setting-field"><span>称呼</span><input v-model="nickname" class="input input-bordered field-control" maxlength="30" /></label>
            <label class="setting-field"><span>时区</span><select class="select select-bordered field-control" disabled><option>Asia/Shanghai（系统时区）</option></select></label>
            <div class="settings-actions"><button class="btn quest-primary" @click="saveProfile"><Save :size="16" />保存设置</button></div>
          </div>
        </article>

        <article class="settings-card content-panel">
          <header><span class="settings-icon gold"><Database :size="19" /></span><div><h2>本地数据</h2><p>数据保存在本机 QuestDay 文件里。导入会替换当前进度，并先留下一份备份。</p></div></header>
          <div class="data-info-grid">
            <div><HardDrive :size="17" /><span>数据大小</span><strong>{{ (dataSize / 1024).toFixed(1) }} KB</strong></div>
            <div><FileJson :size="17" /><span>数据格式</span><strong>JSON · v1</strong></div>
            <div><ShieldCheck :size="17" /><span>存储状态</span><strong>仅本机</strong></div>
          </div>
          <div class="data-actions">
            <button class="btn outline-button" @click="exportData"><Download :size="16" />导出 JSON</button>
            <input ref="importInput" hidden type="file" accept="application/json,.json" @change="importQuestFile" />
            <button class="btn outline-button" type="button" :disabled="importing || !game.backendConnected" :title="game.backendConnected ? undefined : '连接 QuestDay 后可导入'" @click="importInput?.click()"><Upload :size="16" />{{ importing ? '正在导入…' : '导入数据' }}</button>
            <button class="btn outline-button" disabled title="FastAPI 接入后开放"><FolderOpen :size="16" />打开数据目录</button>
          </div>
        </article>

        <article class="settings-card content-panel danger-zone">
          <header><span class="settings-icon coral"><ArchiveRestore :size="19" /></span><div><h2>恢复演示状态</h2><p>清空当前浏览器修改，重新载入首版示例任务与奖励。</p></div></header>
          <button class="btn danger-button" @click="reset"><RotateCcw :size="16" />恢复演示数据</button>
        </article>
      </section>

      <aside class="system-card content-panel">
        <div class="system-logo">Q</div><h2>QuestDay</h2><p>Local Adventure Planner</p><span class="version-badge">前端原型 v0.1.0</span>
        <dl><div><dt>前端</dt><dd>Vue 3 + Vite</dd></div><div><dt>界面</dt><dd>daisyUI 5</dd></div><div><dt>状态</dt><dd>Pinia</dd></div><div><dt>后端</dt><dd>{{ game.backendConnected ? '已连接' : '未连接' }}</dd></div></dl>
      </aside>
    </div>
    <Transition name="toast"><div v-if="toast" class="toast-banner">{{ toast }}</div></Transition>
  </div>
</template>
