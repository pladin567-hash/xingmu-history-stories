const store = require("../../utils/store.js");

Page({
  data: {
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
        Object.assign({}, s, {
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

  onGoArchive() {
    wx.switchTab({
      url: "/pages/archive/archive"
    });
  }
});
