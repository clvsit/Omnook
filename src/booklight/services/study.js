import { apiRequest } from './api'

export const studyRequest = (path, method = 'GET', data, options = {}) => apiRequest(`/api/v1/study${path}`, { method, ...(data ? { body: JSON.stringify(data) } : {}), ...options })
export const topicRequest = (path, method = 'GET', data, options = {}) => apiRequest(`/api/v1/topics${path}`, { method, ...(data ? { body: JSON.stringify(data) } : {}), ...options })
export function sourceLink(item) {
  return item.chapter_id ? { name: 'reader', params: { id: item.book_id }, query: { chapter: item.chapter_id, paragraph: item.paragraph_id || undefined, quote: (item.quote || item.excerpt || '').slice(0, 240) || undefined } }
    : { name: 'book', params: { id: item.book_id } }
}
