"""维基百科「历史上的今天」公开 REST 接口采集器。"""

from __future__ import annotations

import datetime as dt
from typing import Any, Callable

from pipeline.collectors.base import BaseCollector, fetch_json, infer_era, infer_region, strip_html
from pipeline.media import extract_wiki_image_from_pages
from pipeline.models import CandidateTopic, SourceRef, slugify_topic_key


def _format_year_label(year: int | None) -> str:
    if year is None:
        return "历史上的今天"
    if year < 0:
        return f"公元前{abs(year)}年"
    return f"公元{year}年"


class WikiOnThisDayCollector(BaseCollector):
    name = "wiki_on_this_day"

    def __init__(self, fetcher: Callable[[str, float], Any] | None = None) -> None:
        self._fetcher = fetcher or (
            lambda url, timeout: fetch_json(
                url,
                timeout=timeout,
                headers={
                    "User-Agent": "XingmuHistoryStoryteller/1.0 (https://github.com/pladin567-hash/xingmu-history-stories)",
                    "Api-User-Agent": "XingmuHistoryStoryteller/1.0",
                },
            )
        )

    def collect(self, target_date: dt.date, timeout: float = 8.0) -> list[CandidateTopic]:
        mm = f"{target_date.month:02d}"
        dd = f"{target_date.day:02d}"
        endpoints = [
            f"https://zh.wikipedia.org/api/rest_v1/feed/onthisday/selected/{mm}/{dd}",
            f"https://zh.wikipedia.org/api/rest_v1/feed/onthisday/events/{mm}/{dd}",
        ]
        payload: dict[str, Any] | None = None
        for url in endpoints:
            try:
                data = self._fetcher(url, timeout)
                if isinstance(data, dict) and (data.get("selected") or data.get("events")):
                    payload = data
                    break
            except Exception:
                continue

        if not payload:
            return []

        raw_events = payload.get("selected") or payload.get("events") or []
        results: list[CandidateTopic] = []
        for idx, item in enumerate(raw_events[:12]):
            event_text = strip_html(str(item.get("text") or ""))
            if len(event_text) < 12:
                continue
            year_raw = item.get("year")
            year = int(year_raw) if isinstance(year_raw, int) else None
            pages = item.get("pages") or []
            primary_page = pages[0] if pages and isinstance(pages[0], dict) else {}
            page_title = strip_html(str(primary_page.get("normalizedtitle") or primary_page.get("title") or ""))
            extract = strip_html(str(primary_page.get("extract") or ""))
            page_url = (
                primary_page.get("content_urls", {}).get("desktop", {}).get("page")
                or f"https://zh.wikipedia.org/wiki/{target_date.month}月{target_date.day}日"
            )
            image_url, image_caption = extract_wiki_image_from_pages(pages)

            combined_text = f"{page_title} {event_text} {extract}"
            region = infer_region(combined_text)
            era = infer_era(combined_text, year=year, region=region)
            year_label = _format_year_label(year)

            headline = page_title if page_title and len(page_title) <= 24 else event_text[:24].rstrip("，。；")
            summary = f"{year_label}的{target_date.month}月{target_date.day}日，{event_text}"
            if extract and extract not in summary:
                summary = f"{summary} {extract}"

            sources = [
                SourceRef(
                    title=f"维基百科：{page_title or f'{target_date.month}月{target_date.day}日'}",
                    platform="维基百科 · 历史上的今天",
                    url=str(page_url),
                )
            ]
            results.append(
                CandidateTopic(
                    topic_key=slugify_topic_key(f"wiki-{year or 'na'}-{page_title or event_text[:18]}", prefix="wiki"),
                    title=f"{year_label}：{headline}",
                    subtitle=event_text[:48] + ("……" if len(event_text) > 48 else ""),
                    region=region,
                    era=era,
                    year_label=year_label,
                    summary=summary[:700],
                    sources=sources,
                    priority=78 - min(idx, 10),
                    figures=[page_title] if page_title else [],
                    location="详见史实简介",
                    tags=["历史上的今天", era, "中国史" if region == "china" else "世界史"],
                    image_url=image_url,
                    image_caption=image_caption,
                )
            )
        return results
