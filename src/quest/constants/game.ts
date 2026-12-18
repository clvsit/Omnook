import type { Difficulty, Penalty, TaskType } from '@/quest/types/game'

export const DIFFICULTY_REWARDS: Record<
  Difficulty,
  { label: string; xp: number; coins: number; tone: string }
> = {
  easy: { label: '轻松', xp: 10, coins: 5, tone: 'mint' },
  medium: { label: '普通', xp: 20, coins: 10, tone: 'gold' },
  hard: { label: '困难', xp: 35, coins: 18, tone: 'coral' },
}

export const TASK_TYPE_META: Record<TaskType, { label: string; description: string }> = {
  daily: { label: '每日任务', description: '在计划日出现，每天完成一次' },
  todo: { label: '一次任务', description: '完成后进入冒险记录' },
  habit: { label: '习惯训练', description: '按每日目标次数反复打卡' },
}

export const PENALTY_PRESETS: Penalty[] = [
  {
    id: 'penalty-dress',
    title: '穿一次女装搭配',
    description: '自愿选择合适、私密或安全的场合，完成一次女装搭配体验。',
    icon: '👗',
    enabled: true,
  },
  {
    id: 'penalty-dance',
    title: '看一支跳舞视频',
    description: '认真看完一支舞蹈视频，换一种节奏重新开始。',
    icon: '💃',
    enabled: true,
  },
  {
    id: 'penalty-fitness',
    title: '健身 20 分钟',
    description: '完成一组适合当前身体状态的训练，避免受伤。',
    icon: '🏋️',
    enabled: true,
  },
  {
    id: 'penalty-study',
    title: '学习 30 分钟',
    description: '选择一个明确主题，进行三十分钟无干扰学习。',
    icon: '📖',
    enabled: true,
  },
]

export const levelProgress = (totalXp: number) => {
  let level = 1
  let current = totalXp
  let needed = 100

  while (current >= needed) {
    current -= needed
    level += 1
    needed = 100 + (level - 1) * 30
  }

  return { level, current, needed, percentage: Math.round((current / needed) * 100) }
}

export const levelTitle = (level: number) => {
  if (level >= 20) return '冒险大师'
  if (level >= 10) return '远征者'
  if (level >= 5) return '坚定旅者'
  return '见习者'
}
