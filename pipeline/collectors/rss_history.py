"""公开历史站点 RSS / Atom 订阅采集器（纯标准库 XML 解析）。"""

from __future__ import annotations

import datetime as dt
import xml.etree.ElementTree as ET
from typing import Callable

from pipeline.collectors.base import BaseCollector, detect_lang, fetch_text, infer_era, infer_region, strip_html
from pipeline.models import CandidateTopic, SourceRef, slugify_topic_key


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _child_text(elem: ET.Element, *names: str) -> str:
    wanted = {n.lower() for n in names}
    for child in elem:
        if _local_name(child.tag) in wanted:
            if child.text and child.text.strip():
                return child.text.strip()
            href = child.attrib.get("href")
            if href:
                return href.strip()
    return ""


class RssHistoryCollector(BaseCollector):
    name = "rss_history"

    def __init__(
        self,
        feed_urls: tuple[str, ...],
        fetcher: Callable[[str, float], str] | None = None,
    ) -> None:
        self._feed_urls = feed_urls
        self._fetcher = fetcher or (lambda url, timeout: fetch_text(url, timeout=timeout))

    def collect(self, target_date: dt.date, timeout: float = 8.0) -> list[CandidateTopic]:
        del target_date
        results: list[CandidateTopic] = []
        for feed_url in self._feed_urls:
            try:
                xml_text = self._fetcher(feed_url, timeout)
                root = ET.fromstring(xml_text)
            except Exception:
                continue

            entries = [
                el for el in root.iter()
                if _local_name(el.tag) in {"item", "entry"}
            ]
            for idx, entry in enumerate(entries[:6]):
                title = strip_html(_child_text(entry, "title"))
                desc = strip_html(_child_text(entry, "description", "summary", "content"))
                link = _child_text(entry, "link")
                if not title or len(desc) < 25:
                    continue

                combined = f"{title} {desc}"
                region = infer_region(combined)
                era = infer_era(combined, region=region)
                lang = detect_lang(combined)
                results.append(
                    CandidateTopic(
                        topic_key=slugify_topic_key(f"rss-{title}", prefix="rss"),
                        title=title[:40],
                        subtitle=desc[:54] + ("…" if len(desc) > 54 else ""),
                        region=region,
                        era=era,
                        year_label="海外历史专栏",
                        summary=desc[:700],
                        sources=[
                            SourceRef(
                                title=title[:50],
                                platform="历史网站 RSS",
                                url=link or feed_url,
                            )
                        ],
                        priority=60 - min(idx, 6),
                        figures=[],
                        location="见原始历史专栏",
                        tags=["外网史料", era, "中国史" if region == "china" else "世界史"],
                        lang=lang,
                    )
                )
        return results
