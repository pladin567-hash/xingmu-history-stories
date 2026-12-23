"""多源历史素材采集器包。"""

from pipeline.collectors.bilibili_history import BilibiliHistoryCollector
from pipeline.collectors.curated_seed import CuratedSeedCollector
from pipeline.collectors.rss_history import RssHistoryCollector
from pipeline.collectors.wiki_on_this_day import WikiOnThisDayCollector

__all__ = [
    "WikiOnThisDayCollector",
    "BilibiliHistoryCollector",
    "RssHistoryCollector",
    "CuratedSeedCollector",
]
