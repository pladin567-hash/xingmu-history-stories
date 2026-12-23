import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.collectors.base import BaseCollector
from pipeline.collectors.curated_seed import CuratedSeedCollector
from pipeline.config import PipelineConfig
from pipeline.publisher import load_existing_stories
from pipeline.run import run_daily_pipeline, seed_initial_archive


class _AlwaysFailCollector(BaseCollector):
    name = "always_fail"

    def collect(self, target_date: dt.date, timeout: float = 8.0):
        raise TimeoutError("simulated external outage")


class TestPublisherAndPipeline(unittest.TestCase):
    def test_outage_fallback_idempotency_and_multitarget_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = PipelineConfig(root_dir=root, count=3, bundle_limit=5, llm_api_key="")
            collectors = [_AlwaysFailCollector(), CuratedSeedCollector()]

            # 1. 外网全挂时自动用精选种子池补足 3 篇且中外均衡
            res1 = run_daily_pipeline(cfg, target_date=dt.date(2026, 12, 24), collectors=collectors)
            self.assertFalse(res1["skipped"])
            self.assertEqual(res1["added"], 3)
            self.assertTrue((root / "data" / "stories.json").exists())
            self.assertTrue((root / "data" / "manifest.json").exists())
            self.assertTrue((root / "data" / "daily" / "2026-12-24.json").exists())
            self.assertTrue((root / "web" / "data" / "stories.json").exists())
            self.assertTrue((root / "miniprogram" / "data" / "stories-bundle.js").exists())

            # 2. 同日重复运行默认幂等跳过，不重复添加
            res2 = run_daily_pipeline(cfg, target_date=dt.date(2026, 12, 24), collectors=collectors)
            self.assertTrue(res2["skipped"])
            self.assertEqual(res2["added"], 0)
            self.assertEqual(res2["manifest"]["total_stories"], 3)

            # 3. 次日运行自动去重并推进到 6 篇，且小程序 bundle 受 bundle_limit=5 限制
            res3 = run_daily_pipeline(cfg, target_date=dt.date(2026, 12, 25), collectors=collectors)
            self.assertEqual(res3["added"], 3)
            self.assertEqual(res3["manifest"]["total_stories"], 6)

            bundle_text = (root / "miniprogram" / "data" / "stories-bundle.js").read_text(encoding="utf-8")
            self.assertIn("module.exports =", bundle_text)
            json_part = bundle_text.split("module.exports =", 1)[1].strip().rstrip(";")
            bundle_obj = json.loads(json_part)
            self.assertEqual(len(bundle_obj["stories"]), 5)

    def test_corrupt_stories_json_recovers_without_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stories_file = root / "data" / "stories.json"
            stories_file.parent.mkdir(parents=True, exist_ok=True)
            stories_file.write_text("{broken json...", encoding="utf-8")

            self.assertEqual(load_existing_stories(root / "data"), [])

            cfg = PipelineConfig(root_dir=root, count=3, offline=True, llm_api_key="")
            res = seed_initial_archive(cfg, anchor_date=dt.date(2026, 12, 24))
            self.assertEqual(res["seeded"], 9)
            self.assertEqual(res["manifest"]["total_stories"], 9)


if __name__ == "__main__":
    unittest.main()
