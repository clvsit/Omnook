const STORAGE_KEY = 'booklight-error-log'
const LIMIT = 30

export function reportError(error, context = {}) {
  const entry = {
    type: 'error',
    message: error?.message || String(error),
    name: error?.name || 'Error',
    context,
    timestamp: new Date().toISOString(),
  }
  try {
    const current = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...current, entry].slice(-LIMIT)))
  } catch {
    /* ignore quota */
  }
}

export function reportEvent(name, context = {}) {
  const entry = { type: 'behavior', name, context, timestamp: new Date().toISOString() }
  try {
    const current = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...current, entry].slice(-LIMIT)))
  } catch {
    /* ignore quota */
  }
}

export function installGlobalErrorMonitoring() {
  if (typeof window === 'undefined' || window.__booklightMonitoringInstalled) return
  window.__booklightMonitoringInstalled = true
  window.addEventListener('error', (event) => reportError(event.error || event.message, { source: 'window' }))
  window.addEventListener('unhandledrejection', (event) => reportError(event.reason, { source: 'promise' }))
}
