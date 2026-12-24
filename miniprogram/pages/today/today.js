const store = require("../../utils/store.js");

Page({
  data: {
    heroCover: store.DEFAULT_HERO_COVER,
    latestDateZh: "",
    sourceLabel: "",
    todayStories: [],
    recentStories: [],
    readCountToday: 0,
    progressPct: 0,
    totalCount: 0
  },

  onShow() {
    this.refreshData(false);
  },

  onPullDownRefresh() {
    this.refreshData(true).then(() => {
      wx.stopPullDownRefresh();
    });
  },

  refreshData(force) {
    return store.loadStories(force).then((payload) => {
      const readSet = new Set(store.getReadIds());
      const bookmarkSet = new Set(store.getBookmarks());
      const decorate = (s) =>
        Object.assign({}, s, store.resolveCover(s), {
          dateZh: store.formatDateZh(s.date),
          isRead: readSet.has(s.id),
          isBookmarked: bookmarkSet.has(s.id)
        });

      const todayStories = payload.stories
        .filter((s) => s.date === payload.latestDate)
        .map(decorate);
      const recentStories = payload.stories
        .filter((s) => s.date !== payload.latestDate)
        .slice(0, 4)
        .map(decorate);
      const readCountToday = todayStories.filter((s) => s.isRead).length;
      const progressPct = todayStories.length
        ? Math.round((readCountToday / todayStories.length) * 100)
        : 0;

      this.setData({
        latestDateZh: store.formatDateZh(payload.latestDate),
        sourceLabel: payload.sourceLabel,
        todayStories,
        recentStories,
        readCountToday,
        progressPct,
        totalCount: payload.stories.length
      });
    });
  },

  onOpenStory(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    wx.navigateTo({
      url: `/pages/detail/detail?id=${encodeURIComponent(id)}`
    });
  },

  onToggleBookmark(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    store.toggleBookmark(id);
    this.refreshData(false);
  },

  onCoverError(e) {
    const listKey = e.currentTarget.dataset.list;
    const idx = Number(e.currentTarget.dataset.index);
    const list = this.data[listKey];
    if (!Array.isArray(list) || !list[idx]) return;
    const item = list[idx];
    if (item.coverUrl === item.coverFallback) return;
    this.setData({
      [`${listKey}[${idx}].coverUrl`]: item.coverFallback,
      [`${listKey}[${idx}].coverBadge`]: "书场插画"
    });
  },

  onGoArchive() {
    wx.switchTab({
      url: "/pages/archive/archive"
    });
  },

  onShareAppMessage() {
    return {
      title: "醒木书场 · 每日中外历史小故事",
      path: "/pages/today/today",
      imageUrl: this.data.heroCover
    };
  }
});
