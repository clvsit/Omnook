<script setup>
import { ref } from 'vue'

const props = defineProps({ categories: Array, results: Array, counts: Map, revision: String, commit: Function })
const busy = ref(false)
const openedRevision = ref('')
const dialog = ref(null)
const name = ref('')
const editing = ref('')
const removing = ref('')
const error = ref('')
const target = ref('')
const snapshot = ref([])

function open() {
  openedRevision.value = props.revision
  snapshot.value = [...props.results]
  editing.value = removing.value = name.value = error.value = target.value = ''
  dialog.value.showModal()
}
async function submit(change) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const { id, revision } = await props.commit({ ...change, revision: openedRevision.value })
    openedRevision.value = revision
    if (change.action === 'assign') dialog.value.close()
    else target.value = change.action === 'delete' ? '' : id
    removing.value = editing.value = name.value = ''
  } catch (e) {
    error.value = e.status === 409 ? '分类已更新，请关闭后重新打开并核对筛选结果。' : e.message
  } finally {
    busy.value = false
  }
}
function save() {
  const label = name.value.trim()
  if (!label) return
  if (props.categories.some(c => c.id !== editing.value && c.name.toLowerCase() === label.toLowerCase())) {
    error.value = '已有同名分类'
    return
  }
  submit({ action: editing.value ? 'rename' : 'create', id: editing.value, name: label })
}
</script>

<template>
  <button class="manage" :disabled="!revision || busy" type="button" @click="open">管理分类</button>
  <dialog ref="dialog" class="modal" aria-label="管理分类">
    <div class="modal-box category-box">
      <header><h3>管理分类</h3><button aria-label="关闭分类管理" @click="dialog.close()">关闭</button></header>
      <p>分类会同步到连接此媒体服务的设备。可在视频的「编辑」中单独归类。</p>
      <fieldset :disabled="busy">
      <form @submit.prevent="save">
        <input v-model="name" maxlength="24" aria-label="分类名称" placeholder="输入分类名称" @input="error = ''" />
        <button v-if="editing" type="button" @click="editing = name = error = ''">取消</button>
        <button class="primary" :disabled="!name.trim()">{{ editing ? '保存' : '新建' }}</button>
      </form>
      <p v-if="error" role="alert">{{ error }}</p>
      <ul>
        <li v-for="c in categories" :key="c.id">
          <template v-if="removing === c.id">
            <span>删除「{{ c.name }}」？视频将移至未分类。</span>
            <button @click="removing = ''">取消</button>
            <button class="danger" @click="submit({ action: 'delete', id: c.id })">确认删除</button>
          </template>
          <template v-else>
            <span>{{ c.name }} · {{ counts.get(c.id) || 0 }}</span>
            <button @click="editing = c.id; name = c.name; error = removing = ''">重命名</button>
            <button class="danger" @click="removing = c.id">删除</button>
          </template>
        </li>
      </ul>
      <template v-if="snapshot.length && categories.length">
        <h4>批量移动当前筛选结果（{{ snapshot.length }} 部）</h4>
        <p>会替换这些视频原有的分类。</p>
        <form @submit.prevent="submit({ action: 'assign', files: snapshot, id: target })">
          <select v-model="target" required aria-label="目标分类">
            <option disabled value="">选择分类</option>
            <option value="none">未分类</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
          <button class="primary" :disabled="!target">移动 {{ snapshot.length }} 部</button>
        </form>
      </template>
      </fieldset>
    </div>
  </dialog>
</template>

<style scoped>
.manage, .category-box button { color: var(--video-accent); font-size: 14px; white-space: nowrap; min-height: 36px; }
.category-box { background: white; color: var(--video-text); padding: 24px; border-radius: 16px; }
header, form, li { display: flex; align-items: center; gap: 12px; justify-content: space-between; }
h3 { font-size: 21px; font-weight: 650; }
h4 { margin-top: 24px; font-weight: 600; }
p { color: #626574; font-size: 14px; margin: 6px 0 14px; }
input, select { flex: 1; min-width: 0; border: 1px solid #c9cbd6; border-radius: 8px; padding: 8px; }
ul { margin-top: 14px; }
li { border-bottom: 1px solid var(--video-border); padding: 6px 0; }
li span { flex: 1; overflow-wrap: anywhere; }
.category-box .primary { background: var(--video-accent); color: white; padding: 8px 14px; border-radius: 8px; }
.category-box .danger, [role=alert] { color: #b42342; }
</style>
