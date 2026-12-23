import datetime as dt
import unittest
import urllib.error

from pipeline.collectors import (
    BilibiliHistoryCollector,
    CuratedSeedCollector,
    RssHistoryCollector,
    WikiOnThisDayCollector,
)
from pipeline.models import validate_story_dict
from pipeline.storyteller import StorytellerWriter
from pipeline.config import PipelineConfig


class TestCollectors(unittest.TestCase):
    def test_wiki_collector_parses_events_and_classifies_region(self) -> None:
        sample = {
            "selected": [
                {
                    "year": 1405,
                    "text": "明朝永乐三年，郑和奉明成祖之命率领庞大船队从太仓刘家港启航下西洋。",
                    "pages": [
                        {
                            "normalizedtitle": "郑和下西洋",
                            "extract": "郑和下西洋是明代初年大规模远洋航海事件。",
                            "content_urls": {"desktop": {"page": "https://zh.wikipedia.org/wiki/郑和下西洋"}},
                        }
                    ],
                },
                {
                    "year": 1799,
                    "text": "法军在埃及罗塞塔港发现罗塞塔石碑，后来帮助学者破译古埃及象形文字。",
                    "pages": [
                        {
                            "normalizedtitle": "罗塞塔石碑",
                            "extract": "罗塞塔石碑刻有三种文字。",
                            "content_urls": {"desktop": {"page": "https://zh.wikipedia.org/wiki/罗塞塔石碑"}},
                        }
                    ],
                },
            ]
        }
        collector = WikiOnThisDayCollector(fetcher=lambda url, timeout: sample)
        topics = collector.safe_collect(dt.date(2026, 12, 24))
        self.assertEqual(len(topics), 2)
        self.assertEqual(topics[0].region, "china")
        self.assertEqual(topics[1].region, "world")
        self.assertEqual(topics[0].year_label, "公元1405年")

    def test_wiki_collector_handles_network_failure_gracefully(self) -> None:
        def boom(url: str, timeout: float):
            raise urllib.error.URLError("offline")

        collector = WikiOnThisDayCollector(fetcher=boom)
        self.assertEqual(collector.safe_collect(dt.date(2026, 12, 24)), [])

    def test_bilibili_collector_strips_html_and_handles_block(self) -> None:
        sample = {
            "code": 0,
            "data": {
                "result": [
                    {
                        "title": "一口气听懂<em class=\"keyword\">北宋</em>汴京夜市的真实日常",
                        "description": "带你走进清明上河图里的东京汴梁，看千年前的宵夜外卖和瓦舍勾栏。",
                        "bvid": "BV1xx411c7mD",
                        "author": "书场老王",
                    }
                ]
            },
        }
        collector = BilibiliHistoryCollector(fetcher=lambda url, timeout: sample)
        topics = collector.safe_collect(dt.date(2026, 12, 24))
        self.assertEqual(len(topics), 1)
        self.assertNotIn("<em", topics[0].title)
        self.assertEqual(topics[0].region, "china")
        self.assertEqual(topics[0].sources[0].url, "https://www.bilibili.com/video/BV1xx411c7mD")

        blocked = BilibiliHistoryCollector(fetcher=lambda url, timeout: {"code": -412, "message": "blocked"})
        self.assertEqual(blocked.safe_collect(dt.date(2026, 12, 24)), [])

    def test_rss_collector_parses_rss_and_detects_language(self) -> None:
        rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>History Feed</title>
            <item>
                <title>How Rome Built Its Concrete Harbors</title>
                <description><![CDATA[<p>Roman engineers mixed volcanic ash with lime and seawater to build durable harbors across the Mediterranean.</p>]]></description>
                <link>https://example.org/rome-concrete</link>
            </item>
            <item>
                <title>丝绸之路上的粟特商队传奇</title>
                <description>中亚粟特商人如何在唐朝长安与河西走廊之间搭建起庞大贸易网络，并深刻影响中原音乐与服饰。</description>
                <link>https://example.org/sogdian</link>
            </item>
        </channel></rss>"""
        collector = RssHistoryCollector(feed_urls=("https://example.org/rss",), fetcher=lambda u, t: rss_xml)
        topics = collector.safe_collect(dt.date(2026, 12, 24))
        self.assertEqual(len(topics), 2)
        self.assertEqual(topics[0].lang, "en")
        self.assertEqual(topics[1].lang, "zh")

    def test_curated_seed_bank_integrity(self) -> None:
        collector = CuratedSeedCollector()
        topics = collector.collect(dt.date(2026, 12, 24))
        self.assertGreaterEqual(len(topics), 18)
        china_count = sum(1 for t in topics if t.region == "china")
        world_count = sum(1 for t in topics if t.region == "world")
        self.assertGreaterEqual(china_count, 8)
        self.assertGreaterEqual(world_count, 8)

        writer = StorytellerWriter(PipelineConfig(llm_api_key=""))
        for idx, topic in enumerate(topics, start=1):
            story = writer.write_story(topic, date_str="2026-12-24", slot=idx)
            errors = validate_story_dict(story.to_dict())
            self.assertEqual(errors, [], f"Curated story {topic.topic_key} invalid: {errors}")

        batches = CuratedSeedCollector.get_initial_seed_batches(dt.date(2026, 12, 24))
        self.assertEqual(len(batches), 3)
        self.assertEqual(sum(len(b[1]) for b in batches), 9)


if __name__ == "__main__":
    unittest.main()
