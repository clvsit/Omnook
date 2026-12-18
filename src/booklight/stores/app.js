import { defineStore } from 'pinia'

const saved = (key, fallback) => localStorage.getItem(key) || fallback

export const useAppStore = defineStore('app', {
  state: () => ({
    user: { id: 'local', name: '本地读者', mode: 'local' },
    theme: saved('booklight-theme', 'booklight'),
    libraryLayout: saved('booklight-library-layout', 'grid'),
  }),
  actions: {
    applyTheme() {
      document.documentElement.setAttribute('data-theme', this.theme)
    },
    toggleTheme({ applyToDocument = true } = {}) {
      this.theme = this.theme === 'booklight' ? 'booknight' : 'booklight'
      localStorage.setItem('booklight-theme', this.theme)
      if (applyToDocument) this.applyTheme()
    },
    setLibraryLayout(layout) {
      this.libraryLayout = layout
      localStorage.setItem('booklight-library-layout', layout)
    },
  },
})
