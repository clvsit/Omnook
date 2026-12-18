import test from 'node:test'
import assert from 'node:assert/strict'
import { migrateQuickLinks } from '../../src/utils/linkMigration.js'
import { defaultLinkGroups } from '../../src/utils/quickLinks.js'

const empty = () => ({ folders: [], bookmarks: [], tags: [], lastView: '__all__' })
test('imports defaults once and does not restore subsequently deleted links', () => {
  const state = migrateQuickLinks(empty(), null)
  assert.equal(state.bookmarks.length, 36)
  assert.ok(state.bookmarks.every(link => link.favorite))
  state.bookmarks = []
  assert.equal(migrateQuickLinks(state, null).bookmarks.length, 0)
})
test('merges duplicate URLs without overwriting existing metadata or mutating source', () => {
  const source = empty()
  const existing = { id: 'old', url: 'https://example.com', title: '原名称', folderId: 'mine', tag: '研究', hasImage: true, description: '我的说明', favorite: false }
  source.bookmarks.push(existing)
  source.folders.push({ id: 'mine', name: '原目录' })
  source.tags.push({ id: 'tag', name: '研究' })
  const groups = defaultLinkGroups().map(group => ({ ...group, links: [] }))
  groups[0].links.push(['新名称', 'https://example.com/', '新说明'])
  const result = migrateQuickLinks(source, JSON.stringify({ version: 1, groups }))
  assert.equal(result.bookmarks.length, 1)
  assert.deepEqual(result.bookmarks[0], { ...existing, favorite: true })
  assert.deepEqual(result.folders, source.folders)
  assert.deepEqual(result.tags, source.tags)
  assert.equal(existing.favorite, false)
})
test('uses edited legacy entries and respects empty/deleted categories', () => {
  const groups = defaultLinkGroups().map(group => ({ ...group, links: [] }))
  groups[2].links.push(['自定义链接', 'https://example.org/', '自定义描述'])
  const result = migrateQuickLinks(empty(), JSON.stringify({ version: 1, groups }))
  assert.equal(result.bookmarks.length, 1)
  assert.equal(result.bookmarks[0].title, '自定义链接')
  assert.equal(result.bookmarks[0].folderId, 'quick-links-research')
  assert.equal(result.folders.length, 1)
})
test('corrupt legacy data aborts rather than importing defaults', () => {
  assert.throws(() => migrateQuickLinks(empty(), '{'))
  assert.throws(() => migrateQuickLinks(empty(), JSON.stringify({ version: 1, groups: [] })))
})
