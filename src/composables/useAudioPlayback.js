import { computed, nextTick, ref, watch } from 'vue'
import { mediaJson, mediaUrl } from '../api/client.js'

let playback

// One player for the app lifetime; route components only consume its state.
export function useAudioPlayback() {
  if (playback) return playback
  const FAVORITES_KEY = 'trave-map:audio-favorites'
  const PROGRESS_KEY = 'trave-map:audio-progress'
  const SETTINGS_KEY = 'trave-map:audio-settings'

  const audioElement = ref(null)
  const audios = ref([])
  const currentAudio = ref(null)
  const currentTime = ref(0)
  const duration = ref(0)
  const isPlaying = ref(false)
  const loading = ref(false)
  const errorMessage = ref('')
  const searchKeyword = ref('')
  const selectedCategory = ref('')
  const selectedTag = ref('')
  const selectedAuthor = ref('')
  const filterMode = ref('all')
  const sortBy = ref('title')
  const favorites = ref([])
  const progress = ref({})
  const syncError = ref('')
  const endpoint = '/api/audio/listening'
  const pending = new Map()
  const sending = new Map()
  let revision = ''
  let generation = 0
  let syncing = false
  let migrated = false
  let syncTimer
  const savedSettings = readStored(SETTINGS_KEY, {})
  const volume = ref(Number.isFinite(savedSettings.volume) ? savedSettings.volume : 0.8)
  const muted = ref(false)
  const playbackRate = ref(savedSettings.playbackRate || 1)
  const autoNext = ref(savedSettings.autoNext ?? true)
  const playbackRates = [0.75, 1, 1.25, 1.5, 2]

  let pendingAutoplay = false
  let countedFileName = ''
  let lastProgressWrite = 0
  let lastListenTick = 0
  let sessionListenDuration = 0
  let statsWriteQueue = Promise.resolve()
  let selectionVersion = 0
  let libraryLoaded = false

  const authors = computed(() =>
    [...new Set(audios.value.map((audio) => audio.author || '未知作者'))].sort((a, b) => a.localeCompare(b, 'zh-CN')),
  )
  const uniqueValues = values => [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b, 'zh-CN'))
  const catalog = ref([])
  const categories = computed(() => uniqueValues([...catalog.value, ...audios.value.map(audio => audio.category)]))

  async function changeCategory(action, name, newName = '') {
    const data = await mediaJson('/api/audio/categories', { method: 'POST', body: { action, name, newName } })
    catalog.value = data.categories
    if (action === 'create') return
    const target = action === 'delete' ? '' : newName.trim()
    for (const track of audios.value) {
      if (track.category === name) track.category = target
    }
    if (currentAudio.value?.category === name) currentAudio.value.category = target
    if (selectedCategory.value === name) selectedCategory.value = target
  }

  const tags = computed(() => uniqueValues(audios.value.flatMap(audio => audio.tags || [])))

  async function saveMetadata(body) {
    const metadata = await mediaJson('/api/audio/metadata', { method: 'PUT', body })
    const track = audios.value.find(item => item.fileName === body.fileName)
    catalog.value = categories.value
    if (track) Object.assign(track, metadata)
    if (currentAudio.value?.fileName === body.fileName) {
      Object.assign(currentAudio.value, metadata)
      updateMediaSession()
    }
    if (!authors.value.includes(selectedAuthor.value)) selectedAuthor.value = ''
    if (!categories.value.includes(selectedCategory.value)) selectedCategory.value = ''
    if (!tags.value.includes(selectedTag.value)) selectedTag.value = ''
  }

  const authorCount = computed(() => authors.value.length)
  const totalPlayCount = computed(() => audios.value.reduce((sum, audio) => sum + (audio.playCount || 0), 0))
  const totalListenDuration = computed(() =>
    audios.value.reduce((sum, audio) => sum + (audio.listenDuration || 0), 0),
  )
  const currentListenDuration = computed(() =>
    (currentAudio.value?.listenDuration || 0) + Math.round(sessionListenDuration),
  )
  const filteredAudios = computed(() => {
    const keyword = searchKeyword.value.toLocaleLowerCase('zh-CN')
    const items = audios.value.filter((audio) => {
      if (selectedCategory.value && selectedCategory.value !== audio.category) return false
      if (selectedTag.value && !audio.tags?.includes(selectedTag.value)) return false
      const matchesSearch = !keyword || [audio.title, audio.author, audio.fileName, audio.category, ...(audio.tags || [])]
        .some((value) => String(value || '').toLocaleLowerCase('zh-CN').includes(keyword))
      const matchesAuthor = !selectedAuthor.value || (audio.author || '未知作者') === selectedAuthor.value
      const matchesMode = filterMode.value === 'favorite'
        ? isFavorite(audio.fileName)
        : filterMode.value === 'continue'
          ? savedProgress(audio.fileName) > 0
          : true
      return matchesSearch && matchesAuthor && matchesMode
    })
    return [...items].sort((a, b) => {
      if (sortBy.value === 'recent') return String(b.lastPlayed || '').localeCompare(String(a.lastPlayed || ''))
      if (sortBy.value === 'popular') return (b.playCount || 0) - (a.playCount || 0)
      if (sortBy.value === 'progress') return savedProgress(b.fileName) - savedProgress(a.fileName)
      return String(a.title).localeCompare(String(b.title), 'zh-CN')
    })
  })

  function readStored(key, fallback) {
    try {
      const value = JSON.parse(localStorage.getItem(key))
      return value ?? fallback
    } catch {
      return fallback
    }
  }

  function persistSettings() {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify({
      volume: volume.value,
      playbackRate: playbackRate.value,
      autoNext: autoNext.value,
    }))
  }

  function applyListening(state) {
    if (!Array.isArray(state?.favorites) || !state.progress) throw new Error('请更新音频服务')
    const names = new Set(state.favorites)
    const points = { ...state.progress }
    for (const { fileName, favorite, resume } of [...sending.values(), ...pending.values()]) {
      if (favorite !== undefined) favorite ? names.add(fileName) : names.delete(fileName)
      if (resume) points[fileName] = resume
    }
    const file = currentAudio.value?.fileName
    const element = audioElement.value
    if (file && isPlaying.value) {
      if (progress.value[file]) points[file] = progress.value[file]
      else delete points[file]
    } else if (file && element?.paused && duration.value && points[file]) {
      const time = points[file].time
      if (time !== progress.value[file]?.time && time <= duration.value) {
        element.currentTime = currentTime.value = time
      }
    }
    favorites.value = [...names]
    progress.value = points
    revision = isPlaying.value || pending.size || sending.size ? '' : state.revision || ''
  }

  async function migrateListening() {
    if (migrated) return
    let fav, saved
    try {
      fav = localStorage.getItem(FAVORITES_KEY)
      saved = localStorage.getItem(PROGRESS_KEY)
    } catch {
      migrated = true
      return
    }
    if (fav || saved) {
      const body = { favorites: JSON.parse(fav || '[]'), progress: JSON.parse(saved || '{}') }
      const state = await mediaJson(endpoint + '/import', { method: 'POST', body })
      applyListening(state)
      if (fav) localStorage.removeItem(FAVORITES_KEY)
      if (saved) localStorage.removeItem(PROGRESS_KEY)
    }
    migrated = true
  }

  // Serialize changes per field and track. Rapid seeks retain only the latest position.
  async function sendChange(key) {
    if (sending.has(key) || !pending.has(key)) return
    const body = pending.get(key)
    pending.delete(key)
    sending.set(key, body)
    generation++
    revision = ''
    let failed = false
    try {
      const result = await mediaJson(endpoint, { method: 'PUT', body, keepalive: true })
      if (!result?.success) throw new Error('请更新音频服务')
      if (!pending.size && sending.size === 1 && migrated) syncError.value = ''
    } catch (error) {
      failed = true
      if (!pending.has(key) && error.status !== 404) pending.set(key, body)
      syncError.value = '收藏或进度尚未同步。' + error.message
    } finally {
      generation++
      sending.delete(key)
      if (!failed && pending.has(key)) sendChange(key)
    }
  }

  function submitChange(fileName, field, value) {
    const key = field + ':' + fileName
    pending.set(key, { fileName, [field]: value })
    sendChange(key)
  }

  async function refreshListening() {
    if (!libraryLoaded || syncing || document.hidden) return
    syncing = true
    try {
      await migrateListening()
      const token = generation
      const state = await mediaJson(endpoint + '?revision=' + revision, { cache: 'no-store' })
      if (token !== generation) return
      if (!state?.revision) throw new Error('请更新音频服务')
      if (state.revision !== revision) applyListening(state)
      if (!pending.size && !sending.size) syncError.value = ''
    } catch (error) {
      syncError.value = '音频同步失败。' + error.message
    } finally {
      syncing = false
      for (const key of pending.keys()) sendChange(key)
    }
  }

  async function restoreListening(items) {
    applyListening({
      favorites: items.filter(a => a.favorite).map(a => a.fileName),
      progress: Object.fromEntries(items.filter(a => a.resume).map(a => [a.fileName, a.resume])),
    })
    try {
      await migrateListening()
    } catch (error) {
      syncError.value = '旧收藏与进度迁移失败，将自动重试。' + error.message
    }
  }

  async function loadLibrary(scanWhenEmpty = true) {
    loading.value = true
    errorMessage.value = ''
    try {
      let data = await mediaJson('/api/audio/info')
      if (scanWhenEmpty && !data?.audios?.length) data = await mediaJson('/api/audio/scan', { method: 'POST' })
      await restoreListening(data.audios)
      catalog.value = data?.categories || []
      audios.value = data?.audios || []
      if (currentAudio.value) {
        const refreshed = audios.value.find((item) => item.fileName === currentAudio.value.fileName)
        if (refreshed) currentAudio.value = refreshed
      }
      libraryLoaded = true
      if (!currentAudio.value && audios.value.length) selectAudio(audios.value[0], false)
    } catch (error) {
      errorMessage.value = error.message || '读取音频库失败，请确认后端服务已经启动。'
    } finally {
      loading.value = false
    }
  }

  async function scanLibrary() {
    loading.value = true
    errorMessage.value = ''
    try {
      const data = await mediaJson('/api/audio/scan', { method: 'POST' })
      await restoreListening(data.audios)
      libraryLoaded = true
      catalog.value = data?.categories || []
      audios.value = data?.audios || []
      if (!currentAudio.value && audios.value.length) selectAudio(audios.value[0], false)
    } catch (error) {
      errorMessage.value = error.message || '扫描音频库失败。'
    } finally {
      loading.value = false
    }
  }

  async function selectAudio(audio, autoplay = false) {
    if (!audio) return
    const isSame = currentAudio.value?.fileName === audio.fileName
    if (isSame) {
      if (autoplay && !isPlaying.value) await playMedia()
      return
    }

    const version = ++selectionVersion
    if (isPlaying.value) saveProgress()
    await flushPlaybackStats()
    if (version !== selectionVersion) return
    releaseMedia()
    currentAudio.value = audio
    currentTime.value = 0
    duration.value = 0
    countedFileName = ''
    sessionListenDuration = 0
    pendingAutoplay = autoplay
    await nextTick()
    if (version !== selectionVersion) return
    const element = audioElement.value
    if (!element) return
    element.src = mediaUrl(`/api/audio/file/${encodeURIComponent(audio.fileName)}`)
    element.volume = volume.value
    element.muted = muted.value
    element.playbackRate = playbackRate.value
    element.load()
    setupMediaSession()
    updateMediaSession()
  }

  function releaseMedia() {
    const element = audioElement.value
    if (!element) return
    element.pause()
    element.removeAttribute('src')
    element.load()
    isPlaying.value = false
    lastListenTick = 0
  }

  async function playMedia() {
    const element = audioElement.value
    if (!element || !currentAudio.value) return
    try {
      await element.play()
    } catch (error) {
      if (error?.name !== 'AbortError') errorMessage.value = '浏览器无法播放此音频格式或文件。'
    }
  }

  function togglePlay() {
    const element = audioElement.value
    if (!element) return
    if (element.paused) playMedia()
    else element.pause()
  }

  function onLoadedMetadata() {
    const element = audioElement.value
    if (!element) return
    duration.value = Number.isFinite(element.duration) ? element.duration : 0
    const resumeAt = savedProgress(currentAudio.value?.fileName)
    if (resumeAt > 0 && resumeAt < duration.value) element.currentTime = currentTime.value = resumeAt
    if (pendingAutoplay) {
      pendingAutoplay = false
      playMedia()
    }
  }

  function onDurationChange() {
    if (Number.isFinite(audioElement.value?.duration)) duration.value = audioElement.value.duration
  }

  function onTimeUpdate() {
    const element = audioElement.value
    if (!element) return
    currentTime.value = element.currentTime || 0
    if (!element.paused) {
      const now = performance.now()
      if (lastListenTick) sessionListenDuration += Math.min((now - lastListenTick) / 1000, 2)
      lastListenTick = now
    }
    if (!element.paused && Date.now() - lastProgressWrite > 5000) {
      saveProgress()
      lastProgressWrite = Date.now()
    }
    if ('mediaSession' in navigator && duration.value > 0) {
      try {
        navigator.mediaSession.setPositionState({
          duration: duration.value,
          playbackRate: element.playbackRate,
          position: Math.min(currentTime.value, duration.value),
        })
      } catch { /* 浏览器不支持当前状态时忽略 */ }
    }
  }

  function onPlay() {
    isPlaying.value = true
    lastListenTick = performance.now()
    if (currentAudio.value && countedFileName !== currentAudio.value.fileName) {
      countedFileName = currentAudio.value.fileName
      currentAudio.value.playCount = (currentAudio.value.playCount || 0) + 1
      currentAudio.value.lastPlayed = new Date().toISOString()
      reportPlaybackStats()
    }
    if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'playing'
  }

  function onPause() {
    if (isPlaying.value) saveProgress()
    isPlaying.value = false
    lastListenTick = 0
    flushPlaybackStats()
    if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'paused'
  }

  async function onEnded() {
    const version = selectionVersion
    isPlaying.value = false
    clearCurrentProgress()
    await flushPlaybackStats()
    if (autoNext.value && version === selectionVersion && currentAudio.value) playNext()
  }

  function onMediaError() {
    if (!currentAudio.value || !audioElement.value?.getAttribute('src')) return
    pendingAutoplay = false
    isPlaying.value = false
    errorMessage.value = `无法播放「${currentAudio.value.title}」，文件可能已移动或格式不受浏览器支持。`
  }

  function seekTo(event) {
    const value = Number(event.target.value)
    if (!audioElement.value || !Number.isFinite(value)) return
    audioElement.value.currentTime = value
    currentTime.value = value
    saveProgress()
  }

  function restartTrack() {
    if (!audioElement.value) return
    audioElement.value.currentTime = 0
    currentTime.value = 0
    clearCurrentProgress()
    playMedia()
  }

  function activeQueue() {
    return filteredAudios.value.length ? filteredAudios.value : audios.value
  }

  function playOffset(offset) {
    const queue = activeQueue()
    if (!queue.length) return
    const index = queue.findIndex((item) => item.fileName === currentAudio.value?.fileName)
    const target = queue[(Math.max(index, 0) + offset + queue.length) % queue.length]
    if (target.fileName === currentAudio.value?.fileName) restartTrack()
    else selectAudio(target, true)
  }

  function playPrevious() {
    if (currentTime.value > 5) restartTrack()
    else playOffset(-1)
  }

  function playNext() {
    playOffset(1)
  }

  function playRandom() {
    if (!audios.value.length) return
    let choices = audios.value
    if (choices.length > 1 && currentAudio.value) {
      choices = choices.filter((item) => item.fileName !== currentAudio.value.fileName)
    }
    selectAudio(choices[Math.floor(Math.random() * choices.length)], true)
  }

  function changeVolume(event) {
    const value = Number(event.target.value)
    volume.value = value
    muted.value = value === 0
    if (audioElement.value) {
      audioElement.value.volume = value
      audioElement.value.muted = muted.value
    }
    persistSettings()
  }

  function toggleMute() {
    muted.value = !muted.value
    if (audioElement.value) audioElement.value.muted = muted.value
  }

  function applyPlaybackRate() {
    if (audioElement.value) audioElement.value.playbackRate = playbackRate.value
    persistSettings()
  }

  function isFavorite(fileName) {
    return favorites.value.includes(fileName)
  }

  function toggleFavorite(fileName) {
    favorites.value = isFavorite(fileName)
      ? favorites.value.filter((item) => item !== fileName)
      : [...favorites.value, fileName]
    submitChange(fileName, 'favorite', isFavorite(fileName))
  }

  function savedProgress(fileName) {
    return Number(progress.value[fileName]?.time || 0)
  }

  function progressPercent(fileName) {
    const item = progress.value[fileName]
    if (!item?.time || !item?.duration) return 0
    return Math.min(100, Math.round((item.time / item.duration) * 100))
  }

  function saveProgress() {
    const fileName = currentAudio.value?.fileName
    if (!fileName || !duration.value) return
    const time = audioElement.value?.currentTime ?? currentTime.value
    if (!Number.isFinite(time) || time < 0) return
    writePosition(fileName, time >= duration.value ? 0 : time)
  }

  function writePosition(fileName, time) {
    if (!duration.value || progress.value[fileName]?.time === time) return
    const point = { time, duration: duration.value }
    progress.value[fileName] = point
    submitChange(fileName, 'resume', point)
  }

  function clearCurrentProgress() {
    const fileName = currentAudio.value?.fileName
    if (!fileName) return
    writePosition(fileName, 0)
  }

  function reportPlaybackStats() {
    if (!currentAudio.value) return Promise.resolve()
    const body = {
      fileName: currentAudio.value.fileName,
      playCount: currentAudio.value.playCount || 0,
      listenDuration: (currentAudio.value.listenDuration || 0) + Math.round(sessionListenDuration),
      lastPlayed: currentAudio.value.lastPlayed || new Date().toISOString(),
    }
    statsWriteQueue = statsWriteQueue
      .catch(() => undefined)
      .then(() => mediaJson('/api/audio/play-info', {
        method: 'PUT',
        body,
      }))
      .catch(() => undefined)
    return statsWriteQueue
  }

  async function flushPlaybackStats() {
    if (!currentAudio.value || sessionListenDuration < 0.5) return
    const listened = Math.round(sessionListenDuration)
    currentAudio.value.listenDuration = (currentAudio.value.listenDuration || 0) + listened
    sessionListenDuration = 0
    await reportPlaybackStats()
  }

  function updateMediaSession() {
    if (!('mediaSession' in navigator) || typeof MediaMetadata === 'undefined' || !currentAudio.value) return
    navigator.mediaSession.metadata = new MediaMetadata({
      title: currentAudio.value.title,
      artist: currentAudio.value.author || '未知作者',
      album: 'Omnook 音频库',
    })
  }

  function setupMediaSession() {
    if (!('mediaSession' in navigator)) return
    const handlers = {
      play: playMedia,
      pause: () => audioElement.value?.pause(),
      previoustrack: playPrevious,
      nexttrack: playNext,
      seekbackward: (event) => {
        if (audioElement.value) audioElement.value.currentTime = Math.max(0, audioElement.value.currentTime - (event.seekOffset || 10))
      },
      seekforward: (event) => {
        if (audioElement.value) audioElement.value.currentTime = Math.min(duration.value, audioElement.value.currentTime + (event.seekOffset || 10))
      },
      seekto: (event) => {
        if (audioElement.value && event.seekTime != null) audioElement.value.currentTime = event.seekTime
      },
    }
    Object.entries(handlers).forEach(([action, handler]) => {
      try { navigator.mediaSession.setActionHandler(action, handler) } catch { /* 可选能力 */ }
    })
  }

  function clearMediaSession() {
    if (!('mediaSession' in navigator)) return
    ;['play', 'pause', 'previoustrack', 'nexttrack', 'seekbackward', 'seekforward', 'seekto'].forEach((action) => {
      try { navigator.mediaSession.setActionHandler(action, null) } catch { /* 可选能力 */ }
    })
    navigator.mediaSession.metadata = null
  }

  function coverStyle(audio) {
    let hash = 0
    for (const char of audio.fileName) hash = ((hash << 5) - hash + char.charCodeAt(0)) | 0
    const hue = Math.abs(hash) % 360
    return { '--cover-a': `hsl(${hue} 72% 52%)`, '--cover-b': `hsl(${(hue + 58) % 360} 78% 38%)` }
  }

  function formatDuration(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) return '00:00'
    const total = Math.floor(seconds)
    const hours = Math.floor(total / 3600)
    const minutes = Math.floor((total % 3600) / 60)
    const secs = total % 60
    return hours
      ? `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
      : `${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
  }

  function formatLongDuration(seconds) {
    const total = Math.max(0, Math.round(seconds || 0))
    if (total < 60) return `${total} 秒`
    if (total < 3600) return `${Math.floor(total / 60)} 分钟`
    return `${Math.floor(total / 3600)} 小时 ${Math.floor((total % 3600) / 60)} 分`
  }


  async function ensureLibrary() {
    if (!libraryLoaded && !loading.value) await loadLibrary()
    else if (libraryLoaded) await refreshListening()
  }

  function stopPlayback() {
    selectionVersion++
    pendingAutoplay = false
    if (isPlaying.value) saveProgress()
    flushPlaybackStats()
    releaseMedia()
    currentAudio.value = null
    currentTime.value = 0
    duration.value = 0
    clearMediaSession()
  }

  function flushListening() {
    if (isPlaying.value) saveProgress()
    for (const key of pending.keys()) sendChange(key)
  }

  function visibilityChanged() {
    if (document.hidden) flushListening()
    else refreshListening()
  }

  function initializePlayback() {
    setupMediaSession()
    window.addEventListener('pagehide', flushListening)
    window.addEventListener('focus', refreshListening)
    document.addEventListener('visibilitychange', visibilityChanged)
    syncTimer ??= window.setInterval(refreshListening, 10000)
  }

  function disposePlayback() {
    window.removeEventListener('pagehide', flushListening)
    window.removeEventListener('focus', refreshListening)
    document.removeEventListener('visibilitychange', visibilityChanged)
    window.clearInterval(syncTimer)
    syncTimer = null
    stopPlayback()
  }

  watch(autoNext, persistSettings)

  playback = {
    audioElement, audios, currentAudio, currentTime, duration, isPlaying,
    selectedCategory, selectedTag, categories, tags, saveMetadata, changeCategory,
    loading, errorMessage, searchKeyword, selectedAuthor, filterMode, sortBy,
    volume, muted, playbackRate, autoNext, playbackRates, authors,
    authorCount, totalPlayCount, totalListenDuration, currentListenDuration, filteredAudios, scanLibrary,
    selectAudio, togglePlay, onLoadedMetadata, onDurationChange, onTimeUpdate, onPlay,
    onPause, onEnded, onMediaError, seekTo, restartTrack, playPrevious,
    playNext, playRandom, changeVolume, toggleMute, applyPlaybackRate, isFavorite,
    toggleFavorite, savedProgress, progressPercent, coverStyle, formatDuration, formatLongDuration,
    ensureLibrary, stopPlayback, initializePlayback, disposePlayback, syncError, refreshListening,
  }
  return playback
}
