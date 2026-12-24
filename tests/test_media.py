import datetime as dt
import tempfile
import unittest
from pathlib import Path

from pipeline.config import PipelineConfig
from pipeline.media import (
    extract_candidate_wiki_terms,
    extract_wiki_image_from_pages,
    is_acceptable_wiki_thumb,
    resolve_story_cover,
    select_theme_cover,
)
from pipeline.models import FactCard, QuizItem, SourceRef, Story, StoryCover
from pipeline.publisher import publish_stories


def _sample_story(story_id: str, date_str: str, region: str = "china", era: str = "隋唐", title: str = "杜甫草堂记") -> Story:
    return Story(
        id=story_id,
        topic_key=f"topic-{story_id}",
        date=date_str,
        slot=1,
        title=title,
        subtitle="副标题",
        region=region,
        region_label="中国史" if region == "china" else "世界史",
        era=era,
        year_label="公元759年",
        read_minutes=3,
        tags=["杜甫", "安史之乱"],
        opening="啪！醒木一响。",
        paragraphs=["正文第一段。", "正文第二段。"],
        ending="正是：史海钩沉。",
        fact_card=FactCard(
            time="公元759年",
            location="成都",
            figures=["杜甫", "严武"],
            summary="杜甫流亡入蜀建草堂。",
            takeaway="公元759年底杜甫入蜀营建草堂。",
        ),
        quiz=QuizItem(
            question="杜甫在何处建草堂？",
            options=["长安", "成都浣花溪"],
            answer_index=1,
            explanation="在成都西郊浣花溪畔。",
        ),
        sources=[SourceRef(title="维基百科：759年", platform="维基百科", url="https://zh.wikipedia.org/wiki/759%E5%B9%B4")],
        generation_mode="curated",
    )


class TestMediaAndCovers(unittest.TestCase):
    def test_theme_cover_selection_covers_china_and_world(self) -> None:
        p1, _ = select_theme_cover("china", "秦汉", "张骞出使西域")
        self.assertEqual(p1, "assets/covers/china-ancient.jpg")
        p2, _ = select_theme_cover("china", "隋唐", "长安荔枝道")
        self.assertEqual(p2, "assets/covers/china-tang-song.jpg")
        p3, _ = select_theme_cover("china", "明清", "郑和下西洋")
        self.assertEqual(p3, "assets/covers/china-ming-qing.jpg")
        p4, _ = select_theme_cover("world", "现当代史", "阿波罗8号《地出》")
        self.assertEqual(p4, "assets/covers/world-modern.jpg")
        p5, _ = select_theme_cover("world", "大航海与近代早期", "佛罗伦萨穹顶")
        self.assertEqual(p5, "assets/covers/world-exploration.jpg")
        p6, _ = select_theme_cover("world", "古典时代", "庞贝古城")
        self.assertEqual(p6, "assets/covers/world-classical.jpg")

    def test_wiki_thumb_filtering_rejects_svg_and_tiny_images(self) -> None:
        self.assertFalse(is_acceptable_wiki_thumb({"source": "https://upload.wikimedia.org/a.svg", "width": 500, "height": 400}))
        self.assertFalse(is_acceptable_wiki_thumb({"source": "https://upload.wikimedia.org/a.jpg", "width": 100, "height": 100}))
        self.assertFalse(is_acceptable_wiki_thumb({"source": "https://upload.wikimedia.org/Flag_of_X.png", "width": 600, "height": 400}))
        self.assertTrue(is_acceptable_wiki_thumb({"source": "https://upload.wikimedia.org/dufu.jpg", "width": 640, "height": 420}))

    def test_extract_candidate_terms_skips_year_page_and_uses_figures(self) -> None:
        story = _sample_story("2026-12-24-china-1", "2026-12-24")
        terms = extract_candidate_wiki_terms(story)
        self.assertNotIn("759年", terms)
        self.assertIn("杜甫", terms)

    def test_extract_wiki_image_from_onthisday_pages_skips_year_page(self) -> None:
        pages = [
            {"title": "759年", "thumbnail": {"source": "https://upload.wikimedia.org/year.jpg", "width": 640, "height": 400}},
            {"title": "杜甫草堂", "thumbnail": {"source": "https://upload.wikimedia.org/caotang.jpg", "width": 640, "height": 420}},
        ]
        url, title = extract_wiki_image_from_pages(pages)
        self.assertEqual(url, "https://upload.wikimedia.org/caotang.jpg")
        self.assertEqual(title, "杜甫草堂")

    def test_resolve_cover_downloads_wiki_image_and_falls_back_offline(self) -> None:
        story = _sample_story("2026-12-24-china-test", "2026-12-24")
        fake_jpeg = b"\xff\xd8\xff\xe0" + (b"\x11" * 6000) + b"\xff\xd9"

        with tempfile.TemporaryDirectory() as tmp:
            web_root = Path(tmp) / "web"
            offline_cover = resolve_story_cover(story, web_root=web_root, offline=True)
            self.assertEqual(offline_cover.kind, "theme")
            self.assertEqual(offline_cover.url, "assets/covers/china-tang-song.jpg")

            online_cover = resolve_story_cover(
                story,
                web_root=web_root,
                offline=False,
                json_fetcher=lambda _u, _t: {
                    "title": "杜甫",
                    "thumbnail": {"source": "https://upload.wikimedia.org/dufu.jpg", "width": 640, "height": 420},
                },
                bytes_fetcher=lambda _u, _t: fake_jpeg,
            )
            self.assertEqual(online_cover.kind, "wiki")
            self.assertTrue((web_root / online_cover.url).exists())
            self.assertEqual(online_cover.fallback, "assets/covers/china-tang-song.jpg")

    def test_publisher_limits_miniprogram_images_and_downgrades_older_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = PipelineConfig(root_dir=root, miniprogram_image_limit=1)
            fake_jpeg = b"\xff\xd8\xff\xe0" + (b"\x22" * 8000) + b"\xff\xd9"

            s1 = _sample_story("2026-12-24-china-new", "2026-12-24")
            s2 = _sample_story("2026-12-23-china-old", "2026-12-23")

            img_dir = cfg.web_dir / "assets" / "story-images"
            img_dir.mkdir(parents=True, exist_ok=True)
            (img_dir / f"{s1.id}.jpg").write_bytes(fake_jpeg)
            (img_dir / f"{s2.id}.jpg").write_bytes(fake_jpeg)

            s1.cover = StoryCover(url=f"assets/story-images/{s1.id}.jpg", fallback="assets/covers/china-tang-song.jpg", caption="图1", kind="wiki")
            s2.cover = StoryCover(url=f"assets/story-images/{s2.id}.jpg", fallback="assets/covers/china-tang-song.jpg", caption="图2", kind="wiki")

            publish_stories(cfg, [s1, s2], updated_at=dt.datetime(2026, 12, 24, 12, 0))

            mp_img_dir = cfg.miniprogram_dir / "assets" / "story-images"
            self.assertTrue((mp_img_dir / f"{s1.id}.jpg").exists())
            self.assertFalse((mp_img_dir / f"{s2.id}.jpg").exists())

            bundle_text = cfg.miniprogram_bundle_path.read_text(encoding="utf-8")
            self.assertIn(f"assets/story-images/{s1.id}.jpg", bundle_text)
            self.assertNotIn(f"assets/story-images/{s2.id}.jpg", bundle_text)


if __name__ == "__main__":
    unittest.main()
