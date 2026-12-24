(function () {
  "use strict";

  const STORAGE_KEYS = {
    bookmarks: "xm_bookmarks_v1",
    readIds: "xm_read_ids_v1",
    readDates: "xm_read_dates_v1",
    quizAnswers: "xm_quiz_answers_v1",
    fontSize: "xm_font_size_v1",
  };

  const FONT_SIZES = {
    sm: { label: "小", px: "15.5px" },
    md: { label: "中", px: "17px" },
    lg: { label: "大", px: "19.5px" },
  };

  const MODE_LABELS = {
    curated: "说书精编",
    llm: "说书人每日新编",
    template: "史料速览",
  };

  const state = {
    data: null,
    stories: [],
    latestDate: "",
    view: "today",
    currentStoryId: null,
    archiveSearch: "",
    archiveRegion: "all",
    archiveEra: "all",
    bookmarks: loadSet(STORAGE_KEYS.bookmarks),
    readIds: loadSet(STORAGE_KEYS.readIds),
    readDates: loadSet(STORAGE_KEYS.readDates),
    quizAnswers: loadObject(STORAGE_KEYS.quizAnswers),
    fontSize: localStorage.getItem(STORAGE_KEYS.fontSize) || "md",
  };

  const appRoot = document.getElementById("app-root");
  const footerUpdated = document.getElementById("footer-updated");
  const readProgressEl = document.getElementById("read-progress");

  function loadSet(key) {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      return new Set(Array.isArray(raw) ? raw : []);
    } catch (_) {
      return new Set();
    }
  }

  function saveSet(key, setObj) {
    try {
      localStorage.setItem(key, JSON.stringify(Array.from(setObj)));
    } catch (_) {}
  }

  function loadObject(key) {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "{}");
      return raw && typeof raw === "object" ? raw : {};
    } catch (_) {
      return {};
    }
  }

  function saveObject(key, obj) {
    try {
      localStorage.setItem(key, JSON.stringify(obj));
    } catch (_) {}
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatDateZh(isoDate) {
    if (!isoDate) return "";
    const parts = isoDate.split("-");
    if (parts.length !== 3) return isoDate;
    return `${parts[0]}年${Number(parts[1])}月${Number(parts[2])}日`;
  }

  function todayIso() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function applyFontSize(sizeKey) {
    const chosen = FONT_SIZES[sizeKey] ? sizeKey : "md";
    state.fontSize = chosen;
    document.documentElement.style.setProperty("--story-font-size", FONT_SIZES[chosen].px);
    try {
      localStorage.setItem(STORAGE_KEYS.fontSize, chosen);
    } catch (_) {}
  }

  function markAsRead(storyId) {
    if (!storyId) return;
    state.readIds.add(storyId);
    state.readDates.add(todayIso());
    saveSet(STORAGE_KEYS.readIds, state.readIds);
    saveSet(STORAGE_KEYS.readDates, state.readDates);
  }

  function toggleRead(storyId) {
    if (state.readIds.has(storyId)) {
      state.readIds.delete(storyId);
    } else {
      state.readIds.add(storyId);
      state.readDates.add(todayIso());
      saveSet(STORAGE_KEYS.readDates, state.readDates);
    }
    saveSet(STORAGE_KEYS.readIds, state.readIds);
  }

  function toggleBookmark(storyId) {
    if (state.bookmarks.has(storyId)) {
      state.bookmarks.delete(storyId);
    } else {
      state.bookmarks.add(storyId);
    }
    saveSet(STORAGE_KEYS.bookmarks, state.bookmarks);
  }

  function calcStreakDays() {
    const dates = Array.from(state.readDates).sort().reverse();
    if (!dates.length) return 0;
    let streak = 1;
    for (let i = 1; i < dates.length; i += 1) {
      const prev = new Date(`${dates[i - 1]}T00:00:00`);
      const curr = new Date(`${dates[i]}T00:00:00`);
      const diffDays = Math.round((prev - curr) / 86400000);
      if (diffDays === 1) {
        streak += 1;
      } else {
        break;
      }
    }
    return streak;
  }

  function updateNavHighlight() {
    const activeView = state.view === "detail" ? "today" : state.view;
    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.getAttribute("data-view") === activeView);
    });
  }

  function resolveCoverInfo(story) {
    const cover = (story && story.cover) || {};
    const toRel = (p) => {
      const raw = String(p || "").trim();
      if (!raw) return "";
      if (/^https?:\/\//i.test(raw) || raw.startsWith("./") || raw.startsWith("/")) return raw;
      return `./${raw}`;
    };
    const fallback = toRel(cover.fallback) || "./assets/covers/china-tang-song.jpg";
    const url = toRel(cover.url) || fallback;
    const isWiki = cover.kind === "wiki";
    return {
      url,
      fallback,
      caption: cover.caption || `醒木书场 · ${(story && story.era) || "历史"}风貌插画`,
      badge: isWiki ? "历史影像" : "书场插画",
    };
  }

  function renderStoryCard(story, showDate) {
    const isRead = state.readIds.has(story.id);
    const isSaved = state.bookmarks.has(story.id);
    const regionClass = story.region === "china" ? "is-china" : "is-world";
    const badgeClass = story.region === "china" ? "badge-china" : "badge-world";
    const cover = resolveCoverInfo(story);
    const tagsHtml = (story.tags || [])
      .slice(0, 3)
      .map((t) => `<span class="tag-chip">${escapeHtml(t)}</span>`)
      .join("");

    return `
      <article class="story-card story-card-illustrated ${regionClass}" data-open-story="${escapeHtml(story.id)}">
        <div class="story-card-cover">
          <img
            src="${escapeHtml(cover.url)}"
            alt="${escapeHtml(story.title)}"
            loading="lazy"
            data-fallback="${escapeHtml(cover.fallback)}"
          >
          <span class="cover-badge">${escapeHtml(cover.badge)}</span>
        </div>
        <div class="story-card-body">
          <div class="card-meta-row">
            <div class="meta-badges">
              <span class="badge ${badgeClass}">${escapeHtml(story.region_label)}</span>
              <span class="badge">${escapeHtml(story.era)} · ${escapeHtml(story.year_label)}</span>
              <span class="badge">约 ${story.read_minutes} 分钟</span>
              ${isRead ? '<span class="badge badge-read">已听毕</span>' : ""}
            </div>
            <span class="card-slot">${showDate ? escapeHtml(formatDateZh(story.date)) : `第 ${story.slot} 回`}</span>
          </div>

          <h3 class="card-title">${escapeHtml(story.title)}</h3>
          <p class="card-subtitle">${escapeHtml(story.subtitle)}</p>
          <p class="card-teaser">${escapeHtml(story.opening)}</p>

          <div class="card-footer">
            <div class="tag-list">${tagsHtml}</div>
            <div class="card-actions">
              <button
                type="button"
                class="icon-action-btn ${isSaved ? "is-active" : ""}"
                data-bookmark-btn="${escapeHtml(story.id)}"
              >${isSaved ? "已收藏" : "收藏"}</button>
              <span class="read-cta">落座听书 →</span>
            </div>
          </div>
        </div>
      </article>
    `;
  }

  function renderTodayView() {
    const todayStories = state.stories.filter((s) => s.date === state.latestDate);
    const readToday = todayStories.filter((s) => state.readIds.has(s.id)).length;
    const pct = todayStories.length ? Math.round((readToday / todayStories.length) * 100) : 0;

    const olderDates = Array.from(new Set(state.stories.map((s) => s.date)))
      .filter((d) => d !== state.latestDate)
      .slice(0, 2);
    const recentArchive = state.stories.filter((s) => olderDates.includes(s.date)).slice(0, 4);

    appRoot.innerHTML = `
      <section class="hero-banner hero-banner-illustrated">
        <div class="hero-visual">
          <img src="./assets/covers/hero-stage.jpg" alt="醒木书场卷首插画">
        </div>
        <div class="hero-content">
          <div class="hero-top">
            <span class="hero-kicker"><span class="kicker-dot"></span>今日开讲 · 中外史话</span>
            <span class="hero-date">${escapeHtml(formatDateZh(state.latestDate))}</span>
          </div>
          <h1 class="hero-title">醒木一拍，今日 ${todayStories.length} 回历史小故事已备好</h1>
          <p class="hero-lead">每篇三五分钟，先听一段有滋有味的真实史话，赏历史影像，再收一张史实速览卡，顺手答一题记牢脉络。</p>
          <div class="progress-row">
            <span class="progress-meta">今日听书进度：${readToday} / ${todayStories.length} 回</span>
            <div class="progress-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
              <div class="progress-fill" style="width: ${pct}%;"></div>
            </div>
          </div>
        </div>
      </section>

      <div class="section-heading">
        <h2>今日书场</h2>
        <button type="button" class="section-link" id="go-archive-btn">浏览全部 ${state.stories.length} 篇 →</button>
      </div>

      <section class="story-grid">
        ${
          todayStories.length
            ? todayStories.map((s) => renderStoryCard(s, false)).join("")
            : '<div class="state-box"><p class="state-title">今日暂未更新</p><p class="state-desc">可运行每日更新脚本拉取新故事。</p></div>'
        }
      </section>

      ${
        recentArchive.length
          ? `
        <div class="section-heading">
          <h2>前几回精选回看</h2>
          <button type="button" class="section-link" id="go-archive-btn-2">进入往期书单 →</button>
        </div>
        <section class="story-grid">
          ${recentArchive.map((s) => renderStoryCard(s, true)).join("")}
        </section>
      `
          : ""
      }
    `;

    const goArchive = () => navigateToView("archive");
    const btn1 = document.getElementById("go-archive-btn");
    const btn2 = document.getElementById("go-archive-btn-2");
    if (btn1) btn1.addEventListener("click", goArchive);
    if (btn2) btn2.addEventListener("click", goArchive);
    bindCardInteractions();
  }

  function renderArchiveView() {
    const eras = Array.from(new Set(state.stories.map((s) => s.era).filter(Boolean)));
    const q = state.archiveSearch.trim().toLowerCase();

    const filtered = state.stories.filter((s) => {
      if (state.archiveRegion !== "all" && s.region !== state.archiveRegion) return false;
      if (state.archiveEra !== "all" && s.era !== state.archiveEra) return false;
      if (q) {
        const hay = [
          s.title,
          s.subtitle,
          s.era,
          s.year_label,
          ...(s.tags || []),
          ...(s.fact_card?.figures || []),
          s.fact_card?.summary || "",
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const grouped = new Map();
    filtered.forEach((s) => {
      if (!grouped.has(s.date)) grouped.set(s.date, []);
      grouped.get(s.date).push(s);
    });

    let groupsHtml = "";
    if (!filtered.length) {
      groupsHtml = `
        <div class="state-box">
          <p class="state-title">未找到匹配的历史故事</p>
          <p class="state-desc">换个朝代、人物或关键词再试试。</p>
        </div>
      `;
    } else {
      grouped.forEach((list, dateStr) => {
        groupsHtml += `
          <div class="date-group-header">
            <span class="date-group-pill">${escapeHtml(formatDateZh(dateStr))}</span>
            <span class="date-group-line"></span>
          </div>
          <section class="story-grid">
            ${list.map((s) => renderStoryCard(s, false)).join("")}
          </section>
        `;
      });
    }

    appRoot.innerHTML = `
      <div class="section-heading" style="margin-top: 0;">
        <h2>往期书单（共 ${filtered.length} 篇）</h2>
      </div>

      <section class="filter-panel">
        <input
          type="search"
          id="archive-search-input"
          class="search-input"
          placeholder="搜索人物、朝代、事件或关键词（如：张骞、庞贝、宋朝、印刷）"
          value="${escapeHtml(state.archiveSearch)}"
        >

        <div class="filter-row">
          <span class="filter-label">范围：</span>
          <button type="button" class="pill-btn ${state.archiveRegion === "all" ? "is-active" : ""}" data-region="all">全部</button>
          <button type="button" class="pill-btn ${state.archiveRegion === "china" ? "is-active" : ""}" data-region="china">中国史</button>
          <button type="button" class="pill-btn ${state.archiveRegion === "world" ? "is-active" : ""}" data-region="world">世界史</button>
        </div>

        <div class="filter-row">
          <span class="filter-label">时代：</span>
          <button type="button" class="pill-btn ${state.archiveEra === "all" ? "is-active" : ""}" data-era="all">全部时代</button>
          ${eras
            .map(
              (era) =>
                `<button type="button" class="pill-btn ${state.archiveEra === era ? "is-active" : ""}" data-era="${escapeHtml(era)}">${escapeHtml(era)}</button>`
            )
            .join("")}
        </div>
      </section>

      ${groupsHtml}
    `;

    const searchInput = document.getElementById("archive-search-input");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        state.archiveSearch = e.target.value;
        renderArchiveView();
        const nextInput = document.getElementById("archive-search-input");
        if (nextInput) {
          nextInput.focus();
          nextInput.setSelectionRange(nextInput.value.length, nextInput.value.length);
        }
      });
    }

    appRoot.querySelectorAll("[data-region]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.archiveRegion = btn.getAttribute("data-region");
        renderArchiveView();
      });
    });

    appRoot.querySelectorAll("[data-era]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.archiveEra = btn.getAttribute("data-era");
        renderArchiveView();
      });
    });

    bindCardInteractions();
  }

  function renderProfileView() {
    const readStories = state.stories.filter((s) => state.readIds.has(s.id));
    const bookmarkedStories = state.stories.filter((s) => state.bookmarks.has(s.id));
    const chinaRead = readStories.filter((s) => s.region === "china").length;
    const worldRead = readStories.filter((s) => s.region === "world").length;
    const totalRead = readStories.length;
    const chinaPct = totalRead ? Math.round((chinaRead / totalRead) * 100) : 50;
    const worldPct = totalRead ? 100 - chinaPct : 50;

    appRoot.innerHTML = `
      <div class="section-heading" style="margin-top: 0;">
        <h2>听书手账与书签</h2>
      </div>

      <section class="stats-grid">
        <div class="stat-card">
          <div class="stat-value">${totalRead}</div>
          <div class="stat-label">累计听书（篇）</div>
        </div>
        <div class="stat-card">
          <div class="stat-value">${calcStreakDays()}</div>
          <div class="stat-label">连续打卡（天）</div>
        </div>
        <div class="stat-card">
          <div class="stat-value">${bookmarkedStories.length}</div>
          <div class="stat-label">收藏书签（篇）</div>
        </div>
      </section>

      <section class="ratio-card">
        <h3 class="ratio-title">中外历史涉猎分布</h3>
        <div class="ratio-bar" aria-label="中外历史阅读分布">
          <div class="ratio-china" style="width: ${chinaPct}%;"></div>
          <div class="ratio-world" style="width: ${worldPct}%;"></div>
        </div>
        <div class="ratio-legend">
          <span><span class="legend-swatch swatch-china"></span>中国史：${chinaRead} 篇（${totalRead ? chinaPct : 0}%）</span>
          <span><span class="legend-swatch swatch-world"></span>世界史：${worldRead} 篇（${totalRead ? worldPct : 0}%）</span>
        </div>
      </section>

      <div class="section-heading">
        <h2>我的收藏（${bookmarkedStories.length}）</h2>
      </div>
      <section class="story-grid">
        ${
          bookmarkedStories.length
            ? bookmarkedStories.map((s) => renderStoryCard(s, true)).join("")
            : '<div class="state-box"><p class="state-title">还没有收藏故事</p><p class="state-desc">读到喜欢的历史故事，点一下“收藏”就能收进这里随时重温。</p></div>'
        }
      </section>

      <div class="section-heading">
        <h2>最近已听（${readStories.length}）</h2>
      </div>
      <section class="story-grid">
        ${
          readStories.length
            ? readStories.map((s) => renderStoryCard(s, true)).join("")
            : '<div class="state-box"><p class="state-title">暂未留下听书记录</p><p class="state-desc">去今日书场听完第一回故事，系统会自动为你记录打卡。</p></div>'
        }
      </section>
    `;

    bindCardInteractions();
  }

  function renderDetailView(storyId) {
    const idx = state.stories.findIndex((s) => s.id === storyId);
    const story = idx >= 0 ? state.stories[idx] : null;
    if (!story) {
      appRoot.innerHTML = `
        <div class="state-box">
          <p class="state-title">未找到这一回故事</p>
          <p class="state-desc"><button type="button" class="section-link" id="back-home-fallback">返回今日书场</button></p>
        </div>
      `;
      const btn = document.getElementById("back-home-fallback");
      if (btn) btn.addEventListener("click", () => navigateToView("today"));
      return;
    }

    const isSaved = state.bookmarks.has(story.id);
    const isRead = state.readIds.has(story.id);
    const selectedQuiz = state.quizAnswers[story.id];
    const hasAnswered = typeof selectedQuiz === "number";
    const badgeClass = story.region === "china" ? "badge-china" : "badge-world";
    const modeText = MODE_LABELS[story.generation_mode] || "史料整理";
    const cover = resolveCoverInfo(story);
    const prevStory = idx > 0 ? state.stories[idx - 1] : null;
    const nextStory = idx < state.stories.length - 1 ? state.stories[idx + 1] : null;

    const quizOptionsHtml = (story.quiz?.options || [])
      .map((opt, optIdx) => {
        let cls = "quiz-option";
        if (hasAnswered) {
          if (optIdx === story.quiz.answer_index) cls += " is-correct";
          else if (optIdx === selectedQuiz) cls += " is-wrong";
        }
        const prefix = String.fromCharCode(65 + optIdx);
        return `
          <button type="button" class="${cls}" data-quiz-opt="${optIdx}">
            ${prefix}. ${escapeHtml(opt)}
          </button>
        `;
      })
      .join("");

    const quizCorrect = hasAnswered && selectedQuiz === story.quiz.answer_index;
    const quizFeedbackHtml = hasAnswered
      ? `
        <div class="quiz-feedback ${quizCorrect ? "is-correct" : "is-wrong"}">
          <strong>${quizCorrect ? "答对了！记性真好：" : "差一点儿，记下这个要点："}</strong>
          ${escapeHtml(story.quiz.explanation)}
        </div>
      `
      : "";

    appRoot.innerHTML = `
      <div class="reader-toolbar">
        <div class="toolbar-group">
          <button type="button" class="icon-action-btn" id="detail-back-btn">← 返回书场</button>
        </div>
        <div class="toolbar-group">
          <div class="font-toggle" aria-label="字号调节">
            ${Object.keys(FONT_SIZES)
              .map(
                (key) =>
                  `<button type="button" class="font-btn ${state.fontSize === key ? "is-active" : ""}" data-font="${key}">${FONT_SIZES[key].label}</button>`
              )
              .join("")}
          </div>
          <button type="button" class="icon-action-btn ${isSaved ? "is-active" : ""}" id="detail-bookmark-btn">
            ${isSaved ? "已收藏" : "收藏"}
          </button>
          <button type="button" class="icon-action-btn ${isRead ? "is-active" : ""}" id="detail-read-btn">
            ${isRead ? "已听毕 ✓" : "标为已听"}
          </button>
        </div>
      </div>

      <article class="article-shell">
        <div class="meta-badges">
          <span class="badge ${badgeClass}">${escapeHtml(story.region_label)}</span>
          <span class="badge">${escapeHtml(story.era)} · ${escapeHtml(story.year_label)}</span>
          <span class="badge">${escapeHtml(formatDateZh(story.date))} · 第 ${story.slot} 回</span>
          <span class="badge">约 ${story.read_minutes} 分钟</span>
          <span class="badge">${escapeHtml(modeText)}</span>
        </div>

        <h1 class="article-title">${escapeHtml(story.title)}</h1>
        <p class="article-subtitle">${escapeHtml(story.subtitle)}</p>

        <figure class="article-cover">
          <img
            src="${escapeHtml(cover.url)}"
            alt="${escapeHtml(story.title)}"
            data-fallback="${escapeHtml(cover.fallback)}"
          >
          <figcaption class="article-cover-caption">
            <span class="article-cover-tag">${escapeHtml(cover.badge)}</span>
            <span>${escapeHtml(cover.caption)}</span>
          </figcaption>
        </figure>

        <blockquote class="story-opening">${escapeHtml(story.opening)}</blockquote>

        <div class="story-body">
          ${(story.paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join("")}
        </div>

        <div class="story-ending">${escapeHtml(story.ending)}</div>

        <section class="fact-card" aria-label="史实速览卡">
          <div class="fact-header">
            <h3>史实速览卡</h3>
            <span class="badge">客观史料对照</span>
          </div>
          <div class="fact-grid">
            <div class="fact-item">
              <strong>时间</strong>
              ${escapeHtml(story.fact_card?.time)}
            </div>
            <div class="fact-item">
              <strong>地点</strong>
              ${escapeHtml(story.fact_card?.location)}
            </div>
            <div class="fact-item" style="grid-column: 1 / -1;">
              <strong>关键人物</strong>
              ${escapeHtml((story.fact_card?.figures || []).join("、"))}
            </div>
          </div>
          <div class="fact-summary">
            <strong>史实摘要：</strong>${escapeHtml(story.fact_card?.summary)}
          </div>
          <div class="fact-takeaway">
            <strong>记住这一条：</strong>${escapeHtml(story.fact_card?.takeaway)}
          </div>
          <ul class="source-list">
            ${(story.sources || [])
              .map(
                (src) => `
              <li>
                [${escapeHtml(src.platform)}]
                <a href="${escapeHtml(src.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.title)}</a>
              </li>
            `
              )
              .join("")}
          </ul>
        </section>

        <section class="quiz-box" aria-label="听书小考">
          <h3>听书小考 · 随堂巩固</h3>
          <p class="quiz-question">${escapeHtml(story.quiz?.question)}</p>
          <div class="quiz-options">${quizOptionsHtml}</div>
          ${quizFeedbackHtml}
        </section>
      </article>

      <div class="article-nav">
        ${
          prevStory
            ? `<button type="button" class="article-nav-btn" data-jump-story="${escapeHtml(prevStory.id)}">
                <span class="article-nav-label">← 上一回</span>
                <span class="article-nav-title">${escapeHtml(prevStory.title)}</span>
              </button>`
            : "<div></div>"
        }
        ${
          nextStory
            ? `<button type="button" class="article-nav-btn" data-jump-story="${escapeHtml(nextStory.id)}">
                <span class="article-nav-label">下一回 →</span>
                <span class="article-nav-title">${escapeHtml(nextStory.title)}</span>
              </button>`
            : "<div></div>"
        }
      </div>
    `;

    document.getElementById("detail-back-btn").addEventListener("click", () => {
      navigateToView("today");
    });

    document.getElementById("detail-bookmark-btn").addEventListener("click", () => {
      toggleBookmark(story.id);
      renderDetailView(story.id);
    });

    document.getElementById("detail-read-btn").addEventListener("click", () => {
      toggleRead(story.id);
      renderDetailView(story.id);
    });

    appRoot.querySelectorAll("[data-font]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyFontSize(btn.getAttribute("data-font"));
        renderDetailView(story.id);
      });
    });

    appRoot.querySelectorAll("[data-quiz-opt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const chosen = Number(btn.getAttribute("data-quiz-opt"));
        state.quizAnswers[story.id] = chosen;
        saveObject(STORAGE_KEYS.quizAnswers, state.quizAnswers);
        markAsRead(story.id);
        renderDetailView(story.id);
      });
    });

    appRoot.querySelectorAll("[data-jump-story]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openStory(btn.getAttribute("data-jump-story"));
      });
    });

    bindImageFallbacks();
  }

  function bindImageFallbacks() {
    appRoot.querySelectorAll("img[data-fallback]").forEach((img) => {
      img.addEventListener("error", () => {
        const fb = img.getAttribute("data-fallback");
        if (fb && img.getAttribute("src") !== fb) {
          img.setAttribute("src", fb);
        }
      });
    });
  }

  function bindCardInteractions() {
    bindImageFallbacks();
    appRoot.querySelectorAll("[data-bookmark-btn]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = btn.getAttribute("data-bookmark-btn");
        toggleBookmark(id);
        renderCurrentView();
      });
    });

    appRoot.querySelectorAll("[data-open-story]").forEach((card) => {
      card.addEventListener("click", () => {
        openStory(card.getAttribute("data-open-story"));
      });
    });
  }

  function navigateToView(viewName) {
    state.view = viewName;
    state.currentStoryId = null;
    if (window.location.hash !== `#${viewName}`) {
      window.location.hash = `#${viewName}`;
    }
    renderCurrentView();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openStory(storyId) {
    state.view = "detail";
    state.currentStoryId = storyId;
    const targetHash = `#story/${encodeURIComponent(storyId)}`;
    if (window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }
    renderCurrentView();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderCurrentView() {
    updateNavHighlight();
    if (readProgressEl) readProgressEl.style.width = "0";
    if (state.view === "archive") {
      renderArchiveView();
    } else if (state.view === "profile") {
      renderProfileView();
    } else if (state.view === "detail") {
      renderDetailView(state.currentStoryId);
    } else {
      renderTodayView();
    }
  }

  function syncFromHash() {
    const hash = window.location.hash || "#today";
    if (hash.startsWith("#story/")) {
      const id = decodeURIComponent(hash.slice("#story/".length));
      state.view = "detail";
      state.currentStoryId = id;
    } else if (hash === "#archive") {
      state.view = "archive";
    } else if (hash === "#profile") {
      state.view = "profile";
    } else {
      state.view = "today";
    }
    renderCurrentView();
  }

  function bindGlobalEvents() {
    document.getElementById("brand-home").addEventListener("click", () => navigateToView("today"));
    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => navigateToView(btn.getAttribute("data-view")));
    });
    window.addEventListener("hashchange", syncFromHash);
    window.addEventListener("scroll", () => {
      if (state.view !== "detail" || !readProgressEl) return;
      const doc = document.documentElement;
      const scrollable = doc.scrollHeight - doc.clientHeight;
      const ratio = scrollable > 0 ? Math.min(100, Math.max(0, (window.scrollY / scrollable) * 100)) : 0;
      readProgressEl.style.width = `${ratio}%`;
    });
  }

  async function bootstrap() {
    applyFontSize(state.fontSize);
    bindGlobalEvents();
    try {
      const resp = await fetch("./data/stories.json", { cache: "no-cache" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const payload = await resp.json();
      state.data = payload;
      state.stories = Array.isArray(payload.stories) ? payload.stories : [];
      state.latestDate = payload.latest_date || (state.stories[0] ? state.stories[0].date : "");
      if (footerUpdated && payload.updated_at) {
        footerUpdated.textContent = `最近更新：${payload.updated_at.replace("T", " ").slice(0, 16)}`;
      }
      syncFromHash();
    } catch (err) {
      appRoot.innerHTML = `
        <div class="state-box">
          <p class="state-title">书单加载失败</p>
          <p class="state-desc">请通过本地服务脚本（<code>.\\scripts\\serve-web.ps1</code>）打开网站，而非直接双击本地 HTML 文件。错误信息：${escapeHtml(err.message)}</p>
        </div>
      `;
    }
  }

  bootstrap();
})();
