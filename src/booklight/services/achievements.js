import { apiRequest } from './api'

export const getAchievements = () => apiRequest('/api/v1/achievements')
export const getAchievement = (key) => apiRequest(`/api/v1/achievements/${key}`)
export const markAchievementSeen = (key) => apiRequest(`/api/v1/achievements/${key}/seen`, { method: 'PATCH' })
export const recalculateAchievements = () => apiRequest('/api/v1/achievements/recalculate', { method: 'POST' })
