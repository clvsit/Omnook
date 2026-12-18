import { onBeforeUnmount, ref } from 'vue'
import { mediaJson } from '../api/client.js'

const endpoint = '/api/video/viewing'
const oldFavorites = 'trave-map:video-favorites'
const oldProgress = 'trave-map:video-progress'

export function useVideoViewing(currentVideo, player) {
  const favorites = ref([])
  const progressMap = ref({})
  const viewingError = ref('')
  const pending = new Map()
  const sending = new Map()
  let revision = ''
  let generation = 0
  let interval
  let stopped = false
  let migrating = false
  let migrated = false
  let reading = false

  function apply({ favorites: names, progress }) {
    if (!Array.isArray(names) || !progress) throw new Error('请更新媒体服务')
    const next = new Set(names)
    for (const [file, change] of [...sending, ...pending]) {
      if (change.favorite !== undefined) change.favorite ? next.add(file) : next.delete(file)
      if (change.resume) progress[file] = change.resume
    }
    const file = currentVideo.value
    const media = player.value
    if (file && media && !media.paused) {
      // A remote update must never seek the video currently playing here.
      if (progressMap.value[file]) progress[file] = progressMap.value[file]
    } else if (file && media?.paused && !media.ended && !pending.has(file) && !sending.has(file)) {
      const point = progress[file]
      if (point && point.time !== progressMap.value[file]?.time && point.time < media.duration) {
        media.currentTime = point.time
      }
    }
    if (next.size !== favorites.value.length || favorites.value.some(name => !next.has(name))) {
      favorites.value = [...next]
    }
    progressMap.value = progress
  }

  async function migrate() {
    if (migrated || migrating) return
    migrating = true
    try {
      let fav, saved
      try {
        fav = localStorage.getItem(oldFavorites)
        saved = localStorage.getItem(oldProgress)
      } catch {
        migrated = true
        return
      }
      if (fav || saved) {
        const body = { favorites: JSON.parse(fav || '[]'), progress: JSON.parse(saved || '{}') }
        const state = await mediaJson(endpoint + '/import', { method: 'POST', body })
        apply(state)
        if (fav) localStorage.removeItem(oldFavorites)
        if (saved) localStorage.removeItem(oldProgress)
      }
      migrated = true
    } catch (error) {
      viewingError.value = '旧收藏和进度未完成迁移，将自动重试。' + error.message
    } finally {
      migrating = false
    }
  }

  async function send(file) {
    if (sending.has(file) || !pending.has(file)) return
    const change = pending.get(file)
    pending.delete(file)
    sending.set(file, change)
    let failed = false
    generation++
    revision = ''
    try {
      const result = await mediaJson(endpoint, {
        method: 'PUT', keepalive: true, body: { fileName: file, ...change },
      })
      if (!result?.success) throw new Error('请更新媒体服务')
      if (!pending.size && sending.size === 1 && migrated) viewingError.value = ''
    } catch (error) {
      failed = true
      if (error.status !== 404 && sending.has(file)) pending.set(file, { ...change, ...pending.get(file) })
      viewingError.value = '收藏或进度未同步。' + error.message
    } finally {
      sending.delete(file)
      generation++
      revision = ''
      if (!failed && pending.has(file)) send(file)
    }
  }

  function queue(file, change) {
    pending.set(file, { ...pending.get(file), ...change })
  }

  function toggleFavorite(file) {
    if (!file) return
    const favorite = !favorites.value.includes(file)
    favorites.value = favorite ? [file, ...favorites.value] : favorites.value.filter(f => f !== file)
    queue(file, { favorite })
    send(file)
  }

  function recordProgress(file, point) {
    progressMap.value[file] = point
    queue(file, { resume: point })
  }

  function flushViewing() {
    for (const file of pending.keys()) send(file)
  }

  function forgetViewing(file) {
    generation++
    pending.delete(file)
    sending.delete(file)
    favorites.value = favorites.value.filter(f => f !== file)
    delete progressMap.value[file]
  }

  async function refreshViewing() {
    if (stopped || document.hidden || reading) return
    reading = true
    try {
      await migrate()
      if (stopped) return
      const token = generation
      const state = await mediaJson(endpoint + '?revision=' + revision, { cache: 'no-store' })
      if (token !== generation || stopped) return
      if (!state?.revision) throw new Error('请更新媒体服务')
      if (state.revision !== revision) apply(state)
      // A merged snapshot may omit a remote seek while this player is active.
      revision = (pending.size || sending.size || (player.value && !player.value.paused)) ? '' : state.revision
      if (migrated && !pending.size && !sending.size) viewingError.value = ''
    } catch (error) {
      viewingError.value = '收藏和进度同步失败。' + error.message
    } finally {
      reading = false
      if (!stopped) flushViewing()
    }
  }

  async function initViewing(items) {
    apply({
      favorites: items.filter(v => v.favorite).map(v => v.fileName),
      progress: Object.fromEntries(items.filter(v => v.resume).map(v => [v.fileName, v.resume])),
    })
    await migrate()
    if (stopped || interval) return
    interval = window.setInterval(refreshViewing, 10000)
    document.addEventListener('visibilitychange', refreshViewing)
    window.addEventListener('focus', refreshViewing)
  }

  onBeforeUnmount(() => {
    stopped = true
    window.clearInterval(interval)
    document.removeEventListener('visibilitychange', refreshViewing)
    window.removeEventListener('focus', refreshViewing)
  })

  return { favorites, progressMap, viewingError, toggleFavorite, recordProgress, flushViewing,
    forgetViewing, refreshViewing, initViewing }
}
