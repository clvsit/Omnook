import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { DIFFICULTY_REWARDS, PENALTY_PRESETS, levelProgress } from '@/quest/constants/game'
import type {
  ActivityEvent,
  DailyReview,
  GameState,
  QuestTask,
  Reward,
  TaskDraft,
} from '@/quest/types/game'
import { localDateKey } from '@/quest/utils/date'

const STORAGE_KEY = 'questday-frontend-state-v1'

const uuid = () => crypto.randomUUID()
const isoDaysAgo = (days: number, hour = 9) => {
  const date = new Date()
  date.setDate(date.getDate() - days)
  date.setHours(hour, 0, 0, 0)
  return date.toISOString()
}

const seedState = (): GameState => {
  const today = localDateKey()
  const tomorrow = new Date()
  tomorrow.setDate(tomorrow.getDate() + 1)

  return {
    player: {
      nickname: '冒险者',
      totalXp: 255,
      coins: 85,
      currentStreak: 4,
      longestStreak: 9,
      lastActiveDate: today,
    },
    tasks: [
      {
        id: uuid(),
        title: '列出今天最重要的三件事',
        note: '先确认方向，再开始赶路',
        type: 'daily',
        difficulty: 'easy',
        status: 'completed',
        plannedDate: null,
        dueDate: null,
        weekdays: [1, 2, 3, 4, 5, 6, 7],
        targetCount: 1,
        focusDate: today,
        checkIns: [isoDaysAgo(0, 8)],
        createdAt: isoDaysAgo(18),
      },
      {
        id: uuid(),
        title: '专注完成一个 45 分钟工作块',
        note: '关闭通知，只推进当前最重要的工作',
        type: 'daily',
        difficulty: 'medium',
        status: 'active',
        plannedDate: null,
        dueDate: null,
        weekdays: [1, 2, 3, 4, 5],
        targetCount: 1,
        penaltyEnabled: true,
        penaltyId: 'random',
        focusDate: today,
        checkIns: [],
        createdAt: isoDaysAgo(14),
      },
      {
        id: uuid(),
        title: '完成 QuestDay 前端界面',
        note: '先完成页面骨架和核心交互，不追求一次完美',
        type: 'todo',
        difficulty: 'hard',
        status: 'active',
        plannedDate: today,
        dueDate: localDateKey(tomorrow),
        weekdays: [],
        targetCount: 1,
        focusDate: today,
        checkIns: [],
        createdAt: isoDaysAgo(2),
      },
      {
        id: uuid(),
        title: '喝水',
        note: '目标 4 杯，给身体补充能量',
        type: 'habit',
        difficulty: 'easy',
        status: 'active',
        plannedDate: null,
        dueDate: null,
        weekdays: [],
        targetCount: 4,
        penaltyEnabled: true,
        penaltyId: 'penalty-fitness',
        focusDate: null,
        checkIns: [isoDaysAgo(0, 9), isoDaysAgo(0, 11)],
        createdAt: isoDaysAgo(30),
      },
      {
        id: uuid(),
        title: '阅读 20 分钟',
        note: '继续读手边的书，不要求做完整笔记',
        type: 'habit',
        difficulty: 'medium',
        status: 'active',
        plannedDate: null,
        dueDate: null,
        weekdays: [],
        targetCount: 1,
        focusDate: null,
        checkIns: [],
        createdAt: isoDaysAgo(21),
      },
      {
        id: 'task-overdue-sample',
        title: '整理桌面与下载文件夹',
        note: '已经超过计划日期，需要尽快收尾',
        type: 'todo',
        difficulty: 'easy',
        status: 'active',
        plannedDate: localDateKey(new Date(Date.now() - 86400000 * 3)),
        dueDate: localDateKey(new Date(Date.now() - 86400000)),
        weekdays: [],
        targetCount: 1,
        penaltyEnabled: true,
        penaltyId: 'penalty-dress',
        focusDate: null,
        checkIns: [],
        createdAt: isoDaysAgo(5),
      },
      {
        id: uuid(),
        title: '整理产品需求文档',
        note: '确认 MVP 范围、数据格式与技术栈',
        type: 'todo',
        difficulty: 'hard',
        status: 'completed',
        plannedDate: localDateKey(new Date(Date.now() - 86400000)),
        dueDate: null,
        weekdays: [],
        targetCount: 1,
        focusDate: null,
        checkIns: [isoDaysAgo(1, 16)],
        createdAt: isoDaysAgo(4),
      },
    ],
    rewards: [
      { id: uuid(), title: '悠闲喝杯咖啡', description: '放下屏幕，认真休息二十分钟', icon: '☕', cost: 25, archived: false },
      { id: uuid(), title: '看一集喜欢的剧', description: '不带愧疚地享受一个完整故事', icon: '🎬', cost: 40, archived: false },
      { id: uuid(), title: '游戏时间一小时', description: '把这一小时留给纯粹的快乐', icon: '🎮', cost: 60, archived: false },
      { id: uuid(), title: '买一本新书', description: '为下一段探索准备一张地图', icon: '📚', cost: 120, archived: false },
    ],
    penalties: PENALTY_PRESETS.map((penalty) => ({ ...penalty })),
    penaltyRecords: [],
    events: [
      { id: uuid(), type: 'task_completed', title: '列出今天最重要的三件事', detail: '轻松任务', xpDelta: 10, coinDelta: 5, occurredAt: isoDaysAgo(0, 8), localDate: today },
      { id: uuid(), type: 'habit_checked', title: '喝水', detail: '今日第 2 / 4 次', xpDelta: 10, coinDelta: 5, occurredAt: isoDaysAgo(0, 11), localDate: today },
      { id: uuid(), type: 'task_completed', title: '整理产品需求文档', detail: '困难任务', xpDelta: 35, coinDelta: 18, occurredAt: isoDaysAgo(1, 16), localDate: localDateKey(new Date(Date.now() - 86400000)) },
      { id: uuid(), type: 'task_completed', title: '回顾本周计划', detail: '普通任务', xpDelta: 20, coinDelta: 10, occurredAt: isoDaysAgo(2, 20), localDate: localDateKey(new Date(Date.now() - 86400000 * 2)) },
      { id: uuid(), type: 'reward_redeemed', title: '悠闲喝杯咖啡', detail: '奖励兑换', xpDelta: 0, coinDelta: -25, occurredAt: isoDaysAgo(3, 15), localDate: localDateKey(new Date(Date.now() - 86400000 * 3)) },
    ],
    reviews: {},
  }
}

const loadState = () => {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return seedState()
    const saved = JSON.parse(raw) as Partial<GameState>
    const fresh = seedState()
    return {
      ...fresh,
      ...saved,
      player: saved.player ?? fresh.player,
      tasks: (saved.tasks ?? fresh.tasks).map((task) => ({
        penaltyEnabled: false,
        penaltyId: null,
        ...task,
      })),
      rewards: saved.rewards ?? fresh.rewards,
      penalties: saved.penalties ?? fresh.penalties,
      penaltyRecords: saved.penaltyRecords ?? fresh.penaltyRecords,
      events: saved.events ?? fresh.events,
      reviews: saved.reviews ?? fresh.reviews,
    } as GameState
  } catch {
    return seedState()
  }
}

export const useGameStore = defineStore('game', () => {
  const initial = loadState()
  const player = ref(initial.player)
  const tasks = ref(initial.tasks)
  const rewards = ref(initial.rewards)
  const penalties = ref(initial.penalties)
  const penaltyRecords = ref(initial.penaltyRecords)
  const events = ref(initial.events)
  const reviews = ref(initial.reviews)
  const backendConnected = ref(false)
  const backendError = ref('')

  const today = computed(() => localDateKey())
  const progress = computed(() => levelProgress(player.value.totalXp))

  const todayTasks = computed(() => {
    const isoWeekday = new Date().getDay() || 7
    return tasks.value.filter((task) => {
      if (task.status === 'archived') return false
      if (task.type === 'habit') return true
      if (task.type === 'daily') return task.weekdays.includes(isoWeekday)
      return (
        task.status !== 'completed' &&
        (task.plannedDate === today.value ||
          task.focusDate === today.value ||
          Boolean(task.dueDate && task.dueDate <= today.value))
      )
    })
  })

  const focusTasks = computed(() =>
    todayTasks.value.filter((task) => task.focusDate === today.value).slice(0, 3),
  )

  const activeRewards = computed(() => rewards.value.filter((reward) => !reward.archived))
  const activePenalties = computed(() => penalties.value.filter((penalty) => penalty.enabled))
  const pendingPenalties = computed(() =>
    penaltyRecords.value.filter((record) => record.status === 'pending'),
  )

  const checkInsToday = (task: QuestTask) =>
    task.checkIns.filter((timestamp) => localDateKey(new Date(timestamp)) === today.value).length

  const isDoneToday = (task: QuestTask) => {
    const count = checkInsToday(task)
    return task.type === 'habit' ? count >= task.targetCount : count > 0
  }

  const todayEvents = computed(() =>
    events.value.filter((event) => event.localDate === today.value),
  )

  const todayStats = computed(() => {
    const planTasks = todayTasks.value.filter((task) => task.type !== 'habit')
    const finished = planTasks.filter(isDoneToday).length
    return {
      completed: todayEvents.value.filter((event) =>
        ['task_completed', 'habit_checked'].includes(event.type),
      ).length,
      coins: todayEvents.value.reduce((total, event) => total + Math.max(0, event.coinDelta), 0),
      rate: planTasks.length ? Math.round((finished / planTasks.length) * 100) : 0,
    }
  })

  const persist = () => {
    const value: GameState = {
      player: player.value,
      tasks: tasks.value,
      rewards: rewards.value,
      penalties: penalties.value,
      penaltyRecords: penaltyRecords.value,
      events: events.value,
      reviews: reviews.value,
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(value))
  }

  const hydrate = (state: GameState) => {
    player.value = state.player
    tasks.value = state.tasks
    rewards.value = state.rewards
    penalties.value = state.penalties
    penaltyRecords.value = state.penaltyRecords
    events.value = state.events
    reviews.value = state.reviews
    persist()
  }

  const setBackendStatus = (connected: boolean, error = '') => {
    backendConnected.value = connected
    backendError.value = error
  }

  const updateStreak = () => {
    if (player.value.lastActiveDate === today.value) return
    const yesterday = new Date()
    yesterday.setDate(yesterday.getDate() - 1)
    player.value.currentStreak =
      player.value.lastActiveDate === localDateKey(yesterday)
        ? player.value.currentStreak + 1
        : 1
    player.value.longestStreak = Math.max(
      player.value.longestStreak,
      player.value.currentStreak,
    )
    player.value.lastActiveDate = today.value
  }

  const checkInTask = (taskId: string) => {
    const task = tasks.value.find((item) => item.id === taskId)
    if (!task) return null

    const currentCount = checkInsToday(task)
    if (task.type !== 'habit' && currentCount > 0) return undoLatestCheckIn(taskId)

    const difficultyMeta = DIFFICULTY_REWARDS[task.difficulty]
    const xp = task.xp ?? difficultyMeta.xp
    const coins = task.coins ?? difficultyMeta.coins
    const earnsReward = task.type !== 'habit' || currentCount < task.targetCount
    const timestamp = new Date().toISOString()
    task.checkIns.push(timestamp)
    if (task.type === 'todo') task.status = 'completed'

    if (earnsReward) {
      player.value.totalXp += xp
      player.value.coins += coins
    }
    updateStreak()

    const event: ActivityEvent = {
      id: uuid(),
      type: task.type === 'habit' ? 'habit_checked' : 'task_completed',
      title: task.title,
      detail:
        task.type === 'habit'
          ? `今日第 ${currentCount + 1} / ${task.targetCount} 次`
          : `${difficultyMeta.label}任务`,
      xpDelta: earnsReward ? xp : 0,
      coinDelta: earnsReward ? coins : 0,
      occurredAt: timestamp,
      localDate: today.value,
    }
    events.value.unshift(event)
    persist()
    return event
  }

  const undoLatestCheckIn = (taskId: string) => {
    const task = tasks.value.find((item) => item.id === taskId)
    if (!task) return null
    const todayIndexes = task.checkIns
      .map((timestamp, index) => ({ timestamp, index }))
      .filter(({ timestamp }) => localDateKey(new Date(timestamp)) === today.value)
    const latest = todayIndexes.at(-1)
    if (!latest) return null

    task.checkIns.splice(latest.index, 1)
    if (task.type === 'todo') task.status = 'active'
    const sourceEvent = events.value.find(
      (event) =>
        event.title === task.title &&
        event.localDate === today.value &&
        ['task_completed', 'habit_checked'].includes(event.type),
    )
    const xp = sourceEvent?.xpDelta ?? 0
    const coins = sourceEvent?.coinDelta ?? 0
    player.value.totalXp = Math.max(0, player.value.totalXp - xp)
    player.value.coins = Math.max(0, player.value.coins - coins)
    events.value.unshift({
      id: uuid(),
      type: 'task_uncompleted',
      title: task.title,
      detail: '撤销一次完成',
      xpDelta: -xp,
      coinDelta: -coins,
      occurredAt: new Date().toISOString(),
      localDate: today.value,
    })
    persist()
    return task
  }

  const addTask = (draft: TaskDraft) => {
    const task: QuestTask = {
      id: uuid(),
      ...draft,
      status: 'active',
      focusDate: null,
      checkIns: [],
      createdAt: new Date().toISOString(),
    }
    tasks.value.unshift(task)
    persist()
    return task
  }

  const updateTask = (id: string, draft: TaskDraft) => {
    const task = tasks.value.find((item) => item.id === id)
    if (!task) return
    Object.assign(task, draft)
    persist()
  }

  const archiveTask = (id: string) => {
    const task = tasks.value.find((item) => item.id === id)
    if (!task) return
    task.status = 'archived'
    task.focusDate = null
    persist()
  }

  const toggleFocus = (id: string) => {
    const task = tasks.value.find((item) => item.id === id)
    if (!task) return false
    if (task.focusDate === today.value) {
      task.focusDate = null
      persist()
      return true
    }
    if (focusTasks.value.length >= 3) return false
    task.focusDate = today.value
    persist()
    return true
  }

  const addReward = (payload: Omit<Reward, 'id' | 'archived'>) => {
    rewards.value.push({ id: uuid(), archived: false, ...payload })
    persist()
  }

  const redeemReward = (id: string) => {
    const reward = rewards.value.find((item) => item.id === id)
    if (!reward || player.value.coins < reward.cost) return false
    player.value.coins -= reward.cost
    events.value.unshift({
      id: uuid(),
      type: 'reward_redeemed',
      title: reward.title,
      detail: '奖励兑换',
      xpDelta: 0,
      coinDelta: -reward.cost,
      occurredAt: new Date().toISOString(),
      localDate: today.value,
    })
    persist()
    return true
  }

  const archiveReward = (id: string) => {
    const reward = rewards.value.find((item) => item.id === id)
    if (!reward) return
    reward.archived = true
    persist()
  }

  const checkInsOnDate = (task: QuestTask, date: string) =>
    task.checkIns.filter((timestamp) => localDateKey(new Date(timestamp)) === date).length

  const selectPenalty = (task: QuestTask, sourceDate: string) => {
    const available = activePenalties.value
    if (!available.length) return null
    if (task.penaltyId && task.penaltyId !== 'random') {
      const selected = available.find((penalty) => penalty.id === task.penaltyId)
      if (selected) return selected
    }
    const seed = `${task.id}-${sourceDate}`
      .split('')
      .reduce((total, character) => total + character.charCodeAt(0), 0)
    return available[seed % available.length] ?? null
  }

  const assignPenalty = (task: QuestTask, reason: string, sourceDate: string) => {
    const hasPendingForTask = penaltyRecords.value.some(
      (record) => record.taskId === task.id && record.status === 'pending',
    )
    if (hasPendingForTask) return false
    const exists = penaltyRecords.value.some(
      (record) => record.taskId === task.id && record.sourceDate === sourceDate,
    )
    if (exists) return false
    const penalty = selectPenalty(task, sourceDate)
    if (!penalty) return false
    penaltyRecords.value.unshift({
      id: uuid(),
      taskId: task.id,
      taskTitle: task.title,
      penaltyId: penalty.id,
      penaltyTitle: penalty.title,
      penaltyIcon: penalty.icon,
      reason,
      sourceDate,
      assignedAt: new Date().toISOString(),
      status: 'pending',
      completedAt: null,
    })
    return true
  }

  const evaluatePenalties = () => {
    const yesterday = new Date()
    yesterday.setDate(yesterday.getDate() - 1)
    const yesterdayKey = localDateKey(yesterday)
    const yesterdayWeekday = yesterday.getDay() || 7
    let changed = false

    tasks.value.forEach((task) => {
      if (!task.penaltyEnabled || task.status === 'archived') return
      const createdDate = localDateKey(new Date(task.createdAt))

      if (task.type === 'todo' && task.status !== 'completed' && task.dueDate && task.dueDate < today.value) {
        changed = assignPenalty(task, `一次任务已于 ${task.dueDate} 超时`, task.dueDate) || changed
      }
      if (createdDate > yesterdayKey) return
      if (task.type === 'daily' && task.weekdays.includes(yesterdayWeekday) && checkInsOnDate(task, yesterdayKey) === 0) {
        changed = assignPenalty(task, '周期任务在计划日内未完成', yesterdayKey) || changed
      }
      if (task.type === 'habit' && checkInsOnDate(task, yesterdayKey) < task.targetCount) {
        changed = assignPenalty(
          task,
          `习惯只完成 ${checkInsOnDate(task, yesterdayKey)} / ${task.targetCount} 次`,
          yesterdayKey,
        ) || changed
      }
    })
    if (changed) persist()
  }

  const completePenalty = (id: string) => {
    const record = penaltyRecords.value.find((item) => item.id === id)
    if (!record || record.status === 'completed') return false
    record.status = 'completed'
    record.completedAt = new Date().toISOString()
    persist()
    return true
  }

  const setPenaltyEnabled = (id: string, enabled: boolean) => {
    const penalty = penalties.value.find((item) => item.id === id)
    if (!penalty) return
    penalty.enabled = enabled
    persist()
  }

  const saveReview = (review: Omit<DailyReview, 'updatedAt'>) => {
    reviews.value[review.date] = { ...review, updatedAt: new Date().toISOString() }
    persist()
  }

  const updateNickname = (nickname: string) => {
    player.value.nickname = nickname.trim() || '冒险者'
    persist()
  }

  const exportState = (): GameState => ({
    player: player.value,
    tasks: tasks.value,
    rewards: rewards.value,
    penalties: penalties.value,
    penaltyRecords: penaltyRecords.value,
    events: events.value,
    reviews: reviews.value,
  })

  const resetDemo = () => {
    const fresh = seedState()
    player.value = fresh.player
    tasks.value = fresh.tasks
    rewards.value = fresh.rewards
    penalties.value = fresh.penalties
    penaltyRecords.value = fresh.penaltyRecords
    events.value = fresh.events
    reviews.value = fresh.reviews
    persist()
  }

  evaluatePenalties()

  return {
    player,
    tasks,
    rewards,
    penalties,
    penaltyRecords,
    events,
    reviews,
    backendConnected,
    backendError,
    today,
    progress,
    todayTasks,
    focusTasks,
    activeRewards,
    activePenalties,
    pendingPenalties,
    todayEvents,
    todayStats,
    checkInsToday,
    isDoneToday,
    checkInTask,
    undoLatestCheckIn,
    addTask,
    updateTask,
    archiveTask,
    toggleFocus,
    addReward,
    redeemReward,
    archiveReward,
    completePenalty,
    setPenaltyEnabled,
    evaluatePenalties,
    saveReview,
    updateNickname,
    exportState,
    resetDemo,
    hydrate,
    setBackendStatus,
  }
})
