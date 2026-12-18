import { apiRequest } from './api'
import { reportError } from './monitoring'

const params = (values) => {
  const search = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, value)
  })
  return search.toString()
}

export const getBooks = (filters = {}) => apiRequest(`/api/v1/books?${params(filters)}`)
export const getRecentBooks = () => apiRequest('/api/v1/books/recent')
export const getReadingRevision = () => apiRequest('/api/v1/books/reading-revision', { cache: 'no-store' })
export const getBook = (id) => apiRequest(`/api/v1/books/${id}`)
export const getChapters = (id) => apiRequest(`/api/v1/books/${id}/chapters`)
export const getReadingStats = (id, days = 14) => apiRequest(`/api/v1/books/${id}/reading-stats?days=${days}`)
export const updateBook = (id, data) => apiRequest(`/api/v1/books/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const uploadCover = (id, file) => {
  const form = new FormData()
  form.append('file', file)
  return apiRequest(`/api/v1/books/${id}/cover`, { method: 'PUT', body: form, timeout: 30000 })
}
export const getChapterStructure = (bookId, chapterId) => apiRequest(`/api/v1/books/${bookId}/chapters/${chapterId}/structure`)
export const updateChapter = (bookId, chapterId, data) => apiRequest(`/api/v1/books/${bookId}/chapters/${chapterId}`, { method: 'PATCH', body: JSON.stringify(data) })
export const reorderChapters = (bookId, chapterIds) => apiRequest(`/api/v1/books/${bookId}/chapters/reorder`, { method: 'PUT', body: JSON.stringify({ chapter_ids: chapterIds }) })
export const splitChapter = (bookId, chapterId, data) => apiRequest(`/api/v1/books/${bookId}/chapters/${chapterId}/split`, { method: 'POST', body: JSON.stringify(data) })
export const mergeChapterWithPrevious = (bookId, chapterId) => apiRequest(`/api/v1/books/${bookId}/chapters/${chapterId}/merge-previous`, { method: 'POST' })
export const generateBookSummary = (bookId) => apiRequest(`/api/v1/books/${bookId}/summary/generate`, { method: 'POST', timeout: 30000 })
export const deleteBook = (id) => apiRequest(`/api/v1/books/${id}`, { method: 'DELETE' })
export const reprocessBook = (id) => apiRequest(`/api/v1/books/${id}/reprocess`, { method: 'POST', timeout: 120000 })
export const reprocessBooks = (bookIds) => apiRequest('/api/v1/books/reprocess', {
  method: 'POST',
  body: JSON.stringify(bookIds ? { book_ids: bookIds } : {}),
  timeout: 600000,
})
export const batchBooks = (data) => apiRequest('/api/v1/books/batch', { method: 'POST', body: JSON.stringify(data) })
export const getImportStatus = (bookId) => apiRequest(`/api/v1/books/${bookId}/import-status`)
export const previewImport = (data) => apiRequest('/api/v1/books/imports/preview', { method: 'POST', body: JSON.stringify(data), timeout: 90000 })
export const commitImport = (data) => apiRequest('/api/v1/books/imports/commit', { method: 'POST', body: JSON.stringify(data), timeout: 120000 })
export const getShelves = () => apiRequest('/api/v1/shelves')
export const createShelf = (data) => apiRequest('/api/v1/shelves', { method: 'POST', body: JSON.stringify(data) })
export const updateShelf = (id, data) => apiRequest(`/api/v1/shelves/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const deleteShelf = (id) => apiRequest(`/api/v1/shelves/${id}`, { method: 'DELETE' })

export function uploadBook(file, { onProgress, onTransferred } = {}) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    const requestId = crypto.randomUUID?.() || `${Date.now()}`
    request.open('POST', '/api/v1/books/upload')
    request.timeout = 120000
    request.setRequestHeader('Accept', 'application/json')
    request.setRequestHeader('X-Request-ID', requestId)
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.min(99, Math.round((event.loaded / event.total) * 100)))
    }
    request.upload.onload = () => onTransferred?.()
    request.onload = () => {
      try {
        const payload = JSON.parse(request.responseText || '{}')
        if (request.status >= 200 && request.status < 300) resolve(payload)
        else reject(new Error(payload?.error?.message || `上传失败（${request.status}）`))
      } catch (error) {
        reportError(error, { path: '/api/v1/books/upload', method: 'POST', requestId })
        reject(error)
      }
    }
    request.onerror = () => reject(new Error('无法连接到本地服务'))
    request.ontimeout = () => reject(new Error('上传等待超时，请确认书架中是否已有这本书后再试'))
    request.onabort = () => reject(new Error('已取消上传'))
    const form = new FormData()
    form.append('file', file)
    request.send(form)
  })
}
