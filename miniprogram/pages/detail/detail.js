const store = require("../../utils/store.js");

const FONT_MAP = {
  sm: 29,
  md: 33,
  lg: 38
};

Page({
  data: {
    story: null,
    dateZh: "",
    figuresText: "",
    coverUrl: "",
    coverFallback: "",
    coverCaption: "",
    coverBadge: "",
    isBookmarked: false,
    isRead: false,
    fontSizeKey: "md",
    fontSizeRpx: 33,
    selectedQuiz: -1,
    quizCorrect: false,
    optionLetters: ["A", "B", "C", "D"]
  },

  onLoad(options) {
    const storyId = decodeURIComponent(options.id || "");
    store.loadStories(false).then(() => {
      const story = store.getStoryById(storyId);
      if (!story) return;
      const fontSizeKey = store.getFontSize();
      const selectedQuiz = store.getQuizAnswer(story.id);
      const quizCorrect =
        selectedQuiz >= 0 && story.quiz && selectedQuiz === story.quiz.answer_index;
      const cover = store.resolveCover(story);

      this.setData({
        story,
        dateZh: store.formatDateZh(story.date),
        figuresText: ((story.fact_card && story.fact_card.figures) || []).join("、"),
        coverUrl: cover.coverUrl,
        coverFallback: cover.coverFallback,
        coverCaption: cover.coverCaption,
        coverBadge: cover.coverBadge,
        isBookmarked: store.getBookmarks().indexOf(story.id) >= 0,
        isRead: store.getReadIds().indexOf(story.id) >= 0,
        fontSizeKey,
        fontSizeRpx: FONT_MAP[fontSizeKey] || 33,
        selectedQuiz,
        quizCorrect
      });

      wx.setNavigationBarTitle({
        title: `${story.region_label} · ${story.era}`
      });
    });
  },

  onSetFont(e) {
    const key = e.currentTarget.dataset.size;
    if (!FONT_MAP[key]) return;
    store.setFontSize(key);
    this.setData({
      fontSizeKey: key,
      fontSizeRpx: FONT_MAP[key]
    });
  },

  onToggleBookmark() {
    if (!this.data.story) return;
    const list = store.toggleBookmark(this.data.story.id);
    this.setData({ isBookmarked: list.indexOf(this.data.story.id) >= 0 });
  },

  onToggleRead() {
    if (!this.data.story) return;
    const list = store.toggleRead(this.data.story.id);
    this.setData({ isRead: list.indexOf(this.data.story.id) >= 0 });
  },

  onAnswerQuiz(e) {
    const story = this.data.story;
    if (!story || !story.quiz) return;
    const idx = Number(e.currentTarget.dataset.index);
    store.saveQuizAnswer(story.id, idx);
    this.setData({
      selectedQuiz: idx,
      quizCorrect: idx === story.quiz.answer_index,
      isRead: true
    });
  },

  onCoverError() {
    if (!this.data.coverFallback || this.data.coverUrl === this.data.coverFallback) return;
    this.setData({
      coverUrl: this.data.coverFallback,
      coverBadge: "书场插画"
    });
  },

  onPreviewCover() {
    if (!this.data.coverUrl) return;
    wx.previewImage({
      current: this.data.coverUrl,
      urls: [this.data.coverUrl]
    });
  },

  onCopySource(e) {
    const url = e.currentTarget.dataset.url;
    if (!url) return;
    wx.setClipboardData({
      data: url,
      success() {
        wx.showToast({ title: "出处链接已复制", icon: "none" });
      }
    });
  },

  onShareAppMessage() {
    const story = this.data.story;
    if (!story) {
      return {
        title: "醒木书场 · 每日中外历史小故事",
        path: "/pages/today/today"
      };
    }
    return {
      title: story.title,
      path: `/pages/detail/detail?id=${encodeURIComponent(story.id)}`,
      imageUrl: this.data.coverUrl || undefined
    };
  }
});
