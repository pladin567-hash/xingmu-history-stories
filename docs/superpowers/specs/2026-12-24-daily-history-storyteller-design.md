# 「醒木书场」每日历史小故事（网站 + 微信小程序）设计文档

- **日期**：2026-12-24
- **工作区**：`c:\自制网站`
- **项目规模**：完整项目（Python 每日采集生成管线 + 共享静态数据层 + 移动端自适应网站 + 原生微信小程序 + 双定时自动化）

---

## 1. 意图与核心目标

### 为什么做这个项目
用户希望在每天的碎片时间里，通过“说书人”娓娓道来的方式阅读 2–3 篇中外历史小故事，轻松积累历史知识；既能通过网站直接浏览，又希望能做成一个微信小程序，每天打开就能看到更新的历史故事。

### 目标（Goals）
1. **每日稳定更新 2–3 篇中外历史故事**：自动从全网公开历史渠道（百科“历史上的今天”、公开历史网站/RSS、B站公开历史科普接口等）搜集当天历史素材，中国史与世界史均衡搭配，并做去重。
2. **地道“说书人”阅读与学习体验**：每篇 800–1200 字（约 3–5 分钟读完），包含醒木开场、说书人口吻正文、收尾点睛、**史实速览卡**（年代/人物/地点/出处链接）以及 1 道**记忆小问答**。
3. **双端共享一套数据、开箱即用**：同一份静态 JSON 数据同时驱动 **移动端自适应网页（`web/`）** 与 **原生微信小程序（`miniprogram/`）**；零 Node.js 依赖、Python 仅用标准库，本机无需额外装包即可运行与预览。
4. **大模型可选、无 Key 也能跑**：配置任意 OpenAI 兼容 API（如 DeepSeek、通义、Kimi、Gemini）即可自动将抓取素材改写为高质量说书体；未配置 API Key 时自动走“免费采集 + 说书结构化包装 + 内置精选种子故事库”降级路径，且首次打开即包含多天精选故事可供体验。
5. **云端与本地双定时机制**：提供 GitHub Actions 每日定时工作流（免服务器、配合 GitHub Pages 免费托管）和 Windows 本地定时脚本。

### 非目标（Non-Goals）
- 不做用户账号系统、云端登录或多端数据同步（收藏、已读记录与连续打卡天数保存在各自端本地存储）。
- 不做针对封闭短视频 App（如抖音、快手）私有接口的反爬对抗或需要登录态的抓取；仅使用公开可访问接口/网页/RSS，并接受接口限流时的优雅降级。
- v1 不包含语音朗读（TTS）生成与音频托管，专注图文说书体验。
- 不引入 Node.js / npm 前端构建链。

### 反目标（Anti-Goals）
- **杜绝“胡编史实”**：所有故事必须附带明确年代、人物、出处来源（`sources[]`），将说书人演绎正文与客观“史实速览卡”清晰分区。
- **杜绝“单源挂掉导致当天无更新”**：任何单一抓取源超时、403 或解析失败都不得中断管线，必须自动跳过并由其余来源或内置种子池补足当日篇数。
- **严守全局视觉配色规范**：网页与小程序中**绝对禁止出现任何蓝色**（包括深蓝、湖蓝、天蓝、青蓝、蓝灰/slate 等），所有正文、标题、导航、分割线、说明文字均使用**纯黑色（`#000000`）**，仅允许使用非蓝色传统/学术色点缀（宣纸暖白、朱砂红、琥珀金、森林墨绿、暖灰）。

---

## 2. 约束条件

1. **本地开发环境**：Windows，已安装 Python 3.13.12（无 `requests`/`bs4`/`feedparser`/`pytest` 等第三方包）与 Git，**未安装 Node.js / npm**。因此：
   - 采集与生成管线、本地预览服务器、测试套件全部使用 **Python 3.13 标准库**（`urllib.request`、`json`、`xml.etree.ElementTree`、`html.parser`、`http.server`、`unittest` 等），实现真正的零 `pip install` 运行。
   - 网页采用原生 HTML5 + CSS3 + ES6 JS，免编译。
   - 微信小程序采用原生 WXML + WXSS + JS，直接导入微信开发者工具即可运行。
2. **微信小程序域名限制**：正式版小程序 `wx.request` 要求已备案 HTTPS 域名（或微信云开发）。为保证开箱即用：
   - 管线每次运行除了产出 `data/stories.json` 和 `web/data/stories.json`，还会自动同步生成 `miniprogram/data/stories-bundle.js`（内含最近 30 篇故事）。
   - 小程序支持在 `miniprogram/config.js` 中配置 `remoteDataUrl`：配置后优先拉取远端最新 JSON 并缓存到本地；未配置或网络异常时无缝回退至 `stories-bundle.js`，保证微信开发者工具零配置预览成功。
3. **视觉铁律**：全站与小程序纯黑文字 `#000000`，禁用任何带蓝色成分的色值。

---

## 3. 备选架构与选型理由

在确定“网站 + 微信小程序共用数据（方案 A）”后，对比了三种数据与更新架构：

| 方案 | 核心做法 | 主要取舍 | 是否采用 |
| :--- | :--- | :--- | :--- |
| **架构 1：Python 采集 + 静态 JSON 数据中心 + 云端/本地双定时** | Python 标准库每天抓取并生成统一静态 JSON，自动同步到 `web/` 和 `miniprogram/`；由 GitHub Actions（配合 GitHub Pages）或 Windows 计划任务每日定时跑 | 零服务器费用、部署最轻、本机立即可用；正式版小程序需将静态 JSON 托管至合法 HTTPS 域名或微信云存储 | **采用（用户确认）** |
| **架构 2：Python 本地后端 + SQLite** | 起本地 HTTP API + SQLite，双端调接口 | 支持复杂检索与服务端存状态；但外网在手机用小程序需租云服务器并备案 HTTPS 域名，成本和运维重 | 弃用 |
| **架构 3：Python 生成 + 微信云开发（CloudBase）** | 数据写入云开发数据库，小程序免域名直连 | 绕开域名备案；但强依赖提前开通微信云开发账号，无法在本机零账号跑通全流程 | 弃用（未来可平滑扩展） |

---

## 4. 系统整体架构与目录规划

```text
c:\自制网站\
├── docs/
│   └── superpowers/specs/
│       └── 2026-12-24-daily-history-storyteller-design.md
├── pipeline/                      # Python 标准库每日采集与说书生成管线
│   ├── __init__.py
│   ├── config.py                  # 环境变量与运行配置（API、篇数、数据源开关等）
│   ├── models.py                  # 数据结构校验与标准化
│   ├── collectors/
│   │   ├── __init__.py
│   │   ├── base.py                # 采集器基类、超时与容错 HTTP 封装
│   │   ├── wiki_on_this_day.py    # 维基百科“历史上的今天”（中文/英文双语事件）
│   │   ├── bilibili_history.py    # B站公开历史科普搜索/热榜话题采集（遇限流自动降级）
│   │   ├── rss_history.py         # 公开历史站点 RSS/Atom 订阅采集
│   │   └── curated_seed.py        # 内置高质量中外历史种子池与首批精选说书故事
│   ├── selector.py                # 选题器：去重、中外平衡（每日 2–3 篇）、优先级排序
│   ├── storyteller.py             # 说书人改写器（OpenAI 兼容 LLM 模式 + 无 Key 免费降级模式）
│   ├── publisher.py               # 数据落盘与多端同步（data/ + web/data/ + miniprogram/data/）
│   └── run.py                     # CLI 入口：`python -m pipeline.run`
├── data/                          # 规范化数据中心（单一事实来源）
│   ├── stories.json               # 全量故事索引（按日期倒序）
│   ├── manifest.json              # 元信息（最后更新时间、总数、日期列表）
│   └── daily/
│       └── YYYY-MM-DD.json        # 按日归档快照
├── web/                           # 移动端自适应网站（可直接部署至 GitHub Pages）
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── data/
│       └── stories.json           # 由 publisher 自动同步
├── miniprogram/                   # 原生微信小程序工程（直接导入微信开发者工具）
│   ├── app.json
│   ├── app.js
│   ├── app.wxss
│   ├── project.config.json
│   ├── sitemap.json
│   ├── config.js                  # 远端 JSON 地址配置（留空则用内置离线包）
│   ├── data/
│   │   └── stories-bundle.js      # 由 publisher 自动同步的 CommonJS 数据包
│   ├── utils/
│   │   └── store.js               # 数据加载、缓存、收藏、已读与打卡逻辑
│   ├── assets/icons/              # 纯黑 / 朱砂红 TabBar 图标（Python 生成，零蓝）
│   └── pages/
│       ├── today/                 # 今日书场
│       ├── archive/               # 往期书单（筛选与搜索）
│       ├── profile/               # 我的书签与学习打卡
│       └── detail/                # 故事详情 + 史实速览卡 + 记忆小问答
├── scripts/
│   ├── run-daily.ps1              # 一键运行当日更新
│   ├── serve-web.ps1              # 启动本地网页预览服务（默认 8080 端口）
│   ├── register-windows-task.ps1  # 注册 Windows 每日定时计划任务
│   └── generate-icons.py          # 生成微信小程序 TabBar 非蓝色 PNG 图标
├── .github/
│   └── workflows/
│       └── daily-stories.yml      # GitHub Actions 每日定时更新与可选 Pages 发布
├── tests/                         # Python unittest 单元测试与端到端冒烟测试
│   ├── test_collectors.py
│   ├── test_selector.py
│   ├── test_storyteller.py
│   └── test_publisher.py
└── README.md                      # 使用说明、API 配置、GitHub Pages 与小程序导入指南
```

---

## 5. 共享数据契约（JSON Schema）

`data/stories.json` 为双端共用主文件，结构如下：

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-24T07:00:00+08:00",
  "latest_date": "2026-12-24",
  "stories": [
    {
      "id": "2026-12-24-china-a1b2c3",
      "topic_key": "han-zhang-qian-western-regions",
      "date": "2026-12-24",
      "slot": 1,
      "title": "凿空西域：张骞揣着一枚汉节走了十三年",
      "subtitle": "大汉最硬核的出差，如何意外打通欧亚大动脉",
      "region": "china",
      "region_label": "中国史",
      "era": "西汉",
      "year_label": "公元前138年",
      "read_minutes": 4,
      "tags": ["丝绸之路", "外交", "西汉"],
      "opening": "啪！醒木一拍，列位看官请坐稳。今儿咱们不讲金戈铁马，单说一个揣着竹节出远门的读书人——这一走，就是整整十三年。",
      "paragraphs": [
        "第一段正文...",
        "第二段正文..."
      ],
      "ending": "正是：一节汉杖万里尘，十三载归来鬓如银。下回书，咱们再瞧他带回来的葡萄与汗血马。",
      "fact_card": {
        "time": "公元前138年—前126年（汉武帝建元三年至元朔三年）",
        "location": "长安出发，经河西走廊、匈奴、大宛、大月氏、大夏",
        "figures": ["张骞", "汉武帝", "堂邑父"],
        "summary": "张骞受汉武帝派遣出使大月氏，途中被匈奴扣留十余年仍持节不失，归汉后带回西域详实情报，直接促成丝绸之路的开辟。",
        "takeaway": "记住两个关键：张骞出使初衷是军事联盟（联大月氏夹击匈奴），最大历史遗产却是文明与商贸通道（丝绸之路）。"
      },
      "quiz": {
        "question": "汉武帝最初派张骞出使西域的主要目的是什么？",
        "options": [
          "寻找丝绸与香料的贸易买家",
          "联络大月氏共同夹击匈奴",
          "考察西域农作物引种回中原"
        ],
        "answer_index": 1,
        "explanation": "最初的战略目标是联络曾被匈奴击败西迁的大月氏形成夹击，打通商路与物产交流是后续产生的深远历史成果。"
      },
      "sources": [
        {
          "title": "史记·大宛列传 / 维基百科：张骞",
          "platform": "百科与史料",
          "url": "https://zh.wikipedia.org/wiki/%E5%BC%A0%E9%AA%9E"
        }
      ],
      "generation_mode": "curated"
    }
  ]
}
```

### 字段与校验规则
- `region` 严格枚举为 `"china"` 或 `"world"`；`region_label` 对应 `"中国史"` 或 `"世界史"`。
- `topic_key` 为全库稳定去重键（ASCII slug），同一 `topic_key` 不会在不同日期重复推送。
- `generation_mode` 枚举为 `"llm"`（大模型改写）、`"template"`（无 Key 免费采集说书包装）、`"curated"`（精选内置说书故事）。
- `stories` 数组按 `date` 降序、同日按 `slot` 升序排列。
- 每次同步到 `miniprogram/data/stories-bundle.js` 时，保留最新 30 篇故事以控制小程序主包体积（远小于微信 2MB 主包上限）。

---

## 6. 每日采集与说书人生成管线设计

### 6.1 采集层（`pipeline/collectors/`）
统一抽象 `CandidateTopic`（标题、地区 `china|world`、年代、原始摘要、来源平台与链接、优先级分数）。每个采集器设置独立超时（默认 8 秒）、友好 `User-Agent`、异常捕获并返回空列表，绝不抛未捕获异常阻断全局。

1. **维基百科“历史上的今天”采集器（`wiki_on_this_day.py`）**
   - 调用中文维基百科 REST 接口 `https://zh.wikipedia.org/api/rest_v1/feed/onthisday/selected/{MM}/{DD}`（若超时则尝试 `events` 接口），提取当天对应历史上的重要中外事件、年份、摘要和条目链接。
   - 通过关键词与条目分类启发式标注 `china` / `world`。
2. **B站公开历史科普采集器（`bilibili_history.py`）**
   - 请求 B站公开检索/热榜接口获取历史科普向公开视频标题、UP主、简介与视频链接（如 `https://www.bilibili.com/video/BV...`），用于捕捉短视频平台上热门的历史小故事选题。
   - 若遭遇风控、412/403 或网络不通，记录警告并静默跳过。
3. **公开历史 RSS 采集器（`rss_history.py`）**
   - 使用标准库 `xml.etree.ElementTree` 解析配置的公开历史 RSS/Atom 源（支持用户在 `pipeline/config.py` 或环境变量 `HISTORY_RSS_URLS` 中自由增减源），提取标题、摘要、链接。
4. **内置精选历史种子库（`curated_seed.py`）**
   - 内置 **首批即开即读的 9 篇高质量原创说书人故事**（覆盖最近 3 天、每天 3 篇，中国史与世界史均衡，每篇 800–1200 字，带完整史实卡、出处与记忆小问答），保证用户第一眼打开网站和小程序就有丰富的“今日书场 + 往期书单”体验。
   - 另内置不少于 20 个中外历史候选种子（含完整史实摘要与出处），当外部网络离线或某日抓取不足 3 篇时自动兜底补位。

### 6.2 选题与去重层（`pipeline/selector.py`）
- 目标篇数：默认每日 **3 篇**（支持 CLI `--count 2` 或 `--count 3`）。
- 去重：过滤掉与历史已发布 `stories.json` 中 `topic_key` 相同或标题高度相似的候选。
- 中外均衡：当目标为 3 篇时，优先选择 **2 中国史 + 1 世界史** 或 **1 中国史 + 2 世界史**（按日期奇偶交替）；目标为 2 篇时选择 **1 中国史 + 1 世界史**。
- 幂等性：如果目标日期当天已有 ≥ 目标篇数的故事，默认跳过不重复写入（传 `--force` 时可重生成当天）。

### 6.3 说书人改写层（`pipeline/storyteller.py`）
- **模式 A：LLM 说书人模式**（当检测到环境变量 `LLM_API_KEY` 非空）
  - 兼容任意 OpenAI Chat Completions 接口（通过 `LLM_BASE_URL`、`LLM_MODEL` 配置，默认 `https://api.openai.com/v1` / 可一键改 DeepSeek `https://api.deepseek.com/v1`、通义、Gemini 兼容端点等）。
  - 系统提示词固定“醒木书场说书人”人设：生动克制、不戏说篡改史实、严格输出规定 JSON 结构（醒木开场、4–6 段 800–1200 字说书正文、点睛收尾、史实速览卡、1 道三选一记忆小问答）。
  - 若 LLM 返回格式异常或网络超时，自动重试 1 次，仍失败则降级到模式 B。
- **模式 B：零 API Key 免费降级模式**（默认即可运行）
  - 若候选来自内置已精编故事，直接按日期实例化发布（`generation_mode: "curated"`）。
  - 若候选来自外部实时抓取（维基/B站/RSS），基于史实摘要与元信息，使用多套不重样的说书开场白、分段整理、说书人收尾与自动提取的史实速览卡及检验题生成完整故事对象（`generation_mode: "template"`），保留真实来源链接，绝不编造未在来源中出现的事实。

### 6.4 CLI 用法
- `python -m pipeline.run`：为今天生成当日 3 篇故事并同步至 `data/`、`web/data/`、`miniprogram/data/`。
- `python -m pipeline.run --date 2026-12-24 --count 3 --offline`：离线测试模式（仅用内置种子，跳过外网请求）。
- `python -m pipeline.run --seed-initial`：初始化最近 3 天共 9 篇精选故事（项目首次构建时执行一次，保证开箱有内容）。

---

## 7. 双端界面与交互设计

### 7.1 统一视觉语言（严格零蓝色）
- **背景层**：宣纸暖白 `#F7F3EA`（页面底色）、温润纸白 `#FFFDF8`（卡片底色）、浅暖米 `#EFE8DA`（次级区块/标签底）。
- **文字与线条**：所有标题、正文、按钮文字、导航标签、分割线、图题表题均使用**纯黑色 `#000000`**；次级提示通过字号与字重区分（或使用无蓝倾向的暖深墨 `#2B2620` 仅作极次要时间戳，核心文字全部 `#000000`）；边框使用暖纸线 `#D6CBB8`。
- **点缀色（纯非蓝）**：
  - 朱砂印章红 `#9E2A2B`（醒木印章、当前选中指示条、收藏红印、中国史印记边框）
  - 琥珀金 `#A67526`（世界史标签边框、年代角标、打卡徽章）
  - 森林墨绿 `#2D5A3D`（答题正确状态、已读印章）
  - 铁锈橙 `#B84A27`（答题错误提示）
- **排版**：中文衬线/宋体标题搭配清晰易读的无衬线正文，行高 `1.85`，段落间距舒展，模拟书页阅读手感；详情页提供 `小 / 中 / 大` 三档字号切换。

### 7.2 网页端（`web/`）
- **顶部栏**：左侧朱砂方印「醒」+ 站名「醒木书场」+ 今日公历/农历风格日期；右侧 3 个主视图切换（桌面顶栏 / 手机底栏自适应）：**今日书场**、**往期书单**、**我的书签**。
- **今日书场**：
  - 顶部说书人今日引言横幅 + 当日阅读进度（如“今日已听 1 / 3 回”）。
  - 2–3 张大卡片展示今日故事：朱砂/琥珀地区标签、朝代年代、标题、副标题、醒木开场预览、预计阅读时长、已读印章。
- **往期书单**：
  - 关键词搜索框 + 地区筛选（全部 / 中国史 / 世界史）+ 朝代/时代快速筛选条。
  - 按日期分组列表展示所有历史故事，支持快速回看。
- **故事详情（抽屉/独立视图，支持 URL hash `#story/<id>` 直达与分享）**：
  - 返回按钮 + 收藏开关 + 字号调节（小/中/大）。
  - 标题区（年代、中外标签、阅读时长）。
  - 醒木开场（带朱砂竖线引文框）→ 分段说书正文 → 点睛收尾。
  - **史实速览卡**（独立宣纸边框区块）：时间、地点、关键人物、史实摘要、一句话记忆点、原始出处可点击链接。
  - **听书小考（1 题互动问答）**：点击选项即时反馈对错（墨绿/铁锈橙标记）并展开解析；答完或点击底部“本回听毕”自动标记已读并计入连续打卡。
- **我的书签**：
  - 顶部学习看板（纯黑数据卡）：已听篇数、连续打卡天数、中国史/世界史阅读分布条（朱砂红 vs 琥珀金，纯非蓝可视化）。
  - 收藏书单与最近已读列表，支持取消收藏。

### 7.3 微信小程序端（`miniprogram/`）
- 原生 3-Tab 结构：`pages/today/today`（今日书场）、`pages/archive/archive`（往期书单）、`pages/profile/profile`（我的书签），以及独立详情页 `pages/detail/detail`。
- `app.json` 导航栏背景 `#F7F3EA`、纯黑文字 `#000000`，TabBar 采用纯黑/朱砂红文字与非蓝图标。
- `utils/store.js` 封装：
  - 数据读取：若 `config.js` 的 `remoteDataUrl` 非空，发 `wx.request` 拉取并写入 `wx.setStorageSync('xm_stories_cache')`，失败时回退缓存或 `data/stories-bundle.js`；若 `remoteDataUrl` 为空，直接使用 `stories-bundle.js`，并支持下拉刷新提示。
  - 本地学习状态：`xm_bookmarks`、`xm_read_ids`、`xm_streak_dates`、`xm_font_size`，全部持久化到微信本地存储。

---

## 8. 自动化与部署流程

1. **本地立即体验（零额外配置）**：
   - 运行 `.\scripts\serve-web.ps1` → 浏览器打开 `http://localhost:8080` 即可阅读。
   - 运行 `.\scripts\run-daily.ps1` → 立即执行一次当日采集与生成。
   - 微信开发者工具选择导入 `c:\自制网站\miniprogram` 目录，测试号即可直接预览全部页面。
2. **本机每日自动更新（Windows）**：
   - 运行 `.\scripts\register-windows-task.ps1` 创建每日 07:30 的 Windows 计划任务，自动跑 `pipeline.run`。
3. **云端免费自动更新（GitHub Actions + GitHub Pages）**：
   - 用户将仓库推送到 GitHub，并在仓库 Settings → Pages 选择 GitHub Actions 发布（可选在 Secrets 中配置 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`）。
   - `.github/workflows/daily-stories.yml` 每天北京时间 07:00（UTC 23:00）自动执行 `python -m pipeline.run`、提交更新的数据文件，并发布 `web/` 到 GitHub Pages；随后用户把 GitHub Pages 的 `https://<user>.github.io/<repo>/data/stories.json` 填进 `miniprogram/config.js`（并在小程序后台配好合法域名或开启开发工具不校验域名），双端即可全自动同步每日故事。

---

## 9. 留给实现阶段的决策

以下细节由实现阶段按最佳实践自行敲定，不改变产品形态：
- 维基百科与 B站接口的具体查询参数微调、HTML 实体清理与长文本截断策略。
- 9 篇首批精选故事与 20+ 兜底历史种子的具体篇目选择（需保证中外史均衡、时代跨越古今且史实准确）。
- 网页端与小程序端具体的像素间距、响应式断点与图标绘制细节（前提是严格遵循纯黑文字与零蓝色规则）。
- 单元测试用例的具体构造方式与 mock 夹具。
