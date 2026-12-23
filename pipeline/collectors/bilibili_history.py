"""B站公开历史科普话题采集器（遇风控或超时静默降级）。"""

from __future__ import annotations

import datetime as dt
import urllib.parse
from typing import Any, Callable

from pipeline.collectors.base import BaseCollector, fetch_json, infer_era, infer_region, strip_html
from pipeline.models import CandidateTopic, SourceRef, slugify_topic_key


class BilibiliHistoryCollector(BaseCollector):
    name = "bilibili_history"

    SEARCH_KEYWORDS: tuple[str, ...] = ("历史小故事", "世界历史科普")

    def __init__(self, fetcher: Callable[[str, float], Any] | None = None) -> None:
        self._fetcher = fetcher or (
            lambda url, timeout: fetch_json(
                url,
                timeout=timeout,
                headers={"Referer": "https://www.bilibili.com/"},
            )
        )

    def collect(self, target_date: dt.date, timeout: float = 8.0) -> list[CandidateTopic]:
        keyword = self.SEARCH_KEYWORDS[target_date.toordinal() % len(self.SEARCH_KEYWORDS)]
        query = urllib.parse.urlencode(
            {
                "search_type": "video",
                "keyword": keyword,
                "order": "totalrank",
                "page": 1,
                "page_size": 10,
            }
        )
        url = f"https://api.bilibili.com/x/web-interface/search/type?{query}"
        payload = self._fetcher(url, timeout)
        if not isinstance(payload, dict) or payload.get("code") != 0:
            return []

        items = (payload.get("data") or {}).get("result") or []
        results: list[CandidateTopic] = []
        for idx, item in enumerate(items[:8]):
            title = strip_html(str(item.get("title") or ""))
            desc = strip_html(str(item.get("description") or ""))
            bvid = str(item.get("bvid") or "").strip()
            author = strip_html(str(item.get("author") or "B站历史UP主"))
            if not title or len(desc) < 20 or not bvid:
                continue

            combined = f"{title} {desc}"
            region = infer_region(combined)
            era = infer_era(combined, region=region)
            video_url = f"https://www.bilibili.com/video/{bvid}"

            results.append(
                CandidateTopic(
                    topic_key=slugify_topic_key(f"bili-{bvid}", prefix="bili"),
                    title=title[:32],
                    subtitle=f"源自短视频热门历史选题 · UP主 {author}",
                    region=region,
                    era=era,
                    year_label="短视频热点史话",
                    summary=f"【B站历史选题整理】{title}。{desc}",
                    sources=[
                        SourceRef(
                            title=f"{title}（UP主：{author}）",
                            platform="B站短视频历史区",
                            url=video_url,
                        )
                    ],
                    priority=64 - min(idx, 8),
                    figures=[],
                    location="见原始视频与史实参考",
                    tags=["短视频选题", era, "中国史" if region == "china" else "世界史"],
                )
            )
        return results
