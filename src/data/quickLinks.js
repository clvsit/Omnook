// 使用官网入口，避免绑定会频繁变化的价格、模型版本或功能套餐。
export const quickLinkCategories = [
  { id: 'daily', title: '常用网站', description: '搜索、阅读与日常发现', color: '#2563eb', links: [
    ['百度', 'https://www.baidu.com/', '中文搜索与信息查询'],
    ['Google', 'https://www.google.com/', '搜索网页、图片与资料'],
    ['必应', 'https://www.bing.com/', '网页与图片搜索'],
    ['哔哩哔哩', 'https://www.bilibili.com/', '视频、知识与兴趣内容'],
    ['知乎', 'https://www.zhihu.com/', '问答、观点与经验分享'],
    ['维基百科', 'https://zh.wikipedia.org/', '开放的百科知识库'],
  ] },
  { id: 'chat', title: 'AI 对话', description: '问答、写作与思路整理', color: '#7c3aed', links: [
    ['ChatGPT', 'https://chatgpt.com/', '通用 AI 对话与创作助手'],
    ['Claude', 'https://claude.ai/', '对话、文档阅读与写作'],
    ['Gemini', 'https://gemini.google.com/', 'Google AI 助手'],
    ['DeepSeek', 'https://chat.deepseek.com/', '对话、推理与代码问答'],
    ['豆包', 'https://www.doubao.com/', '日常问答与内容创作'],
    ['Kimi', 'https://www.kimi.com/', '文档阅读与智能问答'],
    ['千问', 'https://www.qianwen.com/', '学习、办公与日常问答'],
    ['Grok', 'https://grok.com/', 'AI 对话与信息探索'],
  ] },
  { id: 'research', title: 'AI 搜索与研究', description: '查找资料，连接知识', color: '#0891b2', links: [
    ['Perplexity', 'https://www.perplexity.ai/', '结合来源的 AI 搜索与问答'],
    ['秘塔 AI 搜索', 'https://metaso.cn/', '中文 AI 搜索与资料检索'],
    ['NotebookLM', 'https://notebooklm.google.com/', '围绕资料进行阅读与整理'],
    ['Google 学术', 'https://scholar.google.com/', '学术论文与文献检索'],
  ] },
  { id: 'code', title: '开发与 AI 编程', description: '从灵感到代码', color: '#4f46e5', links: [
    ['GitHub', 'https://github.com/', '代码托管与开源项目'],
    ['Cursor', 'https://cursor.com/', 'AI 代码编辑器'],
    ['GitHub Copilot', 'https://github.com/features/copilot', 'AI 编程助手'],
    ['通义灵码', 'https://lingma.aliyun.com/', '智能编码与开发辅助'],
    ['MDN', 'https://developer.mozilla.org/zh-CN/', 'Web 开发文档与参考'],
    ['Stack Overflow', 'https://stackoverflow.com/', '开发者技术问答'],
  ] },
  { id: 'image', title: 'AI 图像与设计', description: '把想象变成画面', color: '#db2777', links: [
    ['Midjourney', 'https://www.midjourney.com/', 'AI 图像创作'],
    ['Adobe Firefly', 'https://firefly.adobe.com/', '生成式视觉创作工具'],
    ['即梦 AI', 'https://jimeng.jianying.com/', 'AI 图片与视频创作'],
    ['Canva', 'https://www.canva.com/', '在线设计与视觉内容制作'],
  ] },
  { id: 'media', title: 'AI 视频与音频', description: '让创意有声音、有动态', color: '#ea580c', links: [
    ['Runway', 'https://runwayml.com/', 'AI 视频生成与创作'],
    ['可灵 AI', 'https://klingai.com/', 'AI 视频与图像创作'],
    ['Suno', 'https://suno.com/', 'AI 音乐与歌曲创作'],
    ['ElevenLabs', 'https://elevenlabs.io/', 'AI 语音与音频工具'],
  ] },
  { id: 'work', title: '办公与效率', description: '记录、协作与表达', color: '#059669', links: [
    ['Notion', 'https://www.notion.so/', '笔记、知识库与团队协作'],
    ['飞书', 'https://www.feishu.cn/', '文档、表格与办公协作'],
    ['腾讯文档', 'https://docs.qq.com/', '在线文档与多人编辑'],
    ['Gamma', 'https://gamma.app/', 'AI 演示文稿与内容制作'],
  ] },
]
