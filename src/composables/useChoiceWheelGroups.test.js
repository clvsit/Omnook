import test from 'node:test'
import assert from 'node:assert/strict'
import { effectScope, nextTick } from 'vue'
import { useChoiceWheelGroups } from './useChoiceWheelGroups.js'

const defaults = [{ label: 'A', weight: 1 }, { label: 'B', weight: 3 }]
function fixture(t, saved) {
  let id = 0
  const scope = effectScope()
  t.after(() => scope.stop())
  const create = data => scope.run(() => {
    const model = useChoiceWheelGroups(defaults, () => 'id-' + ++id)
    if (data) model.restore(data)
    return model
  })
  const state = create(saved)
  const reload = () => create(JSON.parse(JSON.stringify({
    groups: state.groups.value, options: state.options.value,
    selectedGroupId: state.selectedGroupId.value, presetId: state.presetId.value,
  })))
  return { state, reload }
}

test('multiple groups retain independent weights and reload from storage', async t => {
  const { state, reload } = fixture(t)
  state.groupName.value = 'Lunch'
  assert.equal(state.saveGroup(true), true)
  const firstId = state.selectedGroupId.value
  state.options.value[0].weight = 8
  state.groupName.value = 'Weekend'
  assert.equal(state.saveGroup(true), true)
  assert.equal(state.groups.value[0].options[0].weight, 1)
  assert.equal(state.groups.value[1].options[0].weight, 8)
  state.selectGroup(firstId)
  assert.equal(state.options.value[0].weight, 1)
  state.options.value[0].weight = 2
  assert.equal(state.hasChanges.value, true)
  await nextTick()
  const restored = reload()
  assert.equal(restored.groups.value.length, 2)
  assert.equal(restored.selectedGroupId.value, firstId)
  assert.equal(restored.options.value[0].weight, 2)
  assert.equal(restored.groups.value[0].options[0].weight, 1)
  assert.equal(restored.hasChanges.value, true)
})

test('updates rename and replace one group; deleting keeps the current draft', async t => {
  const { state, reload } = fixture(t)
  state.groupName.value = 'Original'
  state.saveGroup(true)
  const id = state.selectedGroupId.value
  state.options.value[0].label = 'Changed'
  state.groupName.value = 'Renamed'
  assert.equal(state.saveGroup(), true)
  assert.equal(state.groups.value.length, 1)
  assert.equal(state.selectedGroupId.value, id)
  assert.equal(state.hasChanges.value, false)
  await nextTick()
  assert.equal(reload().activeGroup.value.name, 'Renamed')
  state.deleteGroup()
  assert.equal(state.groups.value.length, 0)
  assert.equal(state.selectedGroupId.value, '')
  assert.equal(state.options.value[0].label, 'Changed')
  await nextTick()
  assert.equal(reload().groups.value.length, 0)
})

test('rejects duplicate names and invalid or unplayable groups', t => {
  const { state } = fixture(t)
  state.groupName.value = '   '
  assert.equal(state.saveGroup(true), false)
  state.groupName.value = 'Lunch'
  assert.equal(state.saveGroup(true), true)
  assert.equal(state.saveGroup(true), false)
  state.groupName.value = 'Other'
  state.options.value[0].weight = 0
  assert.equal(state.saveGroup(true), false)
  state.options.value[0].weight = 1001
  assert.equal(state.saveGroup(true), false)
  assert.equal(state.groups.value.length, 1)
})

test('existing settings survive migration and malformed saved groups are ignored', t => {
  const { state } = fixture(t, {
    options: [{ label: 'Legacy', weight: 4 }, { label: 'Kept', weight: 2 }],
    presetId: 'custom',
    groups: [null, { id: 'bad', name: 'Bad', options: [{ label: 'Only one', weight: 1 }] }],
  })
  assert.equal(state.options.value[0].label, 'Legacy')
  assert.equal(state.options.value[0].weight, 4)
  assert.equal(state.groups.value.length, 0)
})
