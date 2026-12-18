// Promise dialogs for any module. Mount AppDialog once, then call these functions.

let sequence = 0
let current = null
const queue = []
const listeners = new Set()

function notify() {
  for (const listener of listeners) listener(current)
}

function show(request) {
  current = request
  notify()
}

export function subscribeAppDialog(listener) {
  listeners.add(listener)
  listener(current)
  return () => listeners.delete(listener)
}

export function settleAppDialog(id, result) {
  if (!current || current.id !== id) return false
  const resolve = current.resolve
  current = queue.shift() || null
  notify()
  resolve(result)
  return true
}

export function promptValueError(request) {
  const value = String(request.value ?? '').trim()
  if (!value) return '请填写内容'
  if (request.maxLength > 0 && value.length > request.maxLength) return `最多 ${request.maxLength} 个字符`
  return ''
}

function openAppDialog(options) {
  const mode = options.mode || 'confirm'
  const request = {
    id: ++sequence,
    mode,
    title: options.title || (mode === 'alert' ? '提示' : '请确认'),
    message: options.message || '',
    confirmText: options.confirmText || (mode === 'alert' ? '知道了' : '确定'),
    cancelText: options.cancelText || '取消',
    tone: options.tone === 'danger' ? 'danger' : 'default',
    inputLabel: options.inputLabel || '',
    placeholder: options.placeholder || '',
    value: options.defaultValue || '',
    maxLength: Number.isFinite(options.maxLength) ? options.maxLength : 0,
    error: ''
  }
  return new Promise((resolve) => {
    request.resolve = resolve
    if (current) queue.push(request)
    else show(request)
  })
}

export function confirmDialog(options = {}) {
  return openAppDialog({ ...options, mode: 'confirm' }).then((result) => result.confirmed)
}

export function promptDialog(options = {}) {
  return openAppDialog({ ...options, mode: 'prompt' }).then((result) => (result.confirmed ? result.value : null))
}

export function alertDialog(options = {}) {
  return openAppDialog({ ...options, mode: 'alert' }).then(() => undefined)
}

export function resetAppDialogState() {
  const pending = [current, ...queue].filter(Boolean)
  current = null
  queue.length = 0
  notify()
  for (const request of pending) request.resolve({ confirmed: false, value: '' })
}
