import test from 'node:test'
import assert from 'node:assert/strict'
import {
  alertDialog,
  confirmDialog,
  promptDialog,
  promptValueError,
  resetAppDialogState,
  settleAppDialog,
  subscribeAppDialog
} from '../../src/composables/appDialog.js'

test.afterEach(() => resetAppDialogState())

test('confirm, prompt, and alert resolve through the same queue', async () => {
  const seen = []
  const stop = subscribeAppDialog((request) => {
    if (request) seen.push(request.title)
  })
  const confirm = confirmDialog({ title: '保存修改' })
  const prompt = promptDialog({ title: '新建分类', defaultValue: ' 随笔 ', maxLength: 40 })
  const alert = alertDialog({ title: '删除失败', message: '文件不存在' })

  assert.deepEqual(seen, ['保存修改'])
  assert.equal(settleAppDialog(0, { confirmed: true, value: '' }), false)

  let current
  const read = subscribeAppDialog((request) => { current = request })
  assert.equal(current.title, '保存修改')
  assert.equal(settleAppDialog(current.id, { confirmed: true, value: '' }), true)
  assert.equal(await confirm, true)

  assert.equal(current.title, '新建分类')
  assert.equal(promptValueError({ ...current, value: '   ' }), '请填写内容')
  assert.equal(promptValueError({ ...current, value: '甲'.repeat(41) }), '最多 40 个字符')
  settleAppDialog(current.id, { confirmed: true, value: current.value.trim() })
  assert.equal(await prompt, '随笔')

  assert.equal(current.title, '删除失败')
  assert.equal(current.mode, 'alert')
  assert.equal(current.confirmText, '知道了')
  settleAppDialog(current.id, { confirmed: true, value: '' })
  assert.equal(await alert, undefined)
  assert.equal(current, null)
  read()
  stop()
})

test('cancelling a prompt returns null and drops queued dialogs on reset', async () => {
  const prompt = promptDialog({ title: '新建分类' })
  const confirm = confirmDialog({ title: '删除文章', tone: 'danger' })
  let current
  const stop = subscribeAppDialog((request) => { current = request })
  assert.equal(current.tone, 'default')
  settleAppDialog(current.id, { confirmed: false, value: '' })
  assert.equal(await prompt, null)
  assert.equal(current.tone, 'danger')
  assert.equal(current.confirmText, '确定')
  resetAppDialogState()
  assert.equal(await confirm, false)
  assert.equal(current, null)
  stop()
})
