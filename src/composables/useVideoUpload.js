import { ApiError, mediaUrl } from '../api/client.js'
import { alertDialog, confirmDialog } from './appDialog.js'

export const VIDEO_UPLOAD_EXTENSIONS = ['.mp4', '.mov', '.avi', '.wmv', '.flv', '.mkv', '.webm']
export const VIDEO_UPLOAD_MAX_BYTES = 8 * 1024 * 1024 * 1024
export const VIDEO_UPLOAD_LIMIT = 10

const extensionSet = new Set(VIDEO_UPLOAD_EXTENSIONS)

export function videoExtension(name) {
  const text = String(name || '')
  const dot = text.lastIndexOf('.')
  return dot >= 0 ? text.slice(dot).toLowerCase() : ''
}

export function classifyLocalFile(file) {
  if (!file || file.size === 0) return '文件是空的'
  if (file.size > VIDEO_UPLOAD_MAX_BYTES) return '文件过大，上限 8192MB'
  if (!extensionSet.has(videoExtension(file.name))) return '不支持的文件类型'
  return ''
}

const TAG_KEYWORDS = ['竖屏', '横屏', '生日', '感谢', '投稿', '周年', '4K', 'HD']

export function suggestVideoDetails(fileName) {
  const name = String(fileName || '').replace(/\.[^/.]+$/, '')
  let author = ''
  const leading = name.match(/^【(.+?)】/)
  if (leading) author = leading[1]
  else {
    const found = [...name.matchAll(/【(.+?)】/g)].find((match) => !TAG_KEYWORDS.some((word) => match[1].includes(word)))
    if (found) author = found[1]
    else {
      const positions = ['-', '~'].map((mark) => name.indexOf(mark)).filter((index) => index >= 0)
      if (positions.length) author = name.slice(0, Math.min(...positions)).trim()
    }
  }
  let title = name.replace(/^【.+?】\s*/, '')
  if (author && title.startsWith(author)) {
    title = title.slice(author.length)
    if (title.startsWith('-') || title.startsWith('~')) title = title.slice(1)
  }
  return { title: (title.trim() || name), author }
}

export function uploadVideoFile(file, { onProgress, signal, xhrFactory, fields } = {}) {
  const Factory = xhrFactory || XMLHttpRequest
  const form = new FormData()
  form.append('file', file)
  for (const key of ['title', 'author', 'dance', 'cast']) {
    const value = String(fields?.[key] || '').trim()
    if (value) form.append(key, value)
  }
  return new Promise((resolve, reject) => {
    const xhr = new Factory()
    xhr.open('POST', mediaUrl('/api/video/upload'))
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) onProgress?.(event.loaded / event.total)
    }
    xhr.onload = () => {
      let data = null
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        data = xhr.responseText
      }
      if (xhr.status === 200 && data && data.success) {
        resolve(data)
        return
      }
      const detail = data && typeof data === 'object' && typeof data.detail === 'string'
        ? data.detail
        : '上传失败'
      reject(new ApiError(detail, { status: xhr.status, body: data }))
    }
    xhr.onerror = () => reject(new ApiError('无法连接本地媒体服务', { status: 0 }))
    xhr.onabort = () => reject(new ApiError('上传已取消', { status: 0 }))
    signal?.addEventListener('abort', () => xhr.abort(), { once: true })
    xhr.send(form)
  })
}

async function defaultConfirm(clashes) {
  const preview = clashes.slice(0, 5).map((file) => file.name).join('、')
  return confirmDialog({
    title: '已有同名视频',
    message: `这些文件不会覆盖原视频，会另存为新文件：${preview}${clashes.length > 5 ? '…' : ''}`,
    confirmText: '继续上传',
    cancelText: '取消',
  })
}

async function defaultNotify(title, message) {
  await alertDialog({ title, message })
}

function uploadEntry(item, sharedFields) {
  if (item && typeof item === 'object' && Object.prototype.hasOwnProperty.call(item, 'file')) {
    return { file: item.file, fields: item.fields }
  }
  return { file: item, fields: sharedFields }
}

export async function submitVideoFiles(files, options = {}) {
  const upload = options.upload || uploadVideoFile
  const notify = options.notify || defaultNotify
  const confirmSameName = options.confirmSameName || defaultConfirm
  const entries = [...files].map((item) => uploadEntry(item, options.fields))
  const skipped = entries.slice(VIDEO_UPLOAD_LIMIT).map((entry) => ({
    name: entry.file?.name,
    reason: '一次最多上传 10 个视频',
  }))
  const ready = []
  for (const entry of entries.slice(0, VIDEO_UPLOAD_LIMIT)) {
    const reason = classifyLocalFile(entry.file)
    if (reason) skipped.push({ name: entry.file?.name, reason })
    else ready.push(entry)
  }
  for (const item of skipped) options.onUpdate?.({ name: item.name, phase: 'error', error: item.reason, percent: 0 })
  if (!ready.length) {
    if (skipped.length) await notify('上传失败', skipped.map((item) => `${item.name}：${item.reason}`).join('\n'))
    return { successes: [], skipped, failures: [], cancelled: false }
  }
  const existing = options.existingNames || new Set()
  const clashes = ready.filter((entry) => existing.has(String(entry.file.name).toLowerCase())).map((entry) => entry.file)
  if (clashes.length) {
    const accepted = await confirmSameName(clashes)
    if (!accepted) return { successes: [], skipped, failures: [], cancelled: true }
  }
  const successes = []
  const failures = []
  for (const entry of ready) {
    const file = entry.file
    options.onUpdate?.({ name: file.name, phase: 'uploading', percent: 0 })
    try {
      const data = await upload(file, {
        onProgress: (ratio) => options.onUpdate?.({
          name: file.name,
          phase: ratio >= 1 ? 'probing' : 'uploading',
          percent: ratio,
        }),
        signal: options.signal,
        fields: entry.fields,
      })
      const warnings = Array.isArray(data.warnings) ? data.warnings : []
      const result = {
        sourceName: file.name,
        video: data.video,
        warnings,
        renamed: data.renamed || null,
        autoPlay: warnings.length === 0,
      }
      successes.push(result)
      options.onSaved?.(result)
      options.onUpdate?.({
        name: file.name,
        phase: 'done',
        percent: 1,
        video: data.video,
        warnings,
        renamed: data.renamed || null,
      })
    } catch (error) {
      const message = error?.message || '上传失败'
      failures.push({ name: file.name, reason: message })
      options.onUpdate?.({ name: file.name, phase: 'error', error: message, percent: 0 })
      if (error?.status === 500 && message.includes('请扫描媒体目录')) await options.onCatalogStale?.()
    }
  }
  const renamed = successes.map((item) => item.renamed).filter(Boolean)
  if (renamed.length) {
    await notify('文件已另存', renamed.map((item) => `${item.from} → ${item.to}`).join('\n'))
  }
  const notes = [...skipped, ...failures]
  if (notes.length) await notify('上传失败', notes.map((item) => `${item.name}：${item.reason}`).join('\n'))
  return { successes, skipped, failures, cancelled: false }
}
