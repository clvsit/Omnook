import { defaultLinkGroups, newLinkId, normalizeLinkUrl, restoreLinkGroups } from './quickLinks.js'

export function migrateQuickLinks(state, legacyRaw) {
  if (state.quickLinksMigrated) return state
  const groups = legacyRaw == null ? defaultLinkGroups() : restoreLinkGroups(legacyRaw)
  const result = structuredClone(state)
  const now = new Date().toISOString()
  const byUrl = new Map()
  for (const bookmark of result.bookmarks) {
    try { byUrl.set(normalizeLinkUrl(bookmark.url), bookmark) } catch { /* 保留原有收藏 */ }
  }
  for (const group of groups) {
    if (!group.links.length) continue
    const folderId = `quick-links-${group.id}`
    for (const [title, rawUrl, description] of group.links) {
      const url = normalizeLinkUrl(rawUrl)
      const existing = byUrl.get(url)
      if (existing) { existing.favorite = true; continue }
      if (!result.folders.some(folder => folder.id === folderId)) {
        result.folders.push({ id: folderId, name: group.title, parentId: null, createdAt: now })
      }
      const bookmark = { id: newLinkId(), folderId, title, url, description, favorite: true, tag: '无', createdAt: now, updatedAt: now }
      result.bookmarks.push(bookmark)
      byUrl.set(url, bookmark)
    }
  }
  result.quickLinksMigrated = true
  return result
}
