// Preserve a contiguous prefix so the next offset cannot skip unloaded records.
export function updateImagePrefix(items, updates, total, partial, matches, compare) {
  const tail = items[items.length - 1]
  const next = new Map(items.map(image => [image.id, image]))
  for (const image of updates.filter(Boolean)) {
    const included = next.has(image.id)
    if (matches(image)) {
      if (!included) total++
      if (!partial || !tail || compare(image, tail) <= 0) next.set(image.id, image)
      else next.delete(image.id)
    } else if (included) { next.delete(image.id); total-- }
  }
  const images = [...next.values()].sort(compare)
  return { images, total, hasMore: images.length < total }
}
