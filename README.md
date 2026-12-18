# Omnook

本地多媒体工作台 + QuestDay 游戏化计划，统一左侧可折叠菜单。

## 启动

需要 **Python 3.12+**（QuestDay 使用 `StrEnum`）与 Node.js。

```powershell
.\start.ps1
```

- 前端：<http://127.0.0.1:5174>（默认打开回家页，Vite 将 `/api` 代理到后端）
- 后端：<http://127.0.0.1:8765>

也可手动：

```powershell
cd server
C:\Python312\python.exe main.py

# 另开终端
pnpm dev
```

## 页面

侧栏主入口：回家、全局搜索、视频播放、图片管理、音频播放、游戏大厅、智力问答、音频与媒体、信息聚合、文章阅读、Prompt 管理、链接；独立子模块：工具台、planTodo、Booklight、写小说。

工具台（`/tools`）目前包含「选择转盘」（`/tools/choice-wheel`），进入工具台默认打开转盘，侧栏可返回工作台。旧地址 `/choice-wheel` 自动跳转，已有选项组合与草稿继续保留。

「写小说」是 Novel Studio。可以新建项目、手写圣经 / 人物卡 / 线性大纲，也可以让 grok-4.7 生成圣经与大纲建议（点「应用」才会写入）。保存大纲会生成空章节。写作台支持手写和流式「写本章 / 续写本章 / 重写 / 停止」；续写把已有正文当作前缀。点「接受」后本章进入已接受，并异步写 120–200 字事实摘要（失败不挡写作，可点「补摘要」）。设定页可导出 Markdown / zip，也可清除已结束的生成日志。生成需要 `XAI_API_KEY`（系统环境或 `server/.env` 精确键名，不要加 `BOOKLIGHT_` 前缀）。`start.ps1` 在缺少该变量时会打黄字，不阻断启动。

回家页汇总今晚要从哪里继续：上次看的视频和音频、今日冒险进度与连胜、昨天复盘写下的「明天最重要的事」、未读与稍后阅读、正在读的书，以及上次打开的小说写作台。

侧栏搜索或 `Ctrl+K` 可同时查找视频、音频、图片、文章、RSS、Prompt、收藏、视频问答、Quest 任务、书房书籍和小说。

书房「问这本书」走本机 Grok CLI。若直连 xAI 超时，请保持本机代理 `http://127.0.0.1:7890`（`start.ps1` 与 `model-config.json` 的 `booklight.httpProxy` 会传给 Grok 子进程）。

## 链接

侧栏「链接」整合两个视图：「快速访问」（`/links`）展示星标常用链接，保留搜索、分类和编辑模式；「全部收藏」（`/links/all`）提供目录、标签、图片与完整管理。点击星标即可加入或移出快速访问。旧地址 `/quick-links` 和 `/bookmarks` 自动跳转。

两个视图共用收藏库（`data/bookmarks` 下的原有存储），修改自动保存到后端，失败时显示重试入口。快速访问中新增的链接自动设为常用；编辑模式下可修改、取消常用或删除，删除会同时从全部收藏移除并要求确认。退出编辑模式关闭未保存的表单。

首次进入时将当前浏览器原快速链接目录导入收藏库（没有旧目录时使用 36 个预置入口），相同 HTTP/HTTPS 地址合并到已有收藏并设为常用，保留原目录、标签、图片及描述。迁移成功标记保存在后端，之后删除或取消常用不会重复导入。原浏览器数据保留作备份；旧数据损坏时中止迁移并提示错误。升级后需重启后端以加载新增的迁移标记字段。

## 数据目录

- 媒体：`data/videos`、`data/images`、`data/articles`、`data/prompts`、`data/bookmarks`、`data/rss_feeds.json`、`data/rss_cache.json` …
- Novel Studio：`data/novels/`（已 gitignore；SQLite + 章节 Markdown）
- QuestDay：`data/questday/`（若存在 `planTodo/data/state.json` 且新目录为空，首次启动会自动复制）

原始 `planTodo/` 目录可作只读备份，日常请走统一应用。

## RSS 信息聚合

“信息聚合”支持 RSS 2.0 与 Atom 订阅、网站订阅地址自动发现、后台定时刷新、内容去重、搜索筛选，以及未读、收藏、稍后阅读和归档状态。右侧预览会展示清洗后的正文 HTML（图片、标题、列表等），危险标签和脚本会被去掉。订阅源可通过 OPML 导入/导出。分类可新建、重命名、合并和删除。刷新失败会按 5 / 15 / 30 / 60 / 180 / 360 分钟退避重试，连续失败 8 次后自动停用，也可手动「重试失败源」。默认每 30 分钟刷新一次，可在添加订阅时调整。

为保证本地服务安全，订阅地址仅允许 HTTP/HTTPS 公网地址，不能指向本机、局域网或保留网络。已有的 `data/rss_feeds.json` 与 `data/rss_cache.json` 会自动兼容，无需手动迁移。已有条目在下一次刷新后才会带上完整 HTML 正文。

刷新全部和失败源重试通过后台任务执行，批量任务最多并发获取 3 个来源，同一个来源不会重复抓取。刷新结果提交时会合并最新订阅和条目状态；已经删除或变更地址的来源不会被旧请求覆盖。修改地址会清空旧的 ETag、Last-Modified 和失败记录。

`RSS_MAX_ITEMS`（默认 5000）限制普通缓存条目数量，收藏和稍后阅读不计入此上限。列表仅加载摘要，正文打开时再获取；筛选切换会取消旧请求，分页失败可重试同一页。清洗后的缓存按文件版本复用，旧文件仍会安全清洗。JSON 存储的事务锁和刷新任务是进程内状态，请保持单个后端 worker；多 worker 部署需先迁移到支持事务的共享存储。

RSS 回归测试：`python -m unittest discover -s server/tests -p test_rss.py`；前端请求竞态测试：`node --test scripts/tests/rss-requests.test.mjs`。

指定订阅源的「未读」视图中，「本页全部已读」之后提供「保留近 X 个月」下拉框，支持 1～6 个月，默认 3 个月。选择后点击「执行」并确认，会将该来源超过所选月数的未读内容全部标为已读，不受分页、搜索或分类筛选影响；不删除内容，也不改变收藏、稍后阅读或归档状态。时间按北京时间回溯所选自然月数，月末自动对齐，恰好在截止时刻的内容保留。优先使用发布时间，无效时回退到抓取时间，两者都不可用则跳过。

### RSS AI 总结（第一期）

文章阅读区提供手动中文总结、要点、范围说明、复制、重新生成及任务取消。打开文章只读取已有总结，不调用模型；缓存按正文/摘要、标题、供应商和模型版本复用，文章变化后标为过期。结果基于已存储的 RSS 内容，不承诺拿到了原网站全文。第一期接入 Grok API，Codex CLI 尚未启用。

未单独配置时，与写小说共用模型名、开关和代理（默认 `grok-4.7`）。有 `XAI_API_KEY` 时走同一 `xai_client.chat`；没有密钥但本机 `grok` 已登录时，直接调用 Grok CLI，不要求再配一把 API 密钥。两者都没有时，阅读区会提示无法生成。小说关闭时总结也关闭。可选的 `rssAi` 只覆盖限额、超时、来源白名单，或单独指定模型与地址；见 `docs/rss-ai-config.example.json`。显式 `"enabled": false` 会关掉总结，不影响写小说。

启用步骤：

1. 确认写小说已启用，且 `models.novel.model` 是账号可用的 Grok 模型。不需要为信息聚合再填一套模型配置。
2. 在服务器环境变量或 `server/.env` 设置 `XAI_API_KEY`；密钥只在后端读取，不写入前端、示例或 Git。
3. 代理沿用小说配置（`novels.httpProxy`，否则书房代理或系统代理）。只有需要不同出口时才设置 `rssAi.httpProxy`。远程网页访问需把完整网页 origin（含协议和端口）加入 `rssAi.allowedOrigins`，禁止 `*`。默认允许本地 5174/8765 开发地址及 Tauri 本地来源。Electron 文件来源 `null` 不默认开放。
4. 重启后端，打开文章，在阅读区首次确认内容外发后点击“生成总结”。这一步会发出真实模型请求并可能计费；开发测试不执行此操作。字符上限和保守 UTF-8 预算会同时限制输入。

生成/取消接口要求 `X-RSS-AI-Request: 1`，生成另需 `consent: true` 和状态接口返回的 `consentToken`；这是浏览器来源与外发确认约束，不是用户身份认证。当前服务默认监听 127.0.0.1，请勿直接开放公网；远程部署须增加网关认证并设置来源白名单。保持单 worker。

默认最多同时运行一个 RSS AI 任务（与小说共用 xAI 并发协调）、等待队列 5 个、排队 60 秒、模型调用 120 秒、每日提交外发额度 50 次（北京时间）、不自动重试。取消已外发请求仍可能计费。成功结果和配额记录保存在独立 `data/rss_ai.sqlite3`，备份/隐私清理须覆盖该文件；重启会中断旧任务而不自动补发。不可用或生成失败不影响原文阅读。

自动化验证：`C:\Python312\python.exe -m unittest discover -s server/tests -p test_rss_ai.py`；`node --test scripts/tests/rss-ai-summary.test.mjs scripts/tests/rss-requests.test.mjs`。所有 AI 测试使用临时数据库和模拟 Provider，未调用真实模型。完整设计见 `docs/rss-ai-summary-design.md`。

### papers.cool 论文批量分类

在信息聚合中选中 papers.cool arXiv 来源，可使用「论文领域分类」。默认处理最新 100 篇未读论文，可选 20 / 100 / 300 / 1000 篇、全部未归档论文或指定北京时间日期。任务范围不受搜索、论文领域筛选或分页影响。确认外发后才调用 Grok，每批最多 8 篇，并按整体输入预算缩小批次；只发送本地已存储的标题和摘要，不抓取论文全文。没有摘要的论文跳过。

每篇返回 1～3 个固定领域标签、中文标题和一句话研究导读。列表保留英文原标题，可通过「论文领域」筛选或点击标签阅读，也支持搜索中文标题和导读。筛选在服务端分页前执行，领域数量跟随当前来源、阅读状态、日期和搜索条件。分类属于 AI 辅助判断，可结合摘要核对。

任务支持停止和继续，已保存且内容未变化的论文自动跳过；摘要或标题变化后旧分类失效。分类结果和任务保存在 `data/rss_papers.sqlite3`，备份时需包含该文件。服务重启会中断任务，再次开始可继续处理。分类与 AI 总结共用 Grok 配置、并发限制和每日请求额度（默认 50 批/次请求，按北京时间计日）；失败不会自动重试，已外发请求计入额度。阅读和刷新 RSS 本身不会触发分类。

验证：`C:\Python312\python.exe -m unittest discover -s server/tests -p test_rss_papers.py`；`node --test scripts/tests/rss-paper-classifier.test.mjs scripts/tests/rss-requests.test.mjs`。

## 本地 Whisper ASR

音频转写接口已经集成在 FastAPI 服务中：

- 流式接口：`POST http://127.0.0.1:8765/api/asr/stream`
- 状态接口：`GET http://127.0.0.1:8765/api/asr/status`
- 默认模型：`small`
- 模型在首次转写时加载，不会拖慢普通后端接口的启动

安装后端依赖：

```powershell
D:\software\code\aniconda\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server\requirements.txt
```

系统还需要安装 `ffmpeg` 并加入 `PATH`。本项目会优先复用相邻旧项目
`whisper_web/model_dir/small.pt`；找不到时模型会保存到 `data/whisper-models`。

可选环境变量：

```powershell
$env:WHISPER_MODEL = "small"
$env:WHISPER_MODEL_DIR = "D:\models\whisper"
$env:WHISPER_DEVICE = "auto" # auto / cpu / cuda
$env:WHISPER_CHUNK_SECONDS = "30"
$env:ASR_MAX_FILE_MB = "500"
```

## 模型路径配置

ASR 与 TTS 的本地模型路径统一记录在项目根目录的 `model-config.json`：

首次配置时，如果该文件不存在，运行 `Copy-Item model-config.example.json model-config.json`，再按本机环境修改模型路径和代理。Git 只收录示例文件，密钥通过环境变量提供。

```json
{
  "models": {
    "asr": {
      "name": "small",
      "path": "D:/code/project/whisper_web/model_dir/small.pt"
    },
    "tts": {
      "path": "D:/cache/models/qwen3tts",
      "fallback": "Qwen/Qwen3-TTS"
    }
  }
}
```

路径既可以写绝对路径，也可以写相对于项目根目录的路径。临时部署时仍可使用
`WHISPER_MODEL_PATH`、`WHISPER_MODEL_DIR` 或 `TTS_MODEL_PATH` 环境变量覆盖配置文件。

## 本地数据目录

- 文章正文、封面和文章元数据统一放在 `data/articles/`。
- 视频文件统一放在 `data/videos/`，播放地址由 `/api/video/file/{fileName}` 提供。
- 前端不再打包文章和视频；文章正文、封面及视频均由后端按需返回。
- 视频接口支持 HTTP Range，可正常拖动大文件的播放进度。

## 从视频生成多选题

`scripts/generate_video_quiz.py` 会从 `data/videos/` 随机选择视频，截取短片、提取按时间排列的
代表帧，并调用 OpenAI 兼容的视觉模型生成中文多选题。运行结果保存在
`data/video-quiz-runs/<运行时间>/`，其中包括短片、代表帧、模型原始响应和 `quiz.json`。

先验证本地截取流程，不调用模型：

```powershell
python scripts\generate_video_quiz.py --clips 2 --clip-duration 8 --frames-per-clip 3 --dry-run
```

在 `model-config.json` 的 `models.video_quiz` 中填写 `baseUrl` 和具备图片理解能力的 `model`，并通过环境变量提供密钥：

```powershell
$env:VIDEO_QUIZ_API_KEY = "你的 API Key"
python scripts\generate_video_quiz.py --clips 3 --questions 5
```

本地模型服务如果不要求密钥，可以不设置 `VIDEO_QUIZ_API_KEY`。命令行参数
`--base-url`、`--model`、`--api-key-env` 的优先级高于配置文件。

“视频播放”页面提供“随机播放并截片”入口：随机视频会立即播放；如果已有包含该视频的片段，
页面会直接复用，否则后端串行运行一个 FFmpeg 任务，随机截取两个片段并提取关键帧。任务限制为
一次一个，避免同时处理多个大视频。页面不会自动调用视觉模型；稍后可根据页面显示的运行编号，
再进行画面分析并生成服装、舞蹈、音乐或女团相关问题。
