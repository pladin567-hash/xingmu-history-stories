// 「醒木书场」微信小程序数据源配置
// 1. 默认 remoteDataUrl 留空：直接读取本地自动同步的 data/stories-bundle.js，零配置立即可在微信开发者工具预览。
// 2. 配置 GitHub Pages 或自有 HTTPS 托管后，填入形如：
//    "https://<你的GitHub用户名>.github.io/<仓库名>/data/stories.json"
//    小程序将自动拉取每日最新更新，断网时无缝回退至缓存与离线包。

module.exports = {
  remoteDataUrl: "https://pladin567-hash.github.io/xingmu-history-stories/data/stories.json",
  requestTimeoutMs: 6000
};
