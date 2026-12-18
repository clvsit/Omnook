import type { StoreGeneric } from 'pinia'

import { api } from '@/quest/api/client'
import type { ActivityEvent, DailyReview, QuestTask, Reward, TaskDraft } from '@/quest/types/game'

type GameStore = StoreGeneric & {
  backendConnected: boolean
  backendError: string
  today: string
  tasks: QuestTask[]
  events: ActivityEvent[]
  focusTasks: QuestTask[]
  hydrate: (state: Awaited<ReturnType<typeof api.bootstrap>>) => void
  setBackendStatus: (connected: boolean, error?: string) => void
}

export const connectBackend = async (game: GameStore) => {
  const refresh = async () => {
    const state = await api.bootstrap()
    game.hydrate(state)
    game.setBackendStatus(true)
  }

  try {
    await refresh()
    await api.evaluatePenalties()
    await refresh()
  } catch {
    game.setBackendStatus(false)
  }

  game.$onAction(({ name, args, after }) => {
    if (!game.backendConnected) return
    const taskId = typeof args[0] === 'string' ? args[0] : undefined
    const taskBefore = taskId ? game.tasks.find((task) => task.id === taskId) : undefined
    const wasDone = taskBefore
      ? taskBefore.checkIns.some(
          (stamp) => new Date(stamp).toLocaleDateString('en-CA') === game.today,
        )
      : false
    const sourceEvent = taskBefore
      ? game.events.find(
          (event) =>
            (event.entityId === taskBefore.id || event.title === taskBefore.title) &&
            ['task_completed', 'habit_checked'].includes(event.type) &&
            event.localDate === game.today &&
            !event.metadata?.undone,
        )
      : undefined

    after((result) => {
      const sync = async () => {
        switch (name) {
          case 'addTask':
            await api.createTask(args[0] as TaskDraft)
            break
          case 'updateTask':
            await api.updateTask(args[0] as string, args[1] as TaskDraft)
            break
          case 'archiveTask':
            await api.archiveTask(args[0] as string)
            break
          case 'toggleFocus':
            if (result !== false) {
              await api.setFocus(
                game.today,
                game.focusTasks.map((task: QuestTask) => task.id),
              )
            }
            break
          case 'checkInTask':
            if (wasDone && taskBefore?.type !== 'habit' && sourceEvent && taskId) {
              await api.undoCheckIn(taskId, sourceEvent.id)
            } else if (taskId) {
              await api.checkIn(taskId)
            }
            break
          case 'addReward':
            await api.createReward(args[0] as Omit<Reward, 'id' | 'archived'>)
            break
          case 'redeemReward':
            if (result === true) await api.redeemReward(args[0] as string)
            break
          case 'archiveReward':
            await api.archiveReward(args[0] as string)
            break
          case 'setPenaltyEnabled':
            await api.updatePenalty(args[0] as string, args[1] as boolean)
            break
          case 'evaluatePenalties':
            await api.evaluatePenalties()
            break
          case 'completePenalty':
            if (result === true) await api.completePenalty(args[0] as string)
            break
          case 'saveReview':
            await api.saveReview(args[0] as Omit<DailyReview, 'updatedAt'>)
            break
          case 'updateNickname':
            await api.updateNickname(args[0] as string)
            break
          case 'resetDemo':
            await api.reset()
            break
          default:
            return
        }
        await refresh()
      }
      void sync().catch(async (error: unknown) => {
        game.setBackendStatus(true, error instanceof Error ? error.message : '保存失败')
        await refresh().catch(() => game.setBackendStatus(false, '后端连接已断开'))
      })
    })
  })
}
