const store = require("../../utils/store.js");

Page({
  data: {
    readCount: 0,
    streakDays: 0,
    bookmarkCount: 0,
    chinaRead: 0,
    worldRead: 0,
    chinaPct: 50,
    worldPct: 50,
    bookmarkedStories: [],
    readStories: []
  },

  onShow() {
    store.loadStories(false).then((payload) => {
      const readSet = new Set(store.getReadIds());
      const bookmarkSet = new Set(store.getBookmarks());
      const decorate = (s) =>
        Object.assign({}, s, {
          dateZh: store.formatDateZh(s.date),
          isRead: readSet.has(s.id),
          isBookmarked: bookmarkSet.has(s.id)
        });

      const readStories = payload.stories.filter((s) => readSet.has(s.id)).map(decorate);
      const bookmarkedStories = payload.stories.filter((s) => bookmarkSet.has(s.id)).map(decorate);
      const chinaRead = readStories.filter((s) => s.region === "china").length;
      const worldRead = readStories.filter((s) => s.region === "world").length;
      const totalRead = readStories.length;
      const chinaPct = totalRead ? Math.round((chinaRead / totalRead) * 100) : 50;
      const worldPct = totalRead ? 100 - chinaPct : 50;

      this.setData({
        readCount: totalRead,
        streakDays: store.getStreakDays(),
        bookmarkCount: bookmarkedStories.length,
        chinaRead,
        worldRead,
        chinaPct,
        worldPct,
        bookmarkedStories,
        readStories
      });
    });
  },

  onOpenStory(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/detail/detail?id=${encodeURIComponent(id)}`
    });
  },

  onToggleBookmark(e) {
    store.toggleBookmark(e.currentTarget.dataset.id);
    this.onShow();
  }
});
