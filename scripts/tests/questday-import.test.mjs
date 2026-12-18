import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const component = readFileSync(new URL('../../src/quest/views/SettingsView.vue', import.meta.url), 'utf8')
const source = component
  .slice(component.indexOf('async function importQuestFile'), component.indexOf('const reset'))
  .replace('(event: Event)', '(event)')
  .replace(' as HTMLInputElement', '')
  .replace('let payload: unknown', 'let payload')

function harness({ connected = true, confirmImport = true } = {}) {
  const calls = []
  const notices = []
  const hydrated = []
  const context = {
    IMPORT_LIMIT: 8_000_000,
    confirm: (message) => {
      calls.push(['confirm', message])
      return confirmImport
    },
    importing: { value: false },
    nickname: { value: '旧称呼' },
    game: {
      backendConnected: connected,
      hydrate: (state) => hydrated.push(state),
    },
    api: {
      validateImport: async (payload) => {
        calls.push(['validate', payload])
        return { tasks: 2, events: 3 }
      },
      importState: async (payload) => {
        calls.push(['import', payload])
      },
      bootstrap: async () => {
        calls.push(['bootstrap'])
        return { player: { nickname: '旅人' }, tasks: [], rewards: [], penalties: [], penaltyRecords: [], events: [], reviews: {} }
      },
    },
    notify: (message) => notices.push(message),
  }
  vm.createContext(context)
  vm.runInContext(source, context)
  return { context, calls, notices, hydrated }
}

const fileEvent = (text, size = text.length) => ({
  target: { files: [{ size, text: async () => text }], value: 'picked.json' },
})

test('settings import previews, confirms, then replaces the connected adventure', async () => {
  const template = component.slice(component.indexOf('<template>'))
  assert.match(template, /@change="importQuestFile"/)
  assert.match(template, /导入数据/)
  assert.match(template, /!game\.backendConnected/)
  assert.doesNotMatch(template, /导入数据<\/button>\s*$/m)

  const { context, calls, notices, hydrated } = harness()
  const event = fileEvent('{"player":{"nickname":"旅人"}}')
  await context.importQuestFile(event)
  assert.equal(event.target.value, '')
  assert.equal(context.importing.value, false)
  assert.equal(calls[0][0], 'validate')
  assert.match(calls[1][1], /2 个任务、3 条记录/)
  assert.equal(calls[2][0], 'import')
  assert.equal(calls[3][0], 'bootstrap')
  assert.equal(hydrated.length, 1)
  assert.equal(context.nickname.value, '旅人')
  assert.equal(notices.at(-1), '已导入 QuestDay 数据')
})

test('cancelled import and unreadable files do not replace data', async () => {
  const cancelled = harness({ confirmImport: false })
  await cancelled.context.importQuestFile(fileEvent('{"player":{"nickname":"旅人"}}'))
  assert.deepEqual(cancelled.calls.map((call) => call[0]), ['validate', 'confirm'])
  assert.equal(cancelled.hydrated.length, 0)

  const broken = harness()
  await broken.context.importQuestFile(fileEvent('{'))
  assert.deepEqual(broken.calls, [])
  assert.equal(broken.notices[0], '这份文件不是 JSON')

  const huge = harness()
  await huge.context.importQuestFile(fileEvent('{}', 8_000_001))
  assert.equal(huge.notices[0], '导入文件超过 8MB')

  const offline = harness({ connected: false })
  await offline.context.importQuestFile(fileEvent('{"player":{"nickname":"旅人"}}'))
  assert.deepEqual(offline.calls, [])
})
