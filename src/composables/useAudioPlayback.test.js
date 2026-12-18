import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import { createContext, SourceTextModule, SyntheticModule } from 'node:vm'
import { computed, nextTick, ref, watch } from 'vue'

// Run with node --experimental-vm-modules --test src/composables/useAudioPlayback.test.js
async function fixture(legacy = [], request) {
  const storage = new Map(legacy)
  const listeners = new Map()
  const writes = []
  const tracks = [
    { fileName: 'first.mp3', title: 'First' },
    { fileName: 'second.mp3', title: 'Second' },
  ]
  const context = createContext({
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) },
    window: { addEventListener: (name, fn) => listeners.set(name, fn), removeEventListener: name => listeners.delete(name),
      setInterval(fn, ms) { assert.equal(ms, 10000); listeners.set('tick', fn); return 1 },
      clearInterval() { listeners.delete('tick') } },
    document: { addEventListener: (name, fn) => listeners.set(name, fn), removeEventListener: name => listeners.delete(name) },
    navigator: {}, performance, console,
  })
  const source = await readFile(new URL('./useAudioPlayback.js', import.meta.url), 'utf8')
  const module = new SourceTextModule(source, { context })
  await module.link(specifier => {
    const exports = specifier === 'vue' ? { computed, nextTick, ref, watch } : {
      mediaUrl: path => path,
      mediaJson: async (path, options) => {
        if (path.startsWith('/api/audio/listening')) {
          if (options?.method === 'PUT') writes.push(options.body)
          if (request) return request(path, options)
          return { success: true, revision: '1', favorites: [], progress: {} }
        }
        if (path === '/api/audio/categories') {
          const { action, name, newName } = options.body
          return { categories: action === 'delete' ? [] : [newName || name] }
        }
        if (path === '/api/audio/metadata') return options.body
        if (options?.method === 'PUT') writes.push(options.body)
        return { audios: tracks }
      },
    }
    return new SyntheticModule(Object.keys(exports), function () {
      for (const [name, value] of Object.entries(exports)) this.setExport(name, value)
    }, { context })
  })
  await module.evaluate()
  const player = module.namespace.useAudioPlayback()
  const media = {
    paused: true, currentTime: 0, duration: 120, src: '',
    load() {}, getAttribute() { return this.src }, removeAttribute() { this.src = '' },
    async play() { this.paused = false; player.onPlay() },
    pause() { if (!this.paused) { this.paused = true; player.onPause() } },
  }
  player.audioElement.value = media
  await player.ensureLibrary()
  player.onLoadedMetadata()
  return { player, media, storage, listeners, module, writes }
}

test('another page shares the playing element, position and controls without reloading', async () => {
  const { player, media, module } = await fixture()
  player.initializePlayback()
  player.togglePlay()
  player.seekTo({ target: { value: '42' } })
  const otherPage = module.namespace.useAudioPlayback()
  assert.equal(otherPage, player)
  assert.equal(otherPage.audioElement.value, player.audioElement.value)
  assert.equal(otherPage.currentTime.value, 42)
  assert.equal(media.paused, false)
  otherPage.changeVolume({ target: { value: '0.3' } })
  assert.equal(media.volume, 0.3)
  otherPage.togglePlay()
  assert.equal(player.isPlaying.value, false)
})

test('continuous playback advances and restarts a one-track queue', async () => {
  const { player, media } = await fixture()
  await player.selectAudio(player.audios.value[0], true)
  player.onLoadedMetadata()
  await player.onEnded()
  await nextTick()
  assert.equal(player.currentAudio.value.fileName, 'second.mp3')
  player.onLoadedMetadata()
  assert.equal(media.paused, false)
  player.searchKeyword.value = 'Second'
  media.currentTime = 120
  await player.onEnded()
  assert.equal(media.currentTime, 0)
  assert.equal(media.paused, false)
})

test('closing saves progress and stops; selecting again resumes saved progress', async () => {
  const { player, media, storage, listeners, writes } = await fixture()
  player.initializePlayback()
  assert.ok(listeners.has('visibilitychange'))
  player.togglePlay()
  player.seekTo({ target: { value: '35' } })
  const track = player.currentAudio.value
  player.stopPlayback()
  assert.equal(media.paused, true)
  assert.equal(player.currentAudio.value, null)
  assert.equal(writes.find(w => w.resume).resume.time, 35)
  assert.equal(storage.has('trave-map:audio-progress'), false)
  await player.selectAudio(track, true)
  player.onLoadedMetadata()
  assert.equal(media.currentTime, 35)
  assert.equal(media.paused, false)
  player.disposePlayback()
  assert.equal(listeners.size, 0)
})

test('migration retries, idle players follow remote progress and active playback stays uninterrupted', async () => {
  const name = 'first.mp3'
  const legacy = [['trave-map:audio-favorites', JSON.stringify([name])],
    ['trave-map:audio-progress', JSON.stringify({ [name]: { time: 14, duration: 120 } })]]
  let offline = true
  const state = { revision: '1', favorites: [name], progress: { [name]: { time: 14, duration: 120 } } }
  const { player, media, listeners, storage, writes } = await fixture(legacy, (url, options) => {
    if (offline) throw new Error('offline')
    if (url.endsWith('/import')) assert.equal(options.body.progress[name].time, 14)
    return options?.method === 'PUT' ? { success: true } : state
  })
  player.initializePlayback()
  assert.equal(storage.size, 2)
  offline = false
  await listeners.get('tick')()
  assert.equal(storage.size, 0)
  assert.equal(media.currentTime, 14)
  assert.ok(player.isFavorite(name))
  state.revision = '2'
  state.progress[name] = { time: 54, duration: 120 }
  await listeners.get('focus')()
  assert.equal(media.currentTime, 54)
  player.togglePlay()
  state.revision = '3'
  state.favorites = []
  state.progress[name] = { time: 81, duration: 120 }
  await listeners.get('tick')()
  assert.equal(media.currentTime, 54)
  assert.equal(player.isFavorite(name), false)
  offline = true
  player.toggleFavorite(name)
  await new Promise(resolve => setImmediate(resolve))
  assert.match(player.syncError.value, /offline/)
  offline = false
  await listeners.get('tick')()
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(writes.filter(w => w.favorite === true).length, 2)
  assert.equal(player.syncError.value, '')
  assert.equal(storage.size, 0)
  player.autoNext.value = false
  await player.onEnded()
  assert.equal(writes.findLast(w => w.resume).resume.time, 0)
  player.disposePlayback()
})

test('editing metadata keeps playback and supports combined filters', async () => {
  const { player, media } = await fixture()
  player.togglePlay()
  media.currentTime = 32
  await player.saveMetadata({ fileName: 'first.mp3', title: 'New', author: 'Alice', category: 'Talk', tags: ['Vue'] })
  assert.equal(player.currentAudio.value.title, 'New')
  assert.equal(media.currentTime, 32)
  assert.equal(media.paused, false)
  player.selectedCategory.value = 'Talk'
  player.selectedAuthor.value = 'Alice'
  player.selectedTag.value = 'Vue'
  player.searchKeyword.value = 'vue'
  assert.equal(player.filteredAudios.value.length, 1)
  player.selectedTag.value = 'Other'
  assert.equal(player.filteredAudios.value.length, 0)
})

test('category changes follow the active filter and current track', async () => {
  const { player } = await fixture()
  await player.changeCategory('create', 'Talk')
  assert.equal(player.categories.value[0], 'Talk')
  player.currentAudio.value.category = 'Talk'
  player.selectedCategory.value = 'Talk'
  await player.changeCategory('rename', 'Talk', 'News')
  assert.equal(player.selectedCategory.value, 'News')
  assert.equal(player.filteredAudios.value.length, 1)
  await player.changeCategory('delete', 'News')
  assert.equal(player.currentAudio.value.category, '')
  assert.equal(player.selectedCategory.value, '')
  assert.equal(player.filteredAudios.value.length, 2)
})
