import json
import os
import unittest
from unittest import mock

from pipeline.config import DEFAULT_GEMINI_MODEL, GEMINI_OPENAI_BASE_URL, PipelineConfig
from pipeline.models import CandidateTopic, SourceRef, validate_story_dict
from pipeline.storyteller import StorytellerWriter


def _live_candidate() -> CandidateTopic:
    return CandidateTopic(
        topic_key="wiki-1453-constantinople",
        title="公元1453年：君士坦丁堡陷落",
        subtitle="拜占庭帝国落幕，深刻影响欧洲寻找东方新航路",
        region="world",
        era="中世纪",
        year_label="公元1453年",
        summary="1453年5月29日，奥斯曼帝国苏丹穆罕默德二世攻克君士坦丁堡，延续千年的拜占庭帝国宣告终结。此后东西方陆上商路受阻，客观上加速了欧洲大航海时代的到来。",
        sources=[SourceRef(title="维基百科：君士坦丁堡陷落", platform="维基百科", url="https://zh.wikipedia.org/wiki/君士坦丁堡陷落")],
        figures=["穆罕默德二世", "君士坦丁十一世"],
        location="君士坦丁堡（今伊斯坦布尔）",
        tags=["世界史", "中世纪"],
    )


class TestStoryteller(unittest.TestCase):
    def test_llm_mode_parses_fenced_json_and_retries_once(self) -> None:
        calls = {"n": 0}
        valid_json = {
            "title": "铁炮轰开千年城墙：1453年的君士坦丁堡",
            "subtitle": "奥斯曼巨炮与战船翻山，一座名城改写欧亚格局",
            "era": "中世纪晚期",
            "year_label": "公元1453年",
            "tags": ["奥斯曼", "拜占庭", "世界史"],
            "opening": "啪！醒木一拍，今儿说说1453年春天博斯普鲁斯海峡边的惊天巨响。",
            "paragraphs": [
                "第一段讲述君士坦丁堡坚固的三重狄奥多西城墙与漫长围城。",
                "第二段讲述奥斯曼苏丹穆罕默德二世动用乌尔班巨炮与陆地拖船越岭的奇谋。",
                "第三段讲述城破之后东罗马学者西迁如何助推欧洲文艺复兴与新航路探索。",
            ],
            "ending": "正是：千年古壁终难守，世界风云自此分。",
            "fact_card": {
                "time": "1453年5月29日",
                "location": "君士坦丁堡（今土耳其伊斯坦布尔）",
                "figures": ["穆罕默德二世", "君士坦丁十一世"],
                "summary": "奥斯曼帝国攻占君士坦丁堡，拜占庭帝国灭亡，成为中世纪向近代过渡的重要节点。",
                "takeaway": "记住两大连锁影响：拜占庭学者西迁助推文艺复兴，商路变化促使欧洲开辟新航路。",
            },
            "quiz": {
                "question": "1453年攻克君士坦丁堡、终结拜占庭帝国的奥斯曼苏丹是谁？",
                "options": ["苏莱曼一世", "穆罕默德二世", "萨拉丁"],
                "answer_index": 1,
                "explanation": "年轻的奥斯曼苏丹穆罕默德二世（征服者）于1453年率军攻克君士坦丁堡。",
            },
        }

        def flaky_llm(cfg, sys_p, usr_p) -> str:
            calls["n"] += 1
            if calls["n"] == 1:
                return "not valid json at all"
            return f"```json\n{json.dumps(valid_json, ensure_ascii=False)}\n```"

        writer = StorytellerWriter(
            PipelineConfig(llm_api_key="test-key", llm_min_interval_seconds=0),
            llm_caller=flaky_llm,
        )
        story = writer.write_story(_live_candidate(), date_str="2026-12-24", slot=1)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(story.generation_mode, "llm")
        self.assertEqual(validate_story_dict(story.to_dict()), [])

    def test_llm_failure_falls_back_cleanly_to_template(self) -> None:
        def always_fail(cfg, sys_p, usr_p) -> str:
            raise TimeoutError("api timeout")

        writer = StorytellerWriter(
            PipelineConfig(llm_api_key="test-key", llm_min_interval_seconds=0),
            llm_caller=always_fail,
        )
        story = writer.write_story(_live_candidate(), date_str="2026-12-24", slot=2)
        self.assertEqual(story.generation_mode, "template")
        self.assertEqual(validate_story_dict(story.to_dict()), [])
        self.assertIn("1453", story.fact_card.summary)

    def test_gemini_api_key_auto_configures_google_endpoint(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "AIza-test-key",
                "LLM_API_KEY": "",
                "LLM_BASE_URL": "",
                "LLM_MODEL": "",
            },
            clear=True,
        ):
            cfg = PipelineConfig()
            self.assertEqual(cfg.llm_api_key, "AIza-test-key")
            self.assertEqual(cfg.llm_base_url, GEMINI_OPENAI_BASE_URL)
            self.assertEqual(cfg.llm_model, DEFAULT_GEMINI_MODEL)


if __name__ == "__main__":
    unittest.main()
