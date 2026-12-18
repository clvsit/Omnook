/** Shared API base URLs and fetch helpers for the local media / TTS services. */

// Empty string uses same-origin Vite proxy (/api → 8765) during local dev.
export const MEDIA_API_BASE = import.meta.env?.VITE_MEDIA_API_BASE_URL ?? ''
export const TTS_API_BASE = import.meta.env?.VITE_TTS_API_BASE_URL || 'http://localhost:5000'

export class ApiError extends Error {
  constructor(message, { status = 0, body = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

function joinBase(base, path = '') {
  if (!path) return base || '/'
  if (/^https?:\/\//i.test(path)) return path
  if (!base) return path.startsWith('/') ? path : `/${path}`
  return `${base}${path.startsWith('/') ? path : `/${path}`}`
}

/** Build an absolute URL against the media API (8765). */
export function mediaUrl(path = '') {
  return joinBase(MEDIA_API_BASE, path)
}

/** Build an absolute URL against the TTS API (5000). */
export function ttsUrl(path = '') {
  return joinBase(TTS_API_BASE, path)
}

function buildHeaders(body, headers = {}) {
  const next = { ...headers }
  if (body != null && !(body instanceof FormData) && !next['Content-Type'] && !next['content-type']) {
    next['Content-Type'] = 'application/json'
  }
  return next
}

async function parseBody(response) {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

function errorMessage(data, fallback) {
  if (data == null) return fallback
  if (typeof data === 'string') return data
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) {
    return data.detail.map((item) => item.msg || JSON.stringify(item)).join('; ')
  }
  if (typeof data.message === 'string') return data.message
  return fallback
}

async function requestJson(url, options = {}) {
  const { headers, body, ...rest } = options
  const response = await fetch(url, {
    ...rest,
    headers: buildHeaders(body, headers),
    body: body != null && typeof body === 'object' && !(body instanceof FormData)
      ? JSON.stringify(body)
      : body,
  })
  const data = await parseBody(response)
  if (!response.ok) {
    throw new ApiError(errorMessage(data, response.statusText || '请求失败'), {
      status: response.status,
      body: data,
    })
  }
  return data
}

/** JSON request against the media API. `body` objects are serialized automatically. */
export function mediaJson(path, options = {}) {
  return requestJson(mediaUrl(path), options)
}

/** JSON request against the TTS API. */
export function ttsJson(path, options = {}) {
  return requestJson(ttsUrl(path), options)
}

/** Raw fetch against the media API (streaming, FormData, etc.). */
export function mediaFetch(path, options = {}) {
  return fetch(mediaUrl(path), options)
}

/** Raw fetch against the TTS API. */
export function ttsFetch(path, options = {}) {
  return fetch(ttsUrl(path), options)
}
