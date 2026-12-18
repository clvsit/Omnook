export const PENALTY_LIST_KEY = 'myhome:exit-penalties:v1'
export const PENALTY_TASKS_KEY = 'myhome:penalty-tasks:v1'
export const DEFAULT_EXIT_PENALTIES = [
  { id: 'outfit-shoes', label: '女鞋体验', category: '穿搭', weight: 1, details: '穿一双合脚的女士平底鞋，在家完成 20 分钟日常活动。' },
  { id: 'outfit-socks', label: '女袜搭配', category: '穿搭', weight: 1, details: '选一双自己的干净女士短袜或长筒袜，搭配穿着 30 分钟。' },
  { id: 'outfit-match', label: '完整穿搭', category: '穿搭', weight: 1, details: '用女士平底鞋、袜子和一件喜欢的服饰完成一次搭配，在家穿着 30 分钟。' },
  { id: 'book', label: '读书 20 分钟', category: '读书', weight: 2, details: '读一本正在看的书 20 分钟，记录 3 个要点或喜欢的句子。' },
  { id: 'book-review', label: '阅读与复述', category: '读书', weight: 1, details: '阅读至少 10 页书，合上书，用自己的话写一段 150 字左右的复述。' },
  { id: 'paper', label: '论文速读', category: '学习', weight: 2, details: '选择一篇感兴趣的论文，用 20 分钟阅读摘要、引言和结论，写下研究问题、方法与一个局限。' },
  { id: 'paper-deep', label: '论文精读', category: '学习', weight: 1, details: '用 30 分钟精读一篇论文的一个章节，整理 5 条笔记和 2 个待查问题。' },
  { id: 'learn', label: '专注学习', category: '学习', weight: 2, details: '完成一个 25 分钟的专注学习时段，最后用 5 分钟回顾所学。' },
  { id: 'news', label: '新闻阅读', category: '新闻', weight: 2, details: '认真阅读 3 篇新闻，分别记录事件、来源和报道日期，区分事实与评论。' },
  { id: 'news-compare', label: '新闻对照', category: '新闻', weight: 1, details: '选同一事件的两篇不同来源报道，花 20 分钟比较它们的共同事实与不同表述。' },
  { id: 'walk', label: '快走 20 分钟', category: '运动', weight: 2, details: '按自己适应的速度快走 20 分钟，结束后放松 3 分钟。' },
  { id: 'stretch', label: '伸展与活动', category: '运动', weight: 2, details: '完成 15 分钟轻度活动：肩颈放松、胸背伸展、原地踏步和腿部拉伸。' },
]

export function validPenaltyList(items) {
  return Array.isArray(items) && items.length >= 2 && items.length <= 24 &&
    new Set(items.map(item => item?.id)).size === items.length &&
    items.every(item => item && typeof item.id === 'string' && typeof item.label === 'string' && item.label.trim() && item.label.length <= 40 &&
      typeof item.details === 'string' && item.details.trim() && item.details.length <= 300 &&
      typeof item.category === 'string' && Number.isFinite(item.weight) && item.weight >= 0 && item.weight <= 1000) &&
    items.filter(item => item.weight > 0).length >= 2
}

export function validExitDraw(draw) {
  return !!draw && typeof draw.id === 'string' && Number.isFinite(draw.rotation) && Number.isFinite(draw.drawnAt) &&
    validPenaltyList(draw.options) && draw.options.some(item => item.id === draw.penalty?.id && item.weight > 0 && item.label === draw.penalty.label && item.details === draw.penalty.details)
}

export function readPenaltyTasks(storage) {
  const tasks = JSON.parse(storage.getItem(PENALTY_TASKS_KEY) || '[]')
  return Array.isArray(tasks) ? tasks.filter(task => task && typeof task.id === 'string' && typeof task.label === 'string' && typeof task.details === 'string' && Number.isFinite(task.acceptedAt)) : []
}
