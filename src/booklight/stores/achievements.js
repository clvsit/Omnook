import { defineStore } from 'pinia'
import { getAchievements, markAchievementSeen, recalculateAchievements } from '../services/achievements'

export const useAchievementsStore = defineStore('achievements', {
  state: () => ({
    summary: null,
    loading: false,
    error: '',
  }),
  actions: {
    async load({ force = false } = {}) {
      if (this.summary && !force) return this.summary
      this.loading = true
      this.error = ''
      try {
        this.summary = await getAchievements()
        return this.summary
      } catch (cause) {
        this.error = cause.message
        throw cause
      } finally {
        this.loading = false
      }
    },
    async markSeen(key) {
      const summary = await markAchievementSeen(key)
      if (summary?.items) {
        this.summary = summary
        return
      }
      if (!this.summary) return
      this.summary.items = this.summary.items.map((item) => (
        item.key === key ? { ...item, seen_at: new Date().toISOString() } : item
      ))
    },
    async recalculate() {
      this.loading = true
      try {
        this.summary = await recalculateAchievements()
      } finally {
        this.loading = false
      }
    },
  },
})
