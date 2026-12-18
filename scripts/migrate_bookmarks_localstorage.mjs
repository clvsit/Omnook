/** Export BookmarkManager localStorage through an isolated Chrome DevTools target. */

import { copyFile, mkdir, writeFile } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import path from 'node:path'
import process from 'node:process'

const projectRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/(?:([A-Za-z]:))/, '$1')), '..')

function option(name, fallback = '') {
  const index = process.argv.indexOf(name)
  return index >= 0 ? process.argv[index + 1] : fallback
}

function timestamp() {
  return new Date().toISOString().replace(/[:.]/g, '-').replace('T', '_').replace('Z', '')
}

async function evaluate(webSocketUrl, expression) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(webSocketUrl)
    const requestId = 1
    const timer = setTimeout(() => {
      socket.close()
      reject(new Error('读取 localStorage 超时'))
    }, 15_000)

    socket.addEventListener('open', () => {
      socket.send(JSON.stringify({
        id: requestId,
        method: 'Runtime.evaluate',
        params: { expression, returnByValue: true, awaitPromise: true },
      }))
    })
    socket.addEventListener('message', (event) => {
      const message = JSON.parse(String(event.data))
      if (message.id !== requestId) return
      clearTimeout(timer)
      socket.close()
      if (message.error) reject(new Error(message.error.message || 'CDP 执行失败'))
      else if (message.result?.exceptionDetails) reject(new Error('页面读取 localStorage 失败'))
      else resolve(message.result?.result?.value)
    })
    socket.addEventListener('error', () => {
      clearTimeout(timer)
      reject(new Error('无法连接 Chrome DevTools'))
    })
  })
}

function parseArray(raw, key) {
  if (raw == null) return []
  const value = JSON.parse(raw)
  if (!Array.isArray(value)) throw new Error(`${key} 不是数组`)
  return value
}

async function main() {
  const port = option('--port', '19224')
  const origin = option('--origin', 'http://localhost:5174')
  const output = path.resolve(option('--output', path.join(projectRoot, 'data', 'bookmarks.json')))
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((response) => response.json())
  const target = targets.find((item) => item.type === 'page' && item.url?.startsWith(origin))
  if (!target?.webSocketDebuggerUrl) throw new Error(`没有找到 ${origin} 的页面目标`)

  const expression = `JSON.stringify({
    origin: location.origin,
    folders: localStorage.getItem('bm-folders'),
    bookmarks: localStorage.getItem('bm-bookmarks'),
    tags: localStorage.getItem('bm-tags'),
    lastView: localStorage.getItem('bm-last-view')
  })`
  const serialized = await evaluate(target.webSocketDebuggerUrl, expression)
  const raw = JSON.parse(serialized)
  const folders = parseArray(raw.folders, 'bm-folders')
  const bookmarks = parseArray(raw.bookmarks, 'bm-bookmarks')
  const tags = parseArray(raw.tags, 'bm-tags')
  const invalidBookmarks = bookmarks.filter((item) => !item || !item.id || !item.url)
  if (invalidBookmarks.length) throw new Error(`发现 ${invalidBookmarks.length} 条缺少 ID 或 URL 的书签`)

  const migratedAt = new Date().toISOString()
  const result = {
    version: 1,
    migratedAt,
    updatedAt: migratedAt,
    source: { type: 'chrome-localStorage', origin: raw.origin || origin },
    folders,
    bookmarks,
    tags,
    lastView: raw.lastView || '__all__',
  }

  const backupDir = path.join(projectRoot, 'data', 'migration-bookmarks')
  await mkdir(backupDir, { recursive: true })
  const rawBackup = path.join(backupDir, `bookmarks-localstorage-raw-${timestamp()}.json`)
  await writeFile(rawBackup, JSON.stringify(raw, null, 2), 'utf8')
  if (existsSync(output)) await copyFile(output, `${output}.${timestamp()}.bak`)
  await mkdir(path.dirname(output), { recursive: true })
  await writeFile(output, `${JSON.stringify(result, null, 2)}\n`, 'utf8')

  console.log(JSON.stringify({
    origin: result.source.origin,
    folders: folders.length,
    bookmarks: bookmarks.length,
    tags: tags.length,
    output,
    rawBackup,
  }, null, 2))
}

main().catch((error) => {
  console.error(`迁移失败：${error.message}`)
  process.exitCode = 1
})
