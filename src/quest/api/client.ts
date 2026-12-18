import type {
  ActivityEvent,
  BootstrapResponse,
  DailyReview,
  PenaltyRecord,
  QuestTask,
  Reward,
  TaskDraft,
} from '@/quest/types/game'

const API_BASE = '/api/v1'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly code = 'REQUEST_FAILED',
    readonly status = 0,
  ) {
    super(message)
  }
}

const request = async <T>(path: string, init: RequestInit = {}): Promise<T> => {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(
      body?.error?.message ?? 'QuestDay 后端请求失败。',
      body?.error?.code,
      response.status,
    )
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  bootstrap: () => request<BootstrapResponse>('/bootstrap'),
  createTask: (draft: TaskDraft) =>
    request<QuestTask>('/tasks', { method: 'POST', body: JSON.stringify(draft) }),
  updateTask: (id: string, draft: TaskDraft) =>
    request<QuestTask>(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(draft) }),
  archiveTask: (id: string) => request<QuestTask>(`/tasks/${id}/archive`, { method: 'POST' }),
  checkIn: (id: string) =>
    request<{ event: ActivityEvent }>(`/tasks/${id}/check-ins`, {
      method: 'POST',
      headers: { 'Idempotency-Key': crypto.randomUUID() },
    }),
  undoCheckIn: (taskId: string, eventId: string) =>
    request<ActivityEvent>(`/tasks/${taskId}/check-ins/${eventId}`, { method: 'DELETE' }),
  setFocus: (targetDate: string, taskIds: string[]) =>
    request<QuestTask[]>(`/focus/${targetDate}`, {
      method: 'PUT',
      body: JSON.stringify({ taskIds }),
    }),
  createReward: (payload: Omit<Reward, 'id' | 'archived'>) =>
    request<Reward>('/rewards', { method: 'POST', body: JSON.stringify(payload) }),
  archiveReward: (id: string) =>
    request<Reward>(`/rewards/${id}/archive`, { method: 'POST' }),
  redeemReward: (id: string) =>
    request<ActivityEvent>(`/rewards/${id}/redemptions`, {
      method: 'POST',
      headers: { 'Idempotency-Key': crypto.randomUUID() },
    }),
  updatePenalty: (id: string, enabled: boolean) =>
    request(`/penalties/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled }),
    }),
  evaluatePenalties: () =>
    request<{ created: PenaltyRecord[] }>('/penalties/evaluate', {
      method: 'POST',
      body: JSON.stringify({}),
    }),
  completePenalty: (id: string) =>
    request<PenaltyRecord>(`/penalty-records/${id}/complete`, { method: 'POST' }),
  saveReview: (review: Omit<DailyReview, 'updatedAt'>) => {
    const { date, ...draft } = review
    return request<DailyReview>(`/reviews/${date}`, {
      method: 'PUT',
      body: JSON.stringify(draft),
    })
  },
  updateNickname: (nickname: string) =>
    request('/profile', { method: 'PATCH', body: JSON.stringify({ nickname }) }),
  validateImport: (payload: unknown) =>
    request<{ valid: boolean; schemaVersion: number; tasks: number; events: number }>(
      '/data/import/validate',
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  importState: (payload: unknown) =>
    request('/data/import', { method: 'POST', body: JSON.stringify(payload) }),
  reset: () =>
    request('/data/reset', {
      method: 'POST',
      body: JSON.stringify({ confirmation: '重置 QuestDay' }),
    }),
}
