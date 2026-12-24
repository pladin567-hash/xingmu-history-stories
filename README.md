# 醒木书场 · 每日历史小故事（网站 + 微信小程序）

以“说书人”口吻每日推送 **2–3 篇中外历史小故事**，每篇 3–5 分钟读完，附带 **史实速览卡（时间 / 地点 / 关键人物 / 出处链接）** 与 **1 道随堂记忆小考**。

- **零额外本地环境依赖**：Python 3.13 纯标准库编写，无需 `pip install`，无需 Node.js。
- **双端共用一套数据**：一次采集生成，自动同步至 `data/stories.json`、`web/data/stories.json`（移动端自适应网站）与 `miniprogram/data/stories-bundle.js`（原生微信小程序）。
- **无 API Key 开箱即用，接大模型更生动**：已内置 18 篇精编中外说书故事（首批初始化 3 天共 9 篇开箱可读），同时支持维基百科“历史上的今天”、B站公开历史科普话题、海外历史 RSS 订阅，以及任意 OpenAI 兼容大模型 API 自动改写。

---

## 一、10 秒打开网站预览

在 PowerShell 中进入项目目录运行：

```powershell
.\scripts\serve-web.ps1
```

随后在电脑或同一局域网手机浏览器打开：`http://127.0.0.1:8080`

功能一览：
- **今日书场**：当日 2–3 篇中外混搭历史故事 + 今日听书进度条 + 前几回精选回看。
- **往期书单**：支持关键词搜索、中国史/世界史切换、按朝代/时代筛选。
- **正本听书页**：醒木开场 → 分段说书正文 → 点睛收尾 → **史实速览卡与出处链接** → **听书小考互动答题**，支持小/中/大字号切换与阅读进度条。
- **我的书签**：累计听书数、连续打卡天数、中外历史阅读占比条、收藏书单与已听记录（本地存储免登录）。

---

## 二、导入微信小程序预览与上线

1. 下载并打开 **微信开发者工具**。
2. 选择「导入项目」，项目目录指向本仓库下的 `miniprogram` 文件夹（如 `c:\自制网站\miniprogram`）。
3. 首次体验可直接使用「测试号」登录，无需配置域名即可预览全部 4 个页面（今日书场 / 往期书单 / 我的书签 / 故事详情），因为工具已自动把最新 30 篇故事同步进了 `miniprogram/data/stories-bundle.js`。
4. **连接云端每日自动更新（推荐）**：
   - 将仓库推送到 GitHub，并在仓库 `Settings -> Pages -> Source` 选择 **GitHub Actions**。
   - 发布完成后，将你的静态数据地址填入 `miniprogram/config.js`：
     ```js
     module.exports = {
       remoteDataUrl: "https://<你的GitHub用户名>.github.io/<仓库名>/data/stories.json",
       requestTimeoutMs: 6000
     };
     ```
   - 正式版小程序上线时，按微信公众平台要求在「开发管理 → 服务器域名 → request合法域名」配置合法 HTTPS 域名（或将 `data/stories.json` 同步到微信云存储）。

---

## 三、每日自动更新配置

### 方式 1：GitHub Actions 免费云端定时（推荐，电脑关机也更新）
仓库已内置 `.github/workflows/daily-stories.yml`：
- 每天 **北京时间 07:00** 自动抓取多源历史素材、生成 3 篇新故事、提交更新并重新发布网页。
- 可随时在 GitHub 仓库的 `Actions -> Daily History Storyteller -> Run workflow` 手动触发。

### 方式 2：Windows 本机一键更新 & 每日定时任务
- **手动立即更新今日故事**：
  ```powershell
  .\scripts\run-daily.ps1 -Count 3
  ```
- **注册每天早上 07:30 自动运行（Windows 计划任务）**：
  ```powershell
  .\scripts\register-windows-task.ps1 -Time "07:30" -Count 3
  ```
- 如需取消本机定时任务：
  ```powershell
  .\scripts\register-windows-task.ps1 -Unregister
  ```

---

## 四、可选：接入大模型 API 实现全自动“说书人改写”

不配置任何 API Key 时，程序也能稳定运行（优先使用内置 18 篇精编长文，用完后自动抓取维基/B站公开史料做无虚构说书速览）。

如果你想让每天从维基百科、B站热点、海外历史 RSS 抓来的新鲜选题都自动改写成 **800–1200 字地道中文说书体**，只需配置 3 个环境变量（或在 GitHub 仓库 `Settings -> Secrets and variables -> Actions` 添加同名 Secret）：

### 方式 A：接 Google Gemini API（最省心，仅需 1 个 Secret）
只需配置 `GEMINI_API_KEY`，系统会自动走 Google 官方 OpenAI 兼容接口并默认选用高额度模型 `gemini-2.5-flash-lite`（每天仅调用约 3 次，几乎不占免费额度）：

| 变量名 | 说明 |
| :--- | :--- |
| `GEMINI_API_KEY` | 在 Google AI Studio 申请的 API Key（建议新建独立 Project 避免与其他网站共享配额） |
| `LLM_MODEL`（可选） | 默认 `gemini-2.5-flash-lite`，也可改为 `gemini-2.5-flash` |

### 方式 B：接其他 OpenAI 兼容模型（DeepSeek / 通义 / Kimi / OpenAI）
配置以下 3 个环境变量（或在 GitHub 仓库 `Settings -> Secrets and variables -> Actions` 添加同名 Secret）：

| 变量名 | 说明 | DeepSeek 示例 |
| :--- | :--- | :--- |
| `LLM_API_KEY` | 你的 API Key | `sk-xxxx` |
| `LLM_BASE_URL` | OpenAI 兼容接口地址 | `https://api.deepseek.com/v1` |
| `LLM_MODEL` | 模型名称 | `deepseek-chat` |

自定义 RSS 历史源（可选，逗号分隔）：`HISTORY_RSS_URLS`

---

## 五、常用开发与测试命令

```powershell
# 运行全部单元测试、Schema 校验与零蓝色视觉审计
python -m unittest discover -s tests -v

# 离线测试生成某日 3 篇故事
python -m pipeline.run --date 2026-12-25 --count 3 --offline

# 重新生成微信小程序 TabBar 图标
python scripts/generate-icons.py
```
