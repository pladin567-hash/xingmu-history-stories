import datetime as dt
import unittest

from pipeline.models import CandidateTopic, SourceRef
from pipeline.selector import select_daily_topics


def _make_topic(
    key: str,
    title: str,
    region: str = "china",
    priority: int = 60,
    lang: str = "zh",
    prewritten: dict | None = None,
) -> CandidateTopic:
    return CandidateTopic(
        topic_key=key,
        title=title,
        subtitle="副标题",
        region=region,
        era="历史",
        year_label="公元1000年",
        summary="一段真实的史实概要说明。",
        sources=[SourceRef(title="来源", platform="测试", url="https://example.org")],
        priority=priority,
        lang=lang,
        prewritten=prewritten,
    )


class TestSelector(unittest.TestCase):
    def test_balances_china_and_world_and_deduplicates(self) -> None:
        candidates = [
            _make_topic("c1", "张骞出使西域记", region="china", priority=90),
            _make_topic("c2", "李冰与都江堰水利奇迹", region="china", priority=85),
            _make_topic("c3", "张骞出使西域记（重名）", region="china", priority=88),
            _make_topic("w1", "亚历山大图书馆传奇", region="world", priority=80),
            _make_topic("w2", "麦哲伦船队环球航行", region="world", priority=75),
        ]
        chosen = select_daily_topics(
            candidates=candidates,
            target_date=dt.date(2026, 12, 24),
            count=3,
            existing_topic_keys={"c1"},
        )
        self.assertEqual(len(chosen), 3)
        keys = {c.topic_key for c in chosen}
        self.assertNotIn("c1", keys)
        regions = [c.region for c in chosen]
        self.assertIn("china", regions)
        self.assertIn("world", regions)

    def test_filters_english_candidates_when_no_llm(self) -> None:
        candidates = [
            _make_topic("en1", "Roman Harbor Engineering", region="world", priority=99, lang="en"),
            _make_topic("zh1", "庞贝古城的最后一天", region="world", priority=60, lang="zh"),
            _make_topic("zh2", "汴京夜市不打烊", region="china", priority=60, lang="zh"),
        ]
        no_llm = select_daily_topics(candidates, dt.date(2026, 12, 24), count=2, llm_enabled=False)
        self.assertNotIn("en1", {c.topic_key for c in no_llm})

        with_llm = select_daily_topics(candidates, dt.date(2026, 12, 24), count=2, llm_enabled=True)
        self.assertIn("en1", {c.topic_key for c in with_llm})

    def test_prefers_curated_in_no_llm_mode_and_live_in_llm_mode(self) -> None:
        curated = _make_topic("cur1", "精编中国史", region="china", priority=50, prewritten={"title": "精编中国史"})
        live = _make_topic("live1", "实时维基中国史", region="china", priority=75, prewritten=None)

        picked_no_llm = select_daily_topics([curated, live], dt.date(2026, 12, 24), count=1, llm_enabled=False)
        self.assertEqual(picked_no_llm[0].topic_key, "cur1")

        picked_llm = select_daily_topics([curated, live], dt.date(2026, 12, 24), count=1, llm_enabled=True)
        self.assertEqual(picked_llm[0].topic_key, "live1")


if __name__ == "__main__":
    unittest.main()
