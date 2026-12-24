const store = require("../../utils/store.js");

Page({
  data: {
    allStories: [],
    filteredStories: [],
    keyword: "",
    region: "all",
    era: "all",
    eras: []
  },

  onShow() {
    store.loadStories(false).then((payload) => {
      const eras = Array.from(new Set(payload.stories.map((s) => s.era).filter(Boolean)));
      this.setData({
        allStories: payload.stories,
        eras
      });
      this.applyFilters();
    });
  },

  applyFilters() {
    const readSet = new Set(store.getReadIds());
    const bookmarkSet = new Set(store.getBookmarks());
    const q = (this.data.keyword || "").trim().toLowerCase();
    const { region, era } = this.data;

    const filtered = this.data.allStories
      .filter((s) => {
        if (region !== "all" && s.region !== region) return false;
        if (era !== "all" && s.era !== era) return false;
        if (q) {
          const hay = [
            s.title,
            s.subtitle,
            s.era,
            s.year_label,
            (s.tags || []).join(" "),
            ((s.fact_card && s.fact_card.figures) || []).join(" "),
            (s.fact_card && s.fact_card.summary) || ""
          ]
            .join(" ")
            .toLowerCase();
          if (hay.indexOf(q) === -1) return false;
        }
        return true;
      })
      .map((s) =>
        Object.assign({}, s, store.resolveCover(s), {
          dateZh: store.formatDateZh(s.date),
          isRead: readSet.has(s.id),
          isBookmarked: bookmarkSet.has(s.id)
        })
      );

    this.setData({ filteredStories: filtered });
  },

  onSearchInput(e) {
    this.setData({ keyword: e.detail.value || "" });
    this.applyFilters();
  },

  onSelectRegion(e) {
    this.setData({ region: e.currentTarget.dataset.region });
    this.applyFilters();
  },

  onSelectEra(e) {
    this.setData({ era: e.currentTarget.dataset.era });
    this.applyFilters();
  },

  onOpenStory(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/detail/detail?id=${encodeURIComponent(id)}`
    });
  },

  onCoverError(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const list = this.data.filteredStories;
    if (!Array.isArray(list) || !list[idx]) return;
    const item = list[idx];
    if (item.coverUrl === item.coverFallback) return;
    this.setData({
      [`filteredStories[${idx}].coverUrl`]: item.coverFallback
    });
  },

  onToggleBookmark(e) {
    store.toggleBookmark(e.currentTarget.dataset.id);
    this.applyFilters();
  }
});
