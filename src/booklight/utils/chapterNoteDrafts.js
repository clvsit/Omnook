import { reactive } from 'vue'

export function createChapterNoteDrafts({ loadNote, saveNote, storage = () => localStorage, delay = 700 }) {
  const chapters = new Map()

  function release(note) {
    const { state } = note
    if (!note.users && !state.loading && !state.saving && (!state.dirty || !state.storageError)) {
      chapters.delete(note.key)
    }
  }

  function storeDraft(note) {
    try {
      storage().setItem(note.key, note.state.content)
      note.storedContent = note.state.content
      note.state.storageError = false
    } catch {
      note.state.storageError = true
    }
  }

  function clearDraft(note) {
    const { state } = note
    state.dirty = false
    state.restored = false
    state.saveError = ''
    try {
      const local = storage()
      if (note.storedContent !== null && local.getItem(note.key) === note.storedContent) {
        local.removeItem(note.key)
      }
      note.storedContent = null
      state.storageError = false
    } catch {
      state.storageError = true
    }
  }

  async function load(note) {
    const { state } = note
    if (state.loading) return
    state.loading = true
    state.loadError = ''
    try {
      const result = await loadNote(note.bookId, note.chapterId)
      note.savedContent = result.content || ''
      state.synced = Boolean(result.updated_at)
      if (!state.dirty) state.content = note.savedContent
      else if (state.content === note.savedContent) clearDraft(note)
    } catch (cause) {
      state.loadError = cause?.message || '请稍后重试'
    } finally {
      state.loading = false
      release(note)
    }
  }

  function schedule(note) {
    clearTimeout(note.timer)
    if (!note.state.restored && !note.state.saveError) {
      note.timer = setTimeout(() => save(note), delay)
    }
  }

  async function save(note) {
    const { state } = note
    clearTimeout(note.timer)
    if (state.loading || state.loadError || state.saving || !state.dirty) return
    const snapshot = state.content
    state.saving = true
    state.saveError = ''
    state.restored = false
    try {
      const result = await saveNote(note.bookId, note.chapterId, snapshot)
      note.savedContent = result.content || ''
      state.synced = true
      if (state.content === snapshot || state.content === note.savedContent) {
        state.content = note.savedContent
        clearDraft(note)
      }
    } catch (cause) {
      state.saveError = cause?.message || '请稍后重试'
    } finally {
      state.saving = false
      if (state.dirty && !state.saveError) {
        if (note.users) schedule(note)
        else void save(note)
      }
      release(note)
    }
  }

  function edit(note, content) {
    const { state } = note
    if (state.loading || state.loadError || content === state.content) return
    state.content = content
    if (!state.saving && !state.saveError && content === note.savedContent) {
      clearTimeout(note.timer)
      clearDraft(note)
    } else {
      state.dirty = true
      storeDraft(note)
      schedule(note)
    }
  }

  function open(bookId, chapterId) {
    const key = `booklight:chapter-note-draft:${encodeURIComponent(bookId)}:${encodeURIComponent(chapterId)}`
    let note = chapters.get(key)
    if (!note) {
      const state = reactive({
        content: '', dirty: false, restored: false, synced: false,
        loading: false, saving: false, loadError: '', saveError: '', storageError: false,
      })
      note = { key, bookId, chapterId, state, users: 1, savedContent: '', storedContent: null, timer: null }
      chapters.set(key, note)
      try {
        note.storedContent = storage().getItem(key)
        if (note.storedContent !== null) {
          state.content = note.storedContent
          state.dirty = true
          state.restored = true
        }
      } catch {
        state.storageError = true
      }
      void load(note)
    } else {
      note.users++
    }
    return note
  }

  function close(note) {
    if (--note.users) return
    clearTimeout(note.timer)
    if (!note.state.restored && !note.state.saveError) void save(note)
    release(note)
  }

  return { open, close, edit, load, save }
}
