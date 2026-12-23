const config = require("../config.js");
const bundledData = require("../data/stories-bundle.js");

const KEYS = {
  cache: "xm_mp_stories_cache_v1",
  bookmarks: "xm_mp_bookmarks_v1",
  readIds: "xm_mp_read_ids_v1",
  readDates: "xm_mp_read_dates_v1",
  quizAnswers: "xm_mp_quiz_answers_v1",
  fontSize: "xm_mp_font_size_v1"
};

let memoryPayload = null;

function readStorage(key, fallback) {
  try {
    const val = wx.getStorageSync(key);
    return val === "" || val === undefined || val === null ? fallback : val;
  } catch (_) {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    wx.setStorageSync(key, value);
  } catch (_) {}
}

function normalizePayload(payload, sourceLabel) {
  const stories = Array.isArray(payload && payload.stories) ? payload.stories : [];
  const latestDate = (payload && payload.latest_date) || (stories[0] ? stories[0].date : "");
  return {
    stories,
    latestDate,
    updatedAt: (payload && payload.updated_at) || "",
    sourceLabel
  };
}

function loadStories(forceRefresh) {
  if (memoryPayload && !forceRefresh) {
    return Promise.resolve(memoryPayload);
  }

  const fallbackCached = readStorage(KEYS.cache, null);
  const localBest =
    fallbackCached && Array.isArray(fallbackCached.stories) && fallbackCached.stories.length
      ? normalizePayload(fallbackCached, "本地缓存")
      : normalizePayload(bundledData, "离线内置书单");

  const url = (config.remoteDataUrl || "").trim();
  if (!url) {
    memoryPayload = normalizePayload(bundledData, "内置同步书单");
    return Promise.resolve(memoryPayload);
  }

  return new Promise((resolve) => {
    wx.request({
      url,
      method: "GET",
      timeout: config.requestTimeoutMs || 6000,
      success(res) {
        if (res.statusCode === 200 && res.data && Array.isArray(res.data.stories)) {
          writeStorage(KEYS.cache, res.data);
          memoryPayload = normalizePayload(res.data, "云端每日更新");
          resolve(memoryPayload);
        } else {
          memoryPayload = localBest;
          resolve(memoryPayload);
        }
      },
      fail() {
        memoryPayload = localBest;
        resolve(memoryPayload);
      }
    });
  });
}

function getStoryById(storyId) {
  const list =
    (memoryPayload && memoryPayload.stories) ||
    (bundledData && bundledData.stories) ||
    [];
  return list.find((s) => s.id === storyId) || null;
}

function todayIso() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function formatDateZh(isoDate) {
  if (!isoDate) return "";
  const parts = String(isoDate).split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[0]}年${Number(parts[1])}月${Number(parts[2])}日`;
}

function getBookmarks() {
  return readStorage(KEYS.bookmarks, []);
}

function toggleBookmark(storyId) {
  const list = getBookmarks();
  const idx = list.indexOf(storyId);
  if (idx >= 0) {
    list.splice(idx, 1);
  } else {
    list.push(storyId);
  }
  writeStorage(KEYS.bookmarks, list);
  return list;
}

function getReadIds() {
  return readStorage(KEYS.readIds, []);
}

function markRead(storyId) {
  const list = getReadIds();
  if (list.indexOf(storyId) < 0) {
    list.push(storyId);
    writeStorage(KEYS.readIds, list);
  }
  const dates = readStorage(KEYS.readDates, []);
  const today = todayIso();
  if (dates.indexOf(today) < 0) {
    dates.push(today);
    writeStorage(KEYS.readDates, dates);
  }
  return list;
}

function toggleRead(storyId) {
  const list = getReadIds();
  const idx = list.indexOf(storyId);
  if (idx >= 0) {
    list.splice(idx, 1);
    writeStorage(KEYS.readIds, list);
  } else {
    return markRead(storyId);
  }
  return list;
}

function getStreakDays() {
  const dates = readStorage(KEYS.readDates, []).slice().sort().reverse();
  if (!dates.length) return 0;
  let streak = 1;
  for (let i = 1; i < dates.length; i += 1) {
    const prev = new Date(`${dates[i - 1]}T00:00:00`);
    const curr = new Date(`${dates[i]}T00:00:00`);
    const diff = Math.round((prev - curr) / 86400000);
    if (diff === 1) {
      streak += 1;
    } else {
      break;
    }
  }
  return streak;
}

function getQuizAnswer(storyId) {
  const map = readStorage(KEYS.quizAnswers, {});
  return typeof map[storyId] === "number" ? map[storyId] : -1;
}

function saveQuizAnswer(storyId, optionIndex) {
  const map = readStorage(KEYS.quizAnswers, {});
  map[storyId] = optionIndex;
  writeStorage(KEYS.quizAnswers, map);
  markRead(storyId);
}

function getFontSize() {
  return readStorage(KEYS.fontSize, "md");
}

function setFontSize(sizeKey) {
  writeStorage(KEYS.fontSize, sizeKey);
}

module.exports = {
  loadStories,
  getStoryById,
  formatDateZh,
  getBookmarks,
  toggleBookmark,
  getReadIds,
  markRead,
  toggleRead,
  getStreakDays,
  getQuizAnswer,
  saveQuizAnswer,
  getFontSize,
  setFontSize
};
