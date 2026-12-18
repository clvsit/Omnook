import { ApiError, mediaFetch, mediaJson } from '../api/client.js'

async function throwIfNotOk(response) {
  if (response.ok) return response
  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }
  const message =
    (data && typeof data.detail === 'string' && data.detail) ||
    (data && typeof data.message === 'string' && data.message) ||
    response.statusText ||
    '请求失败'
  throw new ApiError(message, { status: response.status, body: data })
}

export function getNovelStatus() {
  return mediaJson('/api/novels/status')
}

export function listNovelProjects() {
  return mediaJson('/api/novels/projects')
}

export function createNovelProject(body) {
  return mediaJson('/api/novels/projects', { method: 'POST', body })
}

export function getNovelProject(id) {
  return mediaJson(`/api/novels/projects/${id}`)
}

export function patchNovelProject(id, body) {
  return mediaJson(`/api/novels/projects/${id}`, { method: 'PATCH', body })
}

export function deleteNovelProject(id) {
  return mediaJson(`/api/novels/projects/${id}`, { method: 'DELETE' })
}

export function getNovelBible(id) {
  return mediaJson(`/api/novels/projects/${id}/bible`)
}

export function putNovelBible(id, body) {
  return mediaJson(`/api/novels/projects/${id}/bible`, { method: 'PUT', body })
}

export function generateNovelBible(id) {
  return mediaJson(`/api/novels/projects/${id}/generate/bible`, { method: 'POST' })
}

export function createNovelCharacter(projectId, body) {
  return mediaJson(`/api/novels/projects/${projectId}/characters`, { method: 'POST', body })
}

export function patchNovelCharacter(projectId, characterId, body) {
  return mediaJson(`/api/novels/projects/${projectId}/characters/${characterId}`, { method: 'PATCH', body })
}

export function deleteNovelCharacter(projectId, characterId) {
  return mediaJson(`/api/novels/projects/${projectId}/characters/${characterId}`, { method: 'DELETE' })
}

export function getNovelOutline(id) {
  return mediaJson(`/api/novels/projects/${id}/outline`)
}

export function putNovelOutline(id, body) {
  return mediaJson(`/api/novels/projects/${id}/outline`, { method: 'PUT', body })
}

export function generateNovelOutline(id) {
  return mediaJson(`/api/novels/projects/${id}/generate/outline`, { method: 'POST' })
}

export function listNovelChapters(id) {
  return mediaJson(`/api/novels/projects/${id}/chapters`)
}

export function getNovelChapter(projectId, chapterId) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}`)
}

export function putNovelChapter(projectId, chapterId, body) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}`, { method: 'PUT', body })
}

export function generateNovelChapter(projectId, chapterId, body, { signal } = {}) {
  return mediaFetch(`/api/novels/projects/${projectId}/chapters/${chapterId}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
  }).then(throwIfNotOk)
}

export function cancelNovelChapter(projectId, chapterId) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}/cancel`, { method: 'POST' })
}

export function restoreNovelChapter(projectId, chapterId) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}/restore-previous`, { method: 'POST' })
}

export function acceptNovelChapter(projectId, chapterId) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}/accept`, { method: 'POST' })
}

export function summarizeNovelChapter(projectId, chapterId) {
  return mediaJson(`/api/novels/projects/${projectId}/chapters/${chapterId}/summarize`, { method: 'POST' })
}

export function listNovelJobs(projectId, limit = 20) {
  return mediaJson(`/api/novels/projects/${projectId}/jobs?limit=${limit}`)
}

export function deleteNovelJobs(projectId) {
  return mediaJson(`/api/novels/projects/${projectId}/jobs`, { method: 'DELETE' })
}

export function novelExportMdUrl(projectId) {
  return `/api/novels/projects/${projectId}/export.md`
}

export function novelExportZipUrl(projectId) {
  return `/api/novels/projects/${projectId}/export.zip`
}

export function listStylePrompts() {
  return mediaJson('/api/prompts')
}
