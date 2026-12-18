import { apiRequest } from './api'

export const getReaderManifest = (bookId) => apiRequest(`/api/v1/reading/${bookId}`)
export const getReadingState = (bookId) => apiRequest(`/api/v1/reading/${bookId}/state`, { cache: 'no-store' })
export const getChapterContent = (bookId, chapterId) => apiRequest(`/api/v1/reading/${bookId}/chapters/${chapterId}`)
export const searchBookContent = (bookId, query, signal) => apiRequest(
  `/api/v1/reading/${bookId}/search?query=${encodeURIComponent(query)}`, { signal },
)
export const saveReadingState = (bookId, state) => apiRequest(`/api/v1/reading/${bookId}/state`, {
  method: 'PUT',
  keepalive: true,
  body: JSON.stringify(state),
})
