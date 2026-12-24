"""规范化数据落盘与多端同步（data/ + web/data/ + miniprogram/data/）。"""

from __future__ import annotations

import datetime as dt
import json
import logging
import shutil
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig
from pipeline.media import select_theme_cover
from pipeline.models import Story, StoryCover, validate_story_dict

logger = logging.getLogger("xingmu.publisher")

TZ_SHANGHAI = dt.timezone(dt.timedelta(hours=8))


def load_existing_stories(data_dir: Path) -> list[Story]:
    """安全读取已有 stories.json；若文件缺失、为空或损坏则记录警告并返回空列表。"""
    stories_path = data_dir / "stories.json"
    if not stories_path.exists():
        return []
    try:
        raw_text = stories_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return []
        payload = json.loads(raw_text)
        raw_list = payload.get("stories") if isinstance(payload, dict) else None
        if not isinstance(raw_list, list):
            logger.warning("stories.json root 'stories' is not a list; starting fresh.")
            return []
        stories: list[Story] = []
        for item in raw_list:
            if isinstance(item, dict) and item.get("id") and item.get("date"):
                stories.append(Story.from_dict(item))
        return stories
    except (json.JSONDecodeError, OSError, KeyError, TypeError, ValueError) as exc:
        logger.warning("Failed to parse existing stories.json (%s); starting fresh.", exc)
        return []


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _ensure_story_cover(story: Story, web_dir: Path) -> Story:
    """保证每篇故事都有合法的 cover 字段；若真实图片不存在则自动回退到主题插画。"""
    theme_path, theme_caption = select_theme_cover(
        region=story.region,
        era=story.era,
        title=story.title,
        tags=story.tags,
    )
    if story.cover is None:
        story.cover = StoryCover(url=theme_path, fallback=theme_path, caption=theme_caption, kind="theme")
        return story

    if story.cover.kind == "wiki":
        img_file = web_dir / story.cover.url
        if not img_file.exists():
            story.cover = StoryCover(url=theme_path, fallback=theme_path, caption=theme_caption, kind="theme")
        elif not story.cover.fallback:
            story.cover = StoryCover(
                url=story.cover.url,
                fallback=theme_path,
                caption=story.cover.caption or theme_caption,
                kind="wiki",
                source_url=story.cover.source_url,
            )
    else:
        story.cover = StoryCover(
            url=story.cover.url or theme_path,
            fallback=story.cover.fallback or theme_path,
            caption=story.cover.caption or theme_caption,
            kind="theme",
        )
    return story


def _sync_miniprogram_media(config: PipelineConfig, ordered: list[Story]) -> set[str]:
    """同步主题封面库与最近 N 篇真实历史配图至小程序，并清理旧图以严控 2MB 包体积。"""
    web_covers = config.web_dir / "assets" / "covers"
    mp_covers = config.miniprogram_dir / "assets" / "covers"
    if web_covers.exists():
        mp_covers.mkdir(parents=True, exist_ok=True)
        for src in web_covers.iterdir():
            if src.is_file():
                dst = mp_covers / src.name
                if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                    shutil.copy2(src, dst)

    mp_story_img_dir = config.miniprogram_dir / "assets" / "story-images"
    mp_story_img_dir.mkdir(parents=True, exist_ok=True)

    kept_rel_paths: set[str] = set()
    kept_filenames: set[str] = set()
    copied_count = 0
    total_bytes = 0
    max_total_bytes = 950_000  # 严控小程序真实配图总量在 ~950KB 以内，留足主包余量

    for story in ordered:
        if copied_count >= config.miniprogram_image_limit:
            break
        if not story.cover or story.cover.kind != "wiki":
            continue
        rel = story.cover.url
        if not rel.startswith("assets/story-images/"):
            continue
        src = config.web_dir / rel
        if not src.exists():
            continue
        size = src.stat().st_size
        if total_bytes + size > max_total_bytes:
            continue
        dst = config.miniprogram_dir / rel
        if not dst.exists() or dst.stat().st_size != size:
            shutil.copy2(src, dst)
        kept_rel_paths.add(rel)
        kept_filenames.add(src.name)
        copied_count += 1
        total_bytes += size

    # 清理超出保留窗口的旧图片，防止代码包无限膨胀
    for existing_file in mp_story_img_dir.iterdir():
        if existing_file.is_file() and existing_file.name not in kept_filenames:
            try:
                existing_file.unlink()
            except OSError:
                pass

    return kept_rel_paths


def publish_stories(
    config: PipelineConfig,
    stories: list[Story],
    updated_at: dt.datetime | None = None,
) -> dict[str, Any]:
    """校验、排序并同步写入 data/、web/data/ 与 miniprogram/data/。"""
    now = updated_at or dt.datetime.now(TZ_SHANGHAI)
    now_iso = now.isoformat(timespec="seconds")

    # 按 id 去重并按日期降序、同日 slot 升序排序
    by_id: dict[str, Story] = {}
    for story in stories:
        _ensure_story_cover(story, config.web_dir)
        story_dict = story.to_dict()
        errors = validate_story_dict(story_dict)
        if errors:
            raise ValueError(f"Invalid story '{story.id}': {errors}")
        by_id[story.id] = story

    ordered = sorted(by_id.values(), key=lambda s: (s.date, -s.slot), reverse=True)
    # 同日保证 slot 从小到大
    ordered.sort(key=lambda s: s.slot)
    ordered.sort(key=lambda s: s.date, reverse=True)

    synced_mp_images = _sync_miniprogram_media(config, ordered)

    story_dicts = [s.to_dict() for s in ordered]
    latest_date = ordered[0].date if ordered else now.date().isoformat()

    main_payload: dict[str, Any] = {
        "schema_version": 1,
        "updated_at": now_iso,
        "latest_date": latest_date,
        "stories": story_dicts,
    }

    # 1. 写入规范数据中心 data/stories.json
    _write_json(config.data_dir / "stories.json", main_payload)

    # 2. 按日写入 data/daily/YYYY-MM-DD.json
    by_date: dict[str, list[dict[str, Any]]] = {}
    for item in story_dicts:
        by_date.setdefault(item["date"], []).append(item)
    daily_dir = config.data_dir / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)
    for day_str, day_stories in by_date.items():
        _write_json(
            daily_dir / f"{day_str}.json",
            {
                "schema_version": 1,
                "date": day_str,
                "updated_at": now_iso,
                "stories": day_stories,
            },
        )

    # 3. 写入 data/manifest.json
    dates_sorted = sorted(by_date.keys(), reverse=True)
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "updated_at": now_iso,
        "latest_date": latest_date,
        "total_stories": len(story_dicts),
        "dates": dates_sorted,
        "region_counts": {
            "china": sum(1 for s in ordered if s.region == "china"),
            "world": sum(1 for s in ordered if s.region == "world"),
        },
    }
    _write_json(config.data_dir / "manifest.json", manifest)

    # 4. 同步至网页端 web/data/stories.json
    _write_json(config.web_data_path, main_payload)

    # 5. 同步至微信小程序端离线包 miniprogram/data/stories-bundle.js（保留最近 N 篇控体积）
    mp_story_dicts: list[dict[str, Any]] = []
    for item in story_dicts[: config.bundle_limit]:
        mp_item = dict(item)
        cover = dict(item.get("cover") or {})
        if cover.get("kind") == "wiki" and cover.get("url") not in synced_mp_images:
            fallback = cover.get("fallback") or ""
            cover["url"] = fallback
            cover["kind"] = "theme"
        if cover:
            mp_item["cover"] = cover
        mp_story_dicts.append(mp_item)

    bundle_payload = {
        "schema_version": 1,
        "updated_at": now_iso,
        "latest_date": latest_date,
        "stories": mp_story_dicts,
    }
    bundle_js = (
        "// Auto-generated by pipeline.publisher — do not edit manually.\n"
        f"module.exports = {json.dumps(bundle_payload, ensure_ascii=False, indent=2)};\n"
    )
    config.miniprogram_bundle_path.parent.mkdir(parents=True, exist_ok=True)
    config.miniprogram_bundle_path.write_text(bundle_js, encoding="utf-8")

    return manifest
