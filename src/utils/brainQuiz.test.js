import test from 'node:test'
import assert from 'node:assert/strict'
import { questions, createRound, isCorrect } from './brainQuiz.js'

test('每题选项唯一，只有完整选出正确答案才得分', () => {
  assert.equal(new Set(questions.map(q => q.prompt)).size, questions.length)
  for (const q of questions) {
    assert.equal(new Set(q.options).size, q.options.length)
    assert.ok(q.correct.length > 0 && q.correct.length < q.options.length)
    assert.ok(q.correct.every(value => q.options.includes(value)))
    assert.ok(isCorrect(q, [...q.correct].reverse()))
    assert.ok(!isCorrect(q, q.correct.slice(1)))
    assert.ok(!isCorrect(q, q.options))
    assert.ok(!isCorrect(q, [q.options.find(value => !q.correct.includes(value)), ...q.correct.slice(1)]))
  }
})

test('每轮五题覆盖三种题型，相邻两轮不重复', () => {
  let previous = []
  for (let i = 0; i < 50; i++) {
    const round = createRound(previous)
    assert.equal(round.length, 5)
    assert.equal(new Set(round.map(q => q.type)).size, 3)
    assert.equal(new Set([...previous, ...round].map(q => q.prompt)).size, previous.length + round.length)
    previous = round
  }
})
