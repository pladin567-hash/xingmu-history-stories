# 「醒木书场」每日历史小故事 Implementation Plan

**Goal:** Build a zero-dependency Python 3.13 daily history collection & storyteller generation pipeline, a shared static JSON data hub, a responsive mobile-first Web app (`web/`), a ready-to-import native WeChat Mini Program (`miniprogram/`), and dual scheduling (GitHub Actions + Windows Task Scheduler).

**Architecture:** Python standard library modules collect candidate historical topics from Chinese Wikipedia "On This Day", Bilibili public history endpoints, configurable RSS/Atom feeds, and an embedded high-quality curated Chinese & World history bank; a selector enforces daily 2–3 story counts, deduplication, and China/World balance; a storyteller generator supports both OpenAI-compatible LLM rewriting (`LLM_API_KEY`) and zero-key structured fallback; a publisher writes canonical `data/` JSON and syncs `web/data/stories.json` and `miniprogram/data/stories-bundle.js`.

**Tech Stack:** Python 3.13 stdlib (`urllib`, `json`, `xml.etree.ElementTree`, `html.parser`, `http.server`, `unittest`, `zlib`), HTML5/CSS3/ES6 JS, Native WeChat Mini Program (WXML/WXSS/JS), PowerShell 5.1, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-24-daily-history-storyteller-design.md`

## Global Constraints
- Python 3.13 standard library ONLY (no third-party pip packages).
- Zero Node.js / npm build steps for Web or Mini Program.
- STRICT VISUAL RULE: ZERO blue anywhere (`#000000` pure black text/headings/dividers/UI chrome; non-blue accents only: xuan-paper `#F7F3EA`, card `#FFFDF8`, border `#D6CBB8`, vermilion `#9E2A2B`, amber gold `#A67526`, forest green `#2D5A3D`, rust orange `#B84A27`).
- Every story carries source attribution (`sources[]`) and separates narrative from `fact_card`.
- Any single external collector failing/timing out must degrade silently without breaking daily generation.

## Review Focus
1. All external collectors time out or return HTTP 403/412 -> pipeline still outputs requested 2–3 balanced stories from curated fallback.
2. Malformed/non-JSON LLM output or LLM HTTP failure -> retries once then cleanly falls back to template/curated mode.
3. Re-running `pipeline.run` for an already-generated date without `--force` -> idempotent no-op without duplicating stories.
4. Corrupt or empty `data/stories.json` -> safe handling without crash.
5. Zero blue hex/rgb/named colors across all CSS, WXSS, HTML, JS, and generated PNG icons -> verified via automated audit test.

---

## Tasks
1. **Models & Config (`pipeline/config.py`, `pipeline/models.py`)**: Dataclasses, validation, slugging, JSON serialization.
2. **Collectors (`pipeline/collectors/*`)**: `base.py` HTTP helper, `wiki_on_this_day.py`, `bilibili_history.py`, `rss_history.py`, `curated_seed.py` (9 rich pre-written 800–1200 char storyteller stories + 20+ fallback topic seeds).
3. **Selector, Storyteller, Publisher & CLI (`pipeline/selector.py`, `pipeline/storyteller.py`, `pipeline/publisher.py`, `pipeline/run.py`)**: Deduplication, China/World balance, OpenAI-compatible LLM + no-key fallback, canonical JSON + Web sync + Mini Program bundle sync (latest 30 stories).
4. **Tests (`tests/*`)**: Unit + end-to-end tests covering all 5 Review Focus cases plus schema & zero-blue visual color audit.
5. **Web App (`web/*`)**: Mobile-first responsive UI (今日书场, 往期书单, 故事详情+史实速览卡+听书小考, 我的书签+打卡统计, 字号调节).
6. **WeChat Mini Program (`miniprogram/*`) + Icon Generator (`scripts/generate-icons.py`)**: Native 4-page app (`today`, `archive`, `profile`, `detail`), `config.js` remote+offline fallback, generated pure-black/vermilion PNG tab icons.
7. **Automation & Docs (`scripts/*.ps1`, `.github/workflows/daily-stories.yml`, `README.md`, `.gitignore`)**: Local preview/daily/Windows Task scripts, GitHub Actions daily schedule + Pages deploy, clear Chinese setup & import guide.
8. **End-to-End Verification**: Run full unittest suite, run live & offline pipeline to seed initial stories, visually verify Web UI in live browser, run color/schema/syntax audits.
