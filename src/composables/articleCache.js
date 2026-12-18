export function createArticleCache({ maxEntries = 6, maxBytes = 4 * 1024 * 1024 } = {}) {
  const entries = new Map()
  let bytes = 0
  function get(key) {
    const entry = entries.get(key)
    if (!entry) return null
    entries.delete(key); entries.set(key, entry)
    return entry.value
  }
  function set(key, value) {
    const previous = entries.get(key)
    if (previous) { bytes -= previous.bytes; entries.delete(key) }
    const cost = (value.content.length + value.html.length) * 2
    if (cost > maxBytes || maxEntries < 1) return
    entries.set(key, { value, bytes: cost }); bytes += cost
    while (entries.size > maxEntries || bytes > maxBytes) {
      const oldest = entries.keys().next().value
      bytes -= entries.get(oldest).bytes; entries.delete(oldest)
    }
  }
  return { get, set, clear() { entries.clear(); bytes = 0 }, get size() { return entries.size }, get bytes() { return bytes } }
}
