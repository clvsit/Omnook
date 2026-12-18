export type TaskType = 'daily' | 'todo' | 'habit'
export type Difficulty = 'easy' | 'medium' | 'hard'
export type TaskStatus = 'active' | 'completed' | 'archived'

export interface QuestTask {
  id: string
  title: string
  note: string
  type: TaskType
  difficulty: Difficulty
  xp?: number
  coins?: number
  status: TaskStatus
  plannedDate: string | null
  dueDate: string | null
  weekdays: number[]
  targetCount: number
  penaltyEnabled?: boolean
  penaltyId?: string | null
  focusDate: string | null
  checkIns: string[]
  createdAt: string
  updatedAt?: string
  archivedAt?: string | null
}

export interface Reward {
  id: string
  title: string
  description: string
  icon: string
  cost: number
  archived: boolean
  createdAt?: string
  updatedAt?: string
}

export interface Penalty {
  id: string
  title: string
  description: string
  icon: string
  enabled: boolean
}

export interface PenaltyRecord {
  id: string
  taskId: string
  taskTitle: string
  penaltyId: string
  penaltyTitle: string
  penaltyIcon: string
  reason: string
  sourceDate: string
  assignedAt: string
  status: 'pending' | 'completed'
  completedAt: string | null
}

export interface ActivityEvent {
  id: string
  type:
    | 'task_completed'
    | 'task_uncompleted'
    | 'habit_checked'
    | 'reward_redeemed'
    | 'penalty_assigned'
    | 'penalty_completed'
    | 'reward_adjustment'
  entityId?: string
  title: string
  detail: string
  xpDelta: number
  coinDelta: number
  occurredAt: string
  localDate: string
  metadata?: Record<string, unknown>
}

export interface DailyReview {
  date: string
  wins: string
  blockers: string
  tomorrowFocus: string
  notes: string
  updatedAt: string
}

export interface Player {
  nickname: string
  totalXp: number
  coins: number
  currentStreak: number
  longestStreak: number
  lastActiveDate: string | null
}

export interface GameState {
  player: Player
  tasks: QuestTask[]
  rewards: Reward[]
  penalties: Penalty[]
  penaltyRecords: PenaltyRecord[]
  events: ActivityEvent[]
  reviews: Record<string, DailyReview>
}

export interface TaskDraft {
  title: string
  note: string
  type: TaskType
  difficulty: Difficulty
  xp: number
  coins: number
  plannedDate: string | null
  dueDate: string | null
  weekdays: number[]
  targetCount: number
  penaltyEnabled: boolean
  penaltyId: string | null
}

export interface BootstrapResponse extends GameState {
  today: string
  todayStats: { completed: number; coins: number; rate: number }
}
