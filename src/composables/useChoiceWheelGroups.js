import { computed, ref } from 'vue'

export const validOptions = options => Array.isArray(options) && options.length <= 24 && options.every(item =>
  item && typeof item.label === 'string' && item.label.length <= 40 && Number.isFinite(item.weight) && item.weight >= 0 && item.weight <= 1000)
export const snapshot = options => options.map(({ label, weight }) => ({ label, weight }))
const playable = options => validOptions(options) && options.every(item => item.label.trim()) && options.filter(item => item.weight > 0).length >= 2

export function wheelId() {
  return crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
}

export function useChoiceWheelGroups(defaultOptions, makeId = wheelId) {
  const cloneOptions = options => options.map(item => ({ ...item, id: makeId() }))
  const options = ref(cloneOptions(defaultOptions))
  const presetId = ref('food')
  const groups = ref([])
  const selectedGroupId = ref('')
  const groupName = ref('')
  const groupMessage = ref('')
  function restore(saved) {
    if (validOptions(saved?.options)) {
      options.value = cloneOptions(saved.options)
      presetId.value = typeof saved.presetId === 'string' ? saved.presetId : 'custom'
    }
    const ids = new Set()
    groups.value = (Array.isArray(saved?.groups) ? saved.groups : []).filter(group => {
      if (!group || typeof group.id !== 'string' || ids.has(group.id) || typeof group.name !== 'string' || !group.name.trim() || group.name.length > 40 || !playable(group.options)) return false
      ids.add(group.id)
      return true
    }).map(group => ({ id: group.id, name: group.name, options: snapshot(group.options) }))
    const active = groups.value.find(group => group.id === saved?.selectedGroupId)
    selectedGroupId.value = active?.id || ''
    groupName.value = active?.name || ''
  }

  const activeGroup = computed(() => groups.value.find(group => group.id === selectedGroupId.value) || null)
  const hasChanges = computed(() => !!activeGroup.value && (groupName.value.trim() !== activeGroup.value.name || JSON.stringify(snapshot(options.value)) !== JSON.stringify(activeGroup.value.options)))

  function selectGroup(id) {
    const group = groups.value.find(item => item.id === id)
    selectedGroupId.value = group?.id || ''
    groupName.value = group?.name || ''
    groupMessage.value = ''
    if (group) { options.value = cloneOptions(group.options); presetId.value = 'custom' }
  }
  function saveGroup(asNew = false) {
    const name = groupName.value.trim()
    if (!name || name.length > 40) { groupMessage.value = '请填写 1–40 个字符的组合名称。'; return false }
    if (!playable(options.value)) { groupMessage.value = '请先设置至少两个有效选项，并填写正确的权重。'; return false }
    const currentId = asNew ? '' : selectedGroupId.value
    if (groups.value.some(group => group.name === name && group.id !== currentId)) { groupMessage.value = '已有同名组合，请换一个名称后保存。'; return false }
    const group = { id: currentId || makeId(), name, options: snapshot(options.value) }
    const index = groups.value.findIndex(item => item.id === group.id)
    if (index >= 0) groups.value[index] = group
    else groups.value.push(group)
    selectedGroupId.value = group.id
    groupName.value = name
    groupMessage.value = `已${index >= 0 ? '更新' : '保存'}组合「${name}」。`
    return true
  }
  function deleteGroup() {
    const group = activeGroup.value
    if (!group) return
    groups.value = groups.value.filter(item => item.id !== group.id)
    selectedGroupId.value = ''
    groupName.value = ''
    groupMessage.value = `已删除组合「${group.name}」，当前转盘选项仍可使用。`
  }
  return { options, presetId, groups, selectedGroupId, groupName, groupMessage, restore, activeGroup, hasChanges, selectGroup, saveGroup, deleteGroup }
}
