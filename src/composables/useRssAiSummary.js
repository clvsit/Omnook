import { reactive, watch, onBeforeUnmount } from 'vue'
import { mediaJson } from '../api/client.js'
import { SummaryController } from '../rss/summaryController.js'

export function useRssAiSummary(itemId, ready) {
  const state = reactive({ status: null, data: null, loading: false, busy: false, error: '' })
  const controller = new SummaryController({ request: mediaJson, update: (next) => Object.assign(state, next), visible: () => !document.hidden })
  watch([itemId, ready], ([id, isReady]) => controller.select(isReady ? id : null), { immediate: true })
  const visibility = () => {
    if (document.hidden) controller.pause()
    else if (ready()) controller.resume()
  }
  document.addEventListener('visibilitychange', visibility)
  onBeforeUnmount(() => {
    controller.dispose()
    document.removeEventListener('visibilitychange', visibility)
  })
  return { state, controller }
}
