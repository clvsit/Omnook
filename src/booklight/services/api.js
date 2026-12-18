import { reportError } from './monitoring'

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'network_error', requestId = null, details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.details = details
  }
}

export async function apiRequest(path, options = {}) {
  const controller = new AbortController()
  const externalSignal = options.signal
  const cancelFromCaller = () => controller.abort()
  if (externalSignal?.aborted) controller.abort()
  else externalSignal?.addEventListener('abort', cancelFromCaller, { once: true })
  const timeout = setTimeout(() => controller.abort(), options.timeout ?? 12000)
  const requestId = crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`
  try {
    const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData
    const { responseType, timeout: _timeout, ...requestOptions } = options
    const response = await fetch(path, {
      ...requestOptions,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        'X-Request-ID': requestId,
        ...(options.body && !isFormData ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers,
      },
    })
    const payload = response.status === 204
      ? null
      : response.ok && responseType === 'blob'
        ? await response.blob()
        : await response.json().catch(() => null)
    if (!response.ok) {
      throw new ApiError(payload?.error?.message || (typeof payload?.detail === 'string' ? payload.detail : null) || `请求失败（${response.status}）`, {
        status: response.status,
        code: payload?.error?.code || 'http_error',
        requestId: payload?.request_id || response.headers.get('X-Request-ID'),
        details: payload?.error?.details,
      })
    }
    if (responseType === 'blob') {
      return {
        blob: payload,
        contentDisposition: response.headers.get('Content-Disposition') || '',
      }
    }
    return payload
  } catch (error) {
    const normalized = error instanceof ApiError
      ? error
      : new ApiError(error?.name === 'AbortError'
        ? (externalSignal?.aborted ? '已停止本次回答' : '请求超时，请稍后重试')
        : '无法连接到本地服务', {
          code: error?.name === 'AbortError' ? 'timeout' : 'network_error',
          requestId,
        })
    if (!(error?.name === 'AbortError' && externalSignal?.aborted)) {
      reportError(normalized, { path, method: options.method || 'GET', requestId })
    }
    throw normalized
  } finally {
    clearTimeout(timeout)
    externalSignal?.removeEventListener('abort', cancelFromCaller)
  }
}
