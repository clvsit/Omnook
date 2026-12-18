import { apiRequest } from './api'

const params = (values) => {
  const search = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, value)
  })
  return search.toString()
}

export const createHighlight = (data) => apiRequest('/api/v1/notes/highlights', {
  method: 'POST',
  body: JSON.stringify(data),
})
export const updateHighlight = (id, data) => apiRequest(`/api/v1/notes/highlights/${id}`, {
  method: 'PATCH',
  body: JSON.stringify(data),
})
export const deleteHighlight = (id) => apiRequest(`/api/v1/notes/highlights/${id}`, { method: 'DELETE' })
export const getBookNotes = (bookId, filters = {}) => apiRequest(`/api/v1/notes/books/${bookId}?${params(filters)}`)
export const getChapterNote = (bookId, chapterId) => (
  apiRequest(`/api/v1/notes/books/${bookId}/chapters/${chapterId}`)
)
export const saveChapterNote = (bookId, chapterId, content) => apiRequest(
  `/api/v1/notes/books/${bookId}/chapters/${chapterId}`,
  { method: 'PUT', body: JSON.stringify({ content }) },
)
export const createNote = (data) => apiRequest('/api/v1/notes', { method: 'POST', body: JSON.stringify(data) })
export const updateNote = (id, data) => apiRequest(`/api/v1/notes/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const deleteNote = (id) => apiRequest(`/api/v1/notes/${id}`, { method: 'DELETE' })
export const recordNoteReturn = (id) => apiRequest(`/api/v1/notes/${id}/return-events`, {
  method: 'POST',
})
export const exportBookNotes = (bookId, exportId) => apiRequest(`/api/v1/notes/books/${bookId}/exports`, {
  method: 'POST',
  body: JSON.stringify({ export_id: exportId }),
  responseType: 'blob',
})
