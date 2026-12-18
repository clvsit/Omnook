// Invalidate before aborting: transports may finish even after cancellation.
export function createLatestRequest() {
  let version = 0, controller
  function cancel() { version++; controller?.abort(); controller = null }
  function start() {
    cancel()
    controller = new AbortController()
    const current = version
    return { signal: controller.signal, isCurrent: () => current === version }
  }
  return { start, cancel }
}
