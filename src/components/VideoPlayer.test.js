import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import * as vue from 'vue'
import { useVideoViewing } from '../composables/useVideoViewing.js'
import { compileScript, parse } from 'vue/compiler-sfc'

// Compile the real setup; replace browser and router boundaries for Node.
const source = readFileSync(new URL('./VideoPlayer.vue', import.meta.url), 'utf8')
const compiled = compileScript(parse(source).descriptor, { id: 'video-test' }).content
  .replace(/^import .+ from .+\r?\n/gm, '').replace('export default', 'return')
const clientSource = readFileSync(new URL('../api/client.js', import.meta.url), 'utf8')
  .replaceAll('import.meta.env.', '({}).')
const { mediaJson } = await import(`data:text/javascript;base64,${Buffer.from(clientSource).toString('base64')}`)

async function mount(t, handler = () => ({ videos: [{ fileName: 'a.mp4' }] }), legacy = {}) {
  const calls = [], writes = []
  let app
  t.after(() => app?.unmount())
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url, options })
    const result = url === '/api/video/viewing' ? { success: true } : await handler(url, options)
    return new Response(JSON.stringify(result.body ?? result), { status: result.status ?? 200 })
  })
  function stub(name, descriptor) {
    const original = Object.getOwnPropertyDescriptor(globalThis, name)
    Object.defineProperty(globalThis, name, { ...descriptor, writable: true })
    t.after(() => {
      if (original) Object.defineProperty(globalThis, name, original)
      else delete globalThis[name]
    })
  }
  stub('window', { value: globalThis, configurable: true })
  stub('document', { value: { addEventListener() {}, removeEventListener() {} }, configurable: true })
  stub('ResizeObserver', { value: class { disconnect() {} }, configurable: true })
  stub('localStorage', { value: {
    getItem: key => legacy[key] ?? null, removeItem: key => { delete legacy[key] },
    setItem: (key, value) => writes.push({ key, value: JSON.parse(value) }),
  }, configurable: true })
  stub('addEventListener', { value() {}, configurable: true })
  stub('removeEventListener', { value() {}, configurable: true })
  const dependencies = { ...vue, useRouter: () => ({}), applyRouteQuery: () => ({ query: {} }),
    useVideoViewing, useVisualHeight() {}, VideoCategories: {},
    useVideoCategories: () => ({ category: vue.ref(''), categories: vue.ref([]), assignments: vue.ref(new Map()), startSync() {} }),
    MEDIA_API_BASE: '', mediaJson, VirtualList: {}, PageHeader: {}, PunishmentOverlay: {} }
  const component = new Function(...Object.keys(dependencies), compiled)(...Object.values(dependencies))
  let api
  const renderer = vue.createRenderer({ createComment: () => ({}), insert() {}, remove() {}, parentNode() {}, nextSibling() {} })
  app = renderer.createApp({ setup() {
    api = component.setup({}, { expose() {}, emit() {} })
    return () => null
  } })
  app.mount({})
  await new Promise(resolve => setImmediate(resolve))
  return { api, calls, writes }
}

test('failed migration retains old data, successful retry clears it and syncs paused playback', async t => {
  const legacy = { 'trave-map:video-favorites': '["a"]', 'trave-map:video-progress': '{"a":{"time":5,"progress":10}}' }
  let fail = true
  const remote = { revision: '1', favorites: ['a'], progress: { a: { time: 5, progress: 10 } } }
  const { api, writes, calls } = await mount(t, url => {
    if (url.endsWith('/info')) return { videos: [{ fileName: 'a' }] }
    if (url.endsWith('/import') && fail) return { status: 503, body: { detail: 'offline' } }
    return remote
  }, legacy)
  assert.equal(Object.keys(legacy).length, 2)
  fail = false
  await api.refreshViewing()
  assert.deepEqual(legacy, {})
  assert.ok(api.isFavorite('a'))
  api.currentVideo.value = 'a'
  const player = { currentTime: 5, duration: 50, paused: true, pause() {}, removeAttribute() {}, load() {} }
  api.videoPlayer.value = player
  remote.revision = '2'
  remote.progress.a = { time: 20, progress: 40 }
  remote.favorites = []
  await api.refreshViewing()
  assert.equal(player.currentTime, 20)
  assert.equal(api.isFavorite('a'), false)
  player.paused = false
  player.currentTime = 21
  api.onTimeUpdate()
  remote.revision = '3'
  remote.favorites = ['a']
  remote.progress.a = { time: 30, progress: 60 }
  await api.refreshViewing()
  assert.equal(player.currentTime, 21)
  assert.equal(api.progressMap.value.a.time, 21)
  assert.ok(api.isFavorite('a'))
  await new Promise(resolve => setImmediate(resolve))
  api.toggleFavorite('a')
  assert.deepEqual(JSON.parse(calls.at(-1).options.body), { fileName: 'a', favorite: false })
  assert.equal(writes.length, 0)
})

test('continuous timeupdates save periodically and pause flushes the latest progress', async t => {
  const { api, calls, writes } = await mount(t)
  t.mock.timers.enable({ apis: ['setTimeout'] })
  api.currentVideo.value = 'a.mp4'
  api.videoPlayer.value = { currentTime: 0, duration: 60, pause() {}, removeAttribute() {}, load() {} }
  for (let i = 1; i <= 40; i++) {
    api.videoPlayer.value.currentTime = i / 4
    api.onTimeUpdate()
    t.mock.timers.tick(250)
    if (i % 20 === 0) await new Promise(resolve => setImmediate(resolve))
  }
  const progressWrites = () => calls.filter(c => c.url === '/api/video/viewing').map(c => JSON.parse(c.options.body))
  assert.equal(progressWrites().length, 2)
  assert.equal(progressWrites()[1].resume.time, 10)
  api.videoPlayer.value.currentTime = 11
  api.onTimeUpdate()
  api.onPause()
  assert.equal(progressWrites().at(-1).resume.time, 11)
  assert.equal(writes.length, 0)
  t.mock.timers.tick(5000)
  assert.equal(progressWrites().length, 3)
  t.mock.timers.reset()
})

test('continue-watching advances to the original next item when completion removes the current item', async t => {
  const { api } = await mount(t)
  await api.applyVideoData(['a', 'b', 'c'].map(fileName => ({ fileName, title: fileName })))
  api.sortMode.value = 'title'
  api.libraryFilter.value = 'continue'
  api.progressMap.value = { a: { progress: 10 }, b: { progress: 30 }, c: { progress: 50 } }
  api.currentVideo.value = 'b'
  api.onEnded()
  assert.equal(api.currentVideo.value, 'c')
  assert.equal(api.progressMap.value.b.progress, 100)
  assert.deepEqual(api.filteredVideos.value, ['a', 'c'])
  await vue.nextTick()
})

test('failed info requests show an error and do not trigger a scan or erase the library', async t => {
  const { api, calls } = await mount(t, () => ({ status: 500, body: { detail: '媒体服务故障' } }))
  assert.equal(api.loadError.value, '媒体服务故障')
  assert.equal(calls.length, 1)
  await api.applyVideoData([{ fileName: 'existing' }])
  await api.loadVideos()
  assert.deepEqual(api.videos.value, ['existing'])
  assert.equal(calls.length, 2)
})

test('scan success enables failed covers to retry; scan failure preserves the library', async t => {
  let fail = false
  const { api } = await mount(t, url => url.endsWith('/scan')
    ? fail ? { status: 500, body: { detail: '扫描失败' } } : { success: true, videos: [{ fileName: 'fresh' }] }
    : { videos: [{ fileName: 'old' }] })
  api.failedThumbnails.value.add('fresh')
  await api.handleScanAndUpdate()
  assert.equal(api.failedThumbnails.value.size, 0)
  assert.equal(api.thumbnailRevision.value, 1)
  assert.deepEqual(api.videos.value, ['fresh'])
  fail = true
  await api.handleScanAndUpdate()
  assert.equal(api.loadError.value, '扫描失败')
  assert.deepEqual(api.videos.value, ['fresh'])
  assert.equal(api.isScanning.value, false)
  assert.equal(api.thumbnailRevision.value, 1)
})

test('local playback errors are visible, while intentional cancellation is ignored', async t => {
  const { api } = await mount(t)
  api.currentVideo.value = 'a.mp4'
  api.videoPlayer.value = { getAttribute: () => 'video', error: { code: 4 }, pause() {}, removeAttribute() {}, load() {} }
  api.onVideoError()
  assert.match(api.loadError.value, /本地视频无法播放/)
  api.loadError.value = ''
  api.videoPlayer.value.error.code = 1
  api.onVideoError()
  assert.equal(api.loadError.value, '')
})
