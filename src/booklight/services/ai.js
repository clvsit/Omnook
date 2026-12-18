import { apiRequest } from './api'

export const getAiStatus = () => apiRequest('/api/v1/ai/status', { timeout: 20000 })

export const getBookConversation = (bookId, chapterId) => {
  const query = chapterId ? `?chapter_id=${encodeURIComponent(chapterId)}` : ''
  return apiRequest(`/api/v1/ai/books/${bookId}/conversation${query}`)
}

export const askBook = (bookId, payload, signal) => apiRequest(`/api/v1/ai/books/${bookId}/ask`, {
  method: 'POST',
  body: JSON.stringify(payload),
  signal,
  timeout: 135000,
})

export const clearBookConversation = (bookId, chapterId) => {
  const query = chapterId ? `?chapter_id=${encodeURIComponent(chapterId)}` : ''
  return apiRequest(`/api/v1/ai/books/${bookId}/conversation${query}`, {
    method: 'DELETE',
  })
}
