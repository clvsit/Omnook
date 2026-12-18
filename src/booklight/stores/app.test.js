import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAppStore } from './app'

describe('app store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('provides a local user and persists preferences', () => {
    const store = useAppStore()
    expect(store.user).toEqual({ id: 'local', name: '本地读者', mode: 'local' })

    store.toggleTheme()
    store.setLibraryLayout('list')

    expect(document.documentElement.dataset.theme).toBe('booknight')
    expect(localStorage.getItem('booklight-theme')).toBe('booknight')
    expect(localStorage.getItem('booklight-library-layout')).toBe('list')
  })
})
