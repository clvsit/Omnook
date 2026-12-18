import assert from 'node:assert/strict'
import test from 'node:test'

import { ApiError } from '../api/client.js'
import { submitVideoFiles, suggestVideoDetails, uploadVideoFile } from './useVideoUpload.js'

function file(name, size = 12) {
  return { name, size }
}

test('queue uploads one file at a time and reports probe progress', async () => {
  let active = 0
  let maxActive = 0
  const phases = []
  const upload = async (item, { onProgress }) => {
    active += 1
    maxActive = Math.max(maxActive, active)
    onProgress(0.4)
    onProgress(1)
    active -= 1
    return { success: true, video: { fileName: item.name, title: item.name }, warnings: [], renamed: null }
  }
  const outcome = await submitVideoFiles([file('a.mp4'), file('b.mp4')], {
    upload,
    existingNames: new Set(),
    notify: async () => {},
    confirmSameName: async () => true,
    onUpdate: (entry) => phases.push(entry.phase),
  })
  assert.equal(maxActive, 1)
  assert.equal(outcome.successes.length, 2)
  assert.ok(phases.includes('probing'))
})

test('a 400 detail is kept and a warned file is not marked for autoplay', async () => {
  const saved = []
  const errors = []
  const upload = async (item) => {
    if (item.name === 'bad.mp4') throw new ApiError('文件过大，上限 8192MB', { status: 400, body: { detail: '文件过大，上限 8192MB' } })
    return {
      success: true,
      video: { fileName: item.name },
      warnings: ['已入库，浏览器可能无法直接播放 MKV；本功能不转码。'],
      renamed: null,
    }
  }
  const outcome = await submitVideoFiles([file('bad.mp4'), file('clip.mkv')], {
    upload,
    existingNames: new Set(),
    notify: async () => {},
    onUpdate: (entry) => { if (entry.error) errors.push(entry.error) },
    onSaved: (result) => saved.push(result),
  })
  assert.deepEqual(errors, ['文件过大，上限 8192MB'])
  assert.equal(saved.length, 1)
  assert.equal(saved[0].video.fileName, 'clip.mkv')
  assert.equal(saved[0].autoPlay, false)
  assert.equal(outcome.successes[0].autoPlay, false)
})

test('empty files, wrong extensions, and the eleventh file never open a request', async () => {
  const calls = []
  const upload = async (item) => {
    calls.push(item.name)
    return { success: true, video: { fileName: item.name }, warnings: [], renamed: null }
  }
  const eleven = Array.from({ length: 11 }, (_, index) => file(`clip-${index}.mp4`))
  const capped = await submitVideoFiles(eleven, {
    upload,
    existingNames: new Set(),
    notify: async () => {},
  })
  assert.deepEqual(calls, eleven.slice(0, 10).map((item) => item.name))
  assert.equal(capped.skipped.some((item) => item.name === 'clip-10.mp4'), true)

  calls.length = 0
  const skipped = await submitVideoFiles([file('empty.mp4', 0), file('notes.txt', 4), file('ok.mp4')], {
    upload,
    existingNames: new Set(),
    notify: async () => {},
  })
  assert.deepEqual(calls, ['ok.mp4'])
  assert.equal(skipped.skipped.some((item) => item.name === 'empty.mp4'), true)
  assert.equal(skipped.skipped.some((item) => item.name === 'notes.txt'), true)
})

test('uploadVideoFile reads progress and the error detail from XHR', async () => {
  const progress = []
  class FakeXHR {
    constructor() { this.upload = {} }
    open(method, url) { this.method = method; this.url = url }
    send() {
      this.upload.onprogress({ lengthComputable: true, loaded: 5, total: 10 })
      this.status = 400
      this.responseText = JSON.stringify({ detail: '文件过大，上限 8192MB' })
      this.onload()
    }
  }
  await assert.rejects(
    uploadVideoFile(file('big.mp4'), { onProgress: (ratio) => progress.push(ratio), xhrFactory: FakeXHR }),
    (error) => error instanceof ApiError && error.message === '文件过大，上限 8192MB' && error.status === 400,
  )
  assert.deepEqual(progress, [0.5])
})

test('suggestVideoDetails matches the filename rules and leaves blanks out of the request', async () => {
  assert.deepEqual(suggestVideoDetails('【作者】标题.mp4'), { title: '标题', author: '作者' })
  assert.deepEqual(suggestVideoDetails('plain.mp4'), { title: 'plain', author: '' })
  let sent = []
  class FakeXHR {
    constructor() { this.upload = {} }
    open() {}
    send(body) {
      sent = [...body.entries()].map(([key, value]) => [key, typeof value === 'object' && value && 'name' in value ? value.name : value])
      this.status = 200
      this.responseText = JSON.stringify({ success: true, video: { fileName: 'a.mp4' }, warnings: [] })
      this.onload()
    }
  }
  await uploadVideoFile(file('a.mp4'), {
    xhrFactory: FakeXHR,
    fields: { title: '新标题', author: ' ', dance: '花吻', cast: 'single' },
  })
  assert.equal(sent[0][0], 'file')
  assert.deepEqual(sent.slice(1), [['title', '新标题'], ['dance', '花吻'], ['cast', 'single']])
})

test('each selected file keeps its own title while shared details can differ', async () => {
  const seen = []
  const upload = async (item, { fields }) => {
    seen.push([item.name, fields.title, fields.author, fields.dance])
    return { success: true, video: { fileName: item.name }, warnings: [], renamed: null }
  }
  const outcome = await submitVideoFiles([
    { file: file('【作者】海边.mp4'), fields: { title: '海边', author: '手填', dance: '花吻', cast: 'single' } },
    { file: file('城市.mp4'), fields: { title: '城市', author: '手填', dance: '花吻', cast: 'single' } },
  ], {
    upload,
    existingNames: new Set(),
    notify: async () => {},
  })
  assert.equal(outcome.successes.length, 2)
  assert.deepEqual(seen, [
    ['【作者】海边.mp4', '海边', '手填', '花吻'],
    ['城市.mp4', '城市', '手填', '花吻'],
  ])
})
