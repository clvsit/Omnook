import { computed, ref } from 'vue'
import { restorePuzzleSession } from '../utils/videoPuzzle.js'
import { makeSegments, selectedSegment } from '../utils/choiceWheel.js'
import { PENALTY_TASKS_KEY, readPenaltyTasks, validPenaltyList } from '../utils/exitPenalties.js'

export const VIDEO_PUZZLE_STORAGE_KEY = 'myhome:video-puzzle:v1'

export function createVideoPuzzleSession(storage, getNow = () => Date.now()) {
  const session = ref(null)
  const storageError = ref('')
  const interferenceSuspended = ref(false)
  const forcedWatch = computed(() => session.value?.phase === 'watch')
  const activeRoute = computed(() => session.value?.game === 'memory' ? 'memoryMatch' : session.value?.game === 'water' ? 'waterSort' : session.value?.game === 'differences' ? 'spotDifferences' : 'videoQuizPuzzle')

  function restore(raw) {
    try { session.value = restorePuzzleSession(raw, getNow()); storageError.value = '' }
    catch { storageError.value = '无法读取上次挑战的记录，请检查浏览器的本地存储设置。' }
  }
  try { restore(storage.getItem(VIDEO_PUZZLE_STORAGE_KEY)) }
  catch { storageError.value = '无法读取上次挑战的记录，请检查浏览器的本地存储设置。' }

  function persist() {
    try {
      if (session.value) storage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(session.value))
      else storage.removeItem(VIDEO_PUZZLE_STORAGE_KEY)
      storageError.value = ''
      return true
    } catch { storageError.value = '挑战进度保存失败，请检查本地存储空间；当前页面仍可继续。'; return false }
  }
  function checkDeadline() {
    if (session.value?.phase === 'puzzle' && getNow() >= session.value.deadline) {
      session.value = { ...session.value, phase: 'watch', watched: 0 }
      persist()
    }
  }
  function onStorage(event) {
    if (event.key === VIDEO_PUZZLE_STORAGE_KEY) restore(event.newValue)
  }
  function drawExitPenalty(options, random = () => crypto.getRandomValues(new Uint32Array(1))[0] / 4294967296) {
    if (!forcedWatch.value) return null
    if (session.value.exitDraw) return session.value.exitDraw
    if (!validPenaltyList(options)) { storageError.value = '惩罚列表至少需要两项有效且权重大于 0 的条目。'; return null }
    const rotation = 1440 + Math.max(0, Math.min(1 - Number.EPSILON, random())) * 360
    const snapshot = options.map(item => ({ ...item }))
    const selected = selectedSegment(makeSegments(snapshot), rotation)
    const draw = { id: crypto.randomUUID(), rotation, drawnAt: getNow(), penalty: { id: selected.id, label: selected.label, details: selected.details, category: selected.category }, options: snapshot }
    const next = { ...session.value, exitDraw: draw }
    try { storage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next)) }
    catch { storageError.value = '抽签结果保存失败，请检查本地存储后重试。'; return null }
    session.value = next
    return draw
  }
  function acceptPenaltyExit() {
    const current = session.value
    if (!forcedWatch.value || !current.exitDraw) return false
    const draw = current.exitDraw
    const acceptedAt = getNow()
    const next = { ...current, phase: 'exited', exitDraw: { ...draw, acceptedAt } }
    try {
      const tasks = readPenaltyTasks(storage)
      if (!tasks.some(task => task.id === draw.id)) tasks.unshift({ ...draw.penalty, id: draw.id, acceptedAt, videoTitle: current.video.title, completed: false })
      storage.setItem(PENALTY_TASKS_KEY, JSON.stringify(tasks))
      storage.setItem(VIDEO_PUZZLE_STORAGE_KEY, JSON.stringify(next))
    } catch { storageError.value = '惩罚任务保存失败，暂未退出观看，请重试。'; return false }
    session.value = next
    storageError.value = ''
    return true
  }
  return { session, storageError, interferenceSuspended, forcedWatch, activeRoute, persist, checkDeadline, onStorage, drawExitPenalty, acceptPenaltyExit }
}

let shared
export function useVideoPuzzleSession() {
  if (!shared) shared = createVideoPuzzleSession({
    getItem: key => localStorage.getItem(key),
    setItem: (key, value) => localStorage.setItem(key, value),
    removeItem: key => localStorage.removeItem(key),
  })
  return shared
}
