export const PAPER_TOPICS = {
  agents: '智能体与工具调用', reasoning: '推理与数学', rag: '检索与知识增强',
  coding: '代码与软件工程', multimodal: '多模态与视觉', generation: '图像、视频与音频生成',
  training: '训练、微调与推理效率', safety: '评测、安全与对齐', robotics: '机器人与具身智能',
  applications: '行业应用与 AI for Science', theory: '机器学习理论与方法', other: '其他／待判断',
}

export function isPaperFeed(feed) {
  try {
    const url = new URL(feed?.url)
    return url.hostname === 'papers.cool' && url.pathname.startsWith('/arxiv/')
  } catch { return false }
}
