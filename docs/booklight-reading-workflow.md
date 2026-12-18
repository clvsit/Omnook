# Booklight 阅读工作流

本轮新增四个导航入口：书房与待读、笔记与复习、专题阅读、在线来源。

## 使用方式

1. **添加内容**：保留本地 EPUB 上传，增加 EPUB／文章链接和粘贴正文。链接和正文先预览，再保存；预览时可修改标题和作者。预览保留 24 小时。保存原始来源链接、导入时间，按来源或正文摘要检查重复；本地 EPUB 也检查文件摘要。
2. **待读收件箱**：书房可按书籍／文章和待读／在读／已读筛选。卡片菜单可手动设置阅读状态；未手动设置时按阅读记录推断。手动标记待读后，产生新的有效阅读时间会转为在读或已读。
3. **笔记中心**：跨书搜索笔记与未附笔记的高亮，按来源和主题标签筛选，分页展示。可以编辑标签并回到原文；失去段落定位的笔记跳转到书籍详情。
4. **专题阅读**：直接复用书架组织材料，支持加入、移出和创建专题。每次选择至多 8 项材料提问，逐项检索相关节选，保存问答和引用。界面标明哪些材料检索到了相关节选；这不代表完整阅读或完整覆盖所有观点。引用必须为实际提供给模型的连续原文；来源失效时禁用跳转。
5. **复习卡片**：从笔记／高亮创建并编辑问题和答案，同一来源只创建一张卡片。先展示问题，再揭示答案。没记住：10 分钟后；困难：原间隔约 1.2 倍且至少 1 天；记住：2 倍且至少 1 天；熟悉：3 倍且至少 4 天；最长 365 天。版本号防止重复提交同一次评分。删除原书会删除其卡片，单独删除笔记不删除卡片快照。
6. **在线来源**：中文维基文库按页面搜索、提取；Gutendex 搜索 EPUB 下载链接。RSS 使用 Omnook 现有订阅，可添加、选择、更新并将文章原始链接送入导入预览。RSS 摘要不会自动当作全文保存。

## 运行与范围

- 重启后端时自动创建新增表，已有书籍、笔记和阅读记录保持原样。没有修改既有表的字段。
- `server/requirements.txt` 增加 Trafilatura。当前项目 `.venv` 已安装并通过依赖检查，`start.ps1` 优先使用它。没有安装时可使用内置的语义 HTML 提取器，支持 `article`、`main` 和常见正文容器。实际网站的提取完整性需要在预览中确认。
- 文章第一版保存文本段落，暂不保存网页图片、原始排版、附件或自动合并分页。单篇上限 50 万字符。
- 维基文库按单页导入，目录页不等于整部作品。登录页面、付费内容和依赖脚本渲染的正文不保证可提取，可改用粘贴正文。
- 在线请求仅连接公开 HTTP(S) 地址，逐次检查跳转和 DNS 解析，连接固定到已验证 IP，限制下载大小和等待时间。不读取浏览器登录状态，不使用 AI 服务的代理配置。
- AI 使用现有 Booklight provider 配置；没有可用服务时显示错误。`BOOKLIGHT_GROK_HOME` 优先于 `GROK_HOME`，状态检查与 CLI 使用同一目录。跨书问答检索所选材料的全文，包含未读章节。
- RSS 沿用“信息聚合”的更新机制，没有新增独立后台调度器。

## 验证

```powershell
C:\Python312\python.exe -m unittest discover -s server/tests -p 'test_booklight*.py' -v
.\.venv\Scripts\python.exe -m unittest discover -s server/tests -p 'test_booklight*.py' -v
node --test scripts/tests/booklight-reader.test.mjs scripts/tests/booklight-chapter-note-drafts.test.mjs
npm run build
```

浏览器检查使用独立 Chromium，不再默认启动此前崩溃的 Edge。首次准备（工具与浏览器保存在被忽略的 `data/`，不修改应用依赖）：

```powershell
npm install --prefix data/booklight-acceptance/tools playwright
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\data\booklight-acceptance\browsers"
node data/booklight-acceptance/tools/node_modules/playwright/cli.js install chromium
node scripts/check-booklight-workflow.mjs
node scripts/check-booklight-e2e.mjs
```

工作流检查使用真实 Vue 页面和模拟 API；端到端检查使用真实页面、FastAPI、独立 SQLite 和独立 RSS 文件，仅外部 AI／文章／RSS 网络响应使用夹具。覆盖导入、状态、标签、评分、阅读器引用定位、RSS 导入与错误信息、窄屏布局。后者临时占用 18765 和 15174 端口，并在结束后关闭服务；截图和结果保存在 `data/booklight-acceptance/browser-*`。失败会返回非零退出码。

真实外部联调：`.\.venv\Scripts\python.exe scripts/check-booklight-live.py`。脚本新建隔离书库，真实 AI 请求只包含两段虚构验收材料，会产生一次模型调用。只读书源网络诊断：`.\.venv\Scripts\python.exe scripts/check-booklight-source-network.py`，不会修改正式下载器或代理设置。沙箱阻止联网、浏览器或异步 SQLite 时，需要在允许这些操作的终端运行。

2026-11-19 的实际结果、修复和未通过项见 [验收记录](booklight-acceptance-2026-11-19.md)。
