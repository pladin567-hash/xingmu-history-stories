"""「醒木书场」每日历史故事管线 CLI 入口。"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
from pathlib import Path
from typing import Sequence

from pipeline.collectors import (
    BilibiliHistoryCollector,
    CuratedSeedCollector,
    RssHistoryCollector,
    WikiOnThisDayCollector,
)
from pipeline.collectors.base import BaseCollector
from pipeline.config import PipelineConfig
from pipeline.media import resolve_story_cover
from pipeline.models import CandidateTopic, Story
from pipeline.publisher import TZ_SHANGHAI, load_existing_stories, publish_stories
from pipeline.selector import select_daily_topics
from pipeline.storyteller import StorytellerWriter

logger = logging.getLogger("xingmu.run")


def build_collectors(config: PipelineConfig) -> list[BaseCollector]:
    collectors: list[BaseCollector] = []
    if not config.offline:
        if config.enable_wiki:
            collectors.append(WikiOnThisDayCollector())
        if config.enable_bilibili:
            collectors.append(BilibiliHistoryCollector())
        if config.enable_rss and config.rss_urls:
            collectors.append(RssHistoryCollector(feed_urls=config.rss_urls))
    collectors.append(CuratedSeedCollector())
    return collectors


def run_daily_pipeline(
    config: PipelineConfig,
    target_date: dt.date,
    prefer_live: bool = False,
    collectors: list[BaseCollector] | None = None,
    writer: StorytellerWriter | None = None,
) -> dict:
    """为指定日期运行一次完整的采集 -> 选题 -> 说书生成 -> 多端发布流程。"""
    date_str = target_date.isoformat()
    existing = load_existing_stories(config.data_dir)
    same_day = [s for s in existing if s.date == date_str]

    if len(same_day) >= config.count and not config.force:
        logger.info("Date %s already has %d stories; skipping (use --force to regenerate).", date_str, len(same_day))
        manifest = publish_stories(config, existing)
        return {"skipped": True, "date": date_str, "added": 0, "manifest": manifest}

    retained = [s for s in existing if s.date != date_str] if config.force else list(existing)
    needed = config.count if config.force else max(0, config.count - len(same_day))

    active_collectors = collectors if collectors is not None else build_collectors(config)
    candidates: list[CandidateTopic] = []
    for collector in active_collectors:
        candidates.extend(collector.safe_collect(target_date=target_date, timeout=config.timeout_seconds))

    existing_keys = {s.topic_key for s in retained}
    existing_titles = [s.title for s in retained]
    selected = select_daily_topics(
        candidates=candidates,
        target_date=target_date,
        count=needed,
        existing_topic_keys=existing_keys,
        existing_titles=existing_titles,
        llm_enabled=bool(config.llm_api_key),
        prefer_live=prefer_live,
    )

    story_writer = writer or StorytellerWriter(config)
    start_slot = 1 if config.force else (len(same_day) + 1)
    generated: list[Story] = []
    for idx, topic in enumerate(selected, start=start_slot):
        story = story_writer.write_story(topic, date_str=date_str, slot=idx)
        story.cover = resolve_story_cover(
            story=story,
            web_root=config.web_dir,
            offline=config.offline,
            timeout=config.timeout_seconds,
            preferred_image_url=topic.image_url,
            preferred_caption_title=topic.image_caption,
        )
        generated.append(story)

    merged = retained + generated
    manifest = publish_stories(config, merged)
    return {
        "skipped": False,
        "date": date_str,
        "added": len(generated),
        "titles": [s.title for s in generated],
        "manifest": manifest,
    }


def seed_initial_archive(config: PipelineConfig, anchor_date: dt.date) -> dict:
    """写入最近 3 天共 9 篇精选说书故事，保证开箱即有今日书场与往期书单。"""
    existing = load_existing_stories(config.data_dir)
    existing_keys = {s.topic_key for s in existing}
    writer = StorytellerWriter(config)

    added: list[Story] = []
    for day_date, batch in CuratedSeedCollector.get_initial_seed_batches(anchor_date):
        day_str = day_date.isoformat()
        existing_day_slots = len([s for s in existing if s.date == day_str])
        slot = existing_day_slots + 1
        for topic in batch:
            if topic.topic_key in existing_keys and not config.force:
                continue
            story = writer.write_story(topic, date_str=day_str, slot=slot)
            added.append(story)
            existing_keys.add(topic.topic_key)
            slot += 1

    if config.force:
        added_ids = {s.id for s in added}
        retained = [s for s in existing if s.id not in added_ids]
        merged = retained + added
    else:
        merged = existing + added

    manifest = publish_stories(config, merged)
    return {"seeded": len(added), "manifest": manifest}


def backfill_story_covers(config: PipelineConfig, refresh_theme_only: bool = True) -> dict:
    """为存量故事补抓维基免费真实历史配图（抓不到自动用主题插画兜底），并同步多端。"""
    existing = load_existing_stories(config.data_dir)
    wiki_count = 0
    theme_count = 0
    for story in existing:
        if refresh_theme_only and story.cover and story.cover.kind == "wiki":
            if (config.web_dir / story.cover.url).exists():
                wiki_count += 1
                continue
        story.cover = resolve_story_cover(
            story=story,
            web_root=config.web_dir,
            offline=config.offline,
            timeout=config.timeout_seconds,
        )
        if story.cover.kind == "wiki":
            wiki_count += 1
        else:
            theme_count += 1
    manifest = publish_stories(config, existing)
    return {"total": len(existing), "wiki": wiki_count, "theme": theme_count, "manifest": manifest}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="「醒木书场」每日历史小故事采集与生成管线")
    parser.add_argument("--date", help="目标日期 YYYY-MM-DD（默认为今日北京时间）")
    parser.add_argument("--count", type=int, default=3, help="每日生成故事篇数（推荐 2 或 3）")
    parser.add_argument("--offline", action="store_true", help="离线模式：跳过外网抓取，仅使用内置精选种子")
    parser.add_argument("--force", action="store_true", help="强制重新生成目标日期故事")
    parser.add_argument("--seed-initial", action="store_true", help="初始化最近 3 天共 9 篇精选故事")
    parser.add_argument("--backfill-covers", action="store_true", help="为已有历史故事补抓维基免费配图并同步多端")
    parser.add_argument("--prefer-live", action="store_true", help="无 API Key 时也优先采用实时外网抓取素材")
    parser.add_argument("--root", help="项目根目录（默认自动定位仓库根）")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
    args = parse_args(argv)

    target_date = (
        dt.date.fromisoformat(args.date)
        if args.date
        else dt.datetime.now(TZ_SHANGHAI).date()
    )
    root_dir = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    base_cfg = PipelineConfig(
        root_dir=root_dir,
        count=max(1, min(args.count, 5)),
        offline=args.offline,
        force=args.force,
    )

    if args.seed_initial:
        result = seed_initial_archive(base_cfg, anchor_date=target_date)
        print(f"已初始化精选书单：新增 {result['seeded']} 篇，全库共 {result['manifest']['total_stories']} 篇。")
        return 0

    if args.backfill_covers:
        result = backfill_story_covers(base_cfg)
        print(
            f"配图补全完成：共 {result['total']} 篇"
            f"（维基真实历史图 {result['wiki']} 篇，主题国风插画兜底 {result['theme']} 篇）。"
        )
        return 0

    result = run_daily_pipeline(base_cfg, target_date=target_date, prefer_live=args.prefer_live)
    if result["skipped"]:
        print(f"{result['date']} 已有足够故事（跳过重复生成），全库共 {result['manifest']['total_stories']} 篇。")
    else:
        print(f"{result['date']} 成功更新 {result['added']} 篇，全库共 {result['manifest']['total_stories']} 篇：")
        for title in result["titles"]:
            print(f"  - {title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
