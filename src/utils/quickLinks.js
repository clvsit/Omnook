import { quickLinkCategories } from '../data/quickLinks.js'

export const QUICK_LINKS_KEY = 'trave-map:quick-links:v1'
// LAN clients over plain HTTP may not expose randomUUID.
export function newLinkId() {
  return crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, '0')).join('')
}
export function normalizeLinkUrl(value) {
  const url = new URL(value.trim())
  if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username || url.password) {
    throw new Error('请输入有效的 HTTP 或 HTTPS 网站地址，不支持含账号密码的地址。')
  }
  return url.href
}
export function defaultLinkGroups() {
  return quickLinkCategories.map(group => ({ ...group, links: group.links.map(link => [...link]) }))
}
export function restoreLinkGroups(raw) {
  const saved = JSON.parse(raw)
  if (!saved || saved.version !== 1 || !Array.isArray(saved.groups)) throw new Error('Invalid saved links')
  const seen = new Set()
  return quickLinkCategories.map(group => {
    const entries = saved.groups.filter(item => item.id === group.id)
    if (entries.length !== 1 || !Array.isArray(entries[0].links)) throw new Error('Invalid category')
    return { ...group, links: entries[0].links.map(link => {
      if (!Array.isArray(link) || link.length !== 3 || link.some(value => typeof value !== 'string') || !link[0].trim()) throw new Error('Invalid link')
      const url = normalizeLinkUrl(link[1])
      if (seen.has(url)) throw new Error('Duplicate link')
      seen.add(url)
      return [link[0].trim(), url, link[2].trim()]
    }) }
  })
}
