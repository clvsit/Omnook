// Framework-independent controller: all callbacks are scoped to the current article.
export class SummaryController {
  constructor({ request, update, schedule = setTimeout, unschedule = clearTimeout, visible = () => true }) {
    Object.assign(this, { request, update, schedule, unschedule, visible })
    this.epoch = 0
    this.timer = null
    this.itemId = null
    this.disposed = false
  }

  current(epoch) { return !this.disposed && epoch === this.epoch }
  clearTimer() { if (this.timer != null) this.unschedule(this.timer); this.timer = null }

  async select(itemId) {
    this.clearTimer()
    this.controller?.abort()
    this.controller = new AbortController()
    this.itemId = itemId
    const epoch = ++this.epoch
    this.update({ status: null, data: null, error: '', loading: true, busy: false })
    if (!itemId) { this.update({ loading: false }); return }
    try {
      const options = { signal: this.controller.signal }
      const [status, data] = await Promise.all([
        this.request('/api/rss/ai/status', options),
        this.request(`/api/rss/ai/items/${encodeURIComponent(itemId)}/summary`, options),
      ])
      if (!this.current(epoch)) return
      this.update({ status, data, loading: false })
      this.queuePoll(data.job, epoch)
    } catch (error) {
      if (this.current(epoch) && error.name !== 'AbortError') this.update({ error: error.message || '总结服务连接失败', loading: false })
    }
  }

  queuePoll(job, epoch) {
    this.clearTimer()
    if (this.current(epoch) && this.visible() && ['queued', 'running'].includes(job?.state)) {
      this.timer = this.schedule(() => this.poll(job.id, epoch), 1500)
    }
  }

  async poll(jobId, epoch) {
    this.timer = null
    if (!this.current(epoch) || !this.visible()) return
    try {
      const { job } = await this.request(`/api/rss/ai/jobs/${encodeURIComponent(jobId)}`, { signal: this.controller.signal })
      if (!this.current(epoch)) return
      const data = await this.request(`/api/rss/ai/items/${encodeURIComponent(this.itemId)}/summary`, { signal: this.controller.signal })
      if (!this.current(epoch)) return
      this.update({ data, error: '' })
      this.queuePoll(data.job || job, epoch)
    } catch (error) {
      if (this.current(epoch) && error.name !== 'AbortError') this.update({ error: error.message || '任务状态读取失败' })
    }
  }

  async generate(force, consentToken) {
    const epoch = this.epoch
    this.clearTimer()
    this.update({ busy: true, error: '' })
    try {
      const result = await this.request(`/api/rss/ai/items/${encodeURIComponent(this.itemId)}/summary`, {
        method: 'POST', headers: { 'X-RSS-AI-Request': '1' }, body: { force, consent: true, consentToken },
      })
      if (!this.current(epoch)) return
      const data = await this.request(`/api/rss/ai/items/${encodeURIComponent(this.itemId)}/summary`, { signal: this.controller.signal })
      if (!this.current(epoch)) return
      this.update({ data, busy: false })
      this.queuePoll(data.job || result.job, epoch)
    } catch (error) {
      if (this.current(epoch)) this.update({ error: error.message || '生成总结失败', busy: false })
    }
  }

  async cancel(jobId) {
    const epoch = this.epoch
    this.clearTimer()
    this.update({ busy: true, error: '' })
    try {
      await this.request(`/api/rss/ai/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST', headers: { 'X-RSS-AI-Request': '1' } })
      if (!this.current(epoch)) return
      const data = await this.request(`/api/rss/ai/items/${encodeURIComponent(this.itemId)}/summary`, { signal: this.controller.signal })
      if (!this.current(epoch)) return
      this.update({ data, busy: false })
      this.queuePoll(data.job, epoch)
    } catch (error) {
      if (this.current(epoch)) this.update({ error: error.message || '取消失败', busy: false })
    }
  }

  pause() { this.clearTimer() }
  resume() { if (this.itemId && !this.disposed) return this.select(this.itemId) }
  dispose() { this.disposed = true; ++this.epoch; this.clearTimer(); this.controller?.abort() }
}
