const byId = rows => new Map(rows.map(row => [row.id, row]))

// Reapply only fields changed locally. Never recreate a remotely deleted row.
export function mergeLinkChanges(base, local, remote) {
  const result = {}
  for (const key of ['folders', 'bookmarks', 'tags']) {
    const before = byId(base[key])
    const current = byId(local[key])
    const merged = byId(remote[key])
    for (const id of before.keys()) if (!current.has(id)) merged.delete(id)
    for (const [id, row] of current) {
      const original = before.get(id)
      if (!original) {
        merged.set(id, row)
        continue
      }
      if (!merged.has(id)) continue
      const next = { ...merged.get(id) }
      for (const field of new Set([...Object.keys(original), ...Object.keys(row)])) {
        if (field === 'imageVersion' || JSON.stringify(original[field]) === JSON.stringify(row[field])) continue
        if (field in row) next[field] = row[field]
        else delete next[field]
      }
      merged.set(id, next)
    }
    const oldOrder = [...before.keys()].filter(id => current.has(id))
    const newOrder = [...current.keys()].filter(id => before.has(id))
    if (newOrder.some((id, i) => id !== oldOrder[i])) {
      const ids = [...new Set([...current.keys(), ...merged.keys()])]
      result[key] = ids.filter(id => merged.has(id)).map(id => merged.get(id))
    } else result[key] = [...merged.values()]
  }
  return result
}
