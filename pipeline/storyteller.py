"""说书人故事生成器：支持 OpenAI 兼容大模型改写与零 API Key 免费降级。"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from pipeline.config import PipelineConfig
from pipeline.models import (
    REGION_LABELS,
    CandidateTopic,
    FactCard,
    QuizItem,
    Story,
    build_story_id,
    validate_story_dict,
)

logger = logging.getLogger("xingmu.storyteller")

STORYTELLER_SYSTEM_PROMPT = """你是「醒木书场」的资深历史说书人，擅长用生动克制、有画面感的中文评书与现代说书融合口吻讲述中外历史小故事，帮助读者在3到5分钟内轻松学懂一段真实历史。

严格规则：
1. 忠于史实，不得捏造不存在的历史人物、年份或虚假来源；若参考素材为英文，请准确意译为地道中文。
2. 仅输出一个合法的 JSON 对象，不要包含 Markdown 代码块标记或多余解释。
3. JSON 字段结构必须严格如下：
{
  "title": "吸引人且准确的中文标题（14-28字）",
  "subtitle": "一句话看点（16-36字）",
  "era": "时代或朝代简称（2-8字）",
  "year_label": "明确纪年标签（如公元前138年 / 公元1519年）",
  "tags": ["标签1", "标签2", "标签3"],
  "opening": "醒木开场白（60-120字，以“啪！”或醒木意象自然起兴）",
  "paragraphs": ["4到5段说书正文，总字数800-1150字，叙事起伏清晰、通俗好读"],
  "ending": "说书人点睛收尾（40-90字，可带一句对仗韵语或历史余味）",
  "fact_card": {
    "time": "明确时间范围",
    "location": "主要发生地点",
    "figures": ["关键历史人物1", "关键历史人物2"],
    "summary": "客观克制的史实摘要（80-140字）",
    "takeaway": "一句话帮读者记住的核心知识点（40-80字）"
  },
  "quiz": {
    "question": "基于上文事实的1道记忆小问题",
    "options": ["选项A", "选项B", "选项C"],
    "answer_index": 0,
    "explanation": "简明解析（30-70字）"
  }
}
"""

TEMPLATE_OPENINGS: tuple[str, ...] = (
    "啪！醒木轻敲，列位看官请听。今儿咱们从公开史料里淘来一段有意思的往事，虽然篇幅精炼，里头藏着的时代风貌却耐人寻味。",
    "啪！醒木一拍，茶香正浓。今儿这回书，咱们顺着历史日历与公开记载往回拨一拨指针，瞧瞧当年究竟发生了怎样一桩大事。",
    "啪！醒木落案，诸位坐稳。历史从来不止写在厚重典籍里，往往就在某一天的关键转折里埋下了伏笔，今儿咱们就来听这一段。",
)

TEMPLATE_ENDINGS: tuple[str, ...] = (
    "正是：史海钩沉寻旧事，一灯如豆照古今。欲知更多细节，不妨点开下方史实卡片里的原始出处细细翻阅。",
    "正是：旧事虽远犹可鉴，片纸史料见风云。把这段时间线记在心里，日后读到同期的其他故事，前后便能串成一张网。",
    "正是：古今多少风云事，皆入书场一盏茶。今儿这回书暂且打住，明日咱们接着听新的中外史话。",
)


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S)
    if fence_match:
        cleaned = fence_match.group(1)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("LLM output JSON root must be an object")
    return parsed


def _estimate_read_minutes(opening: str, paragraphs: list[str], ending: str) -> int:
    total_chars = len(opening) + sum(len(p) for p in paragraphs) + len(ending)
    return max(2, min(8, round(total_chars / 280)))


def _split_summary_paragraphs(summary: str, candidate: CandidateTopic) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[。！？!?])\s*", summary.strip()) if s.strip()]
    paragraphs: list[str] = []
    if len(sentences) >= 3:
        mid = len(sentences) // 2
        paragraphs.append("".join(sentences[:mid]))
        paragraphs.append("".join(sentences[mid:]))
    elif sentences:
        paragraphs.append("".join(sentences))
    else:
        paragraphs.append(candidate.title)

    platform_names = "、".join(dict.fromkeys(s.platform for s in candidate.sources)) or "公开历史资料"
    paragraphs.append(
        f"这一段往事属于{REGION_LABELS.get(candidate.region, '世界史')}中的「{candidate.era}」脉络"
        f"（参考纪年：{candidate.year_label}）。本期素材采集自{platform_names}，"
        "说书人保留了原始史料要点未做虚构添油；若你手头配置了大模型 API，系统还可将这类每日实时热题自动展开为千字评书长文。"
    )
    return paragraphs


def _build_metadata_quiz(candidate: CandidateTopic) -> QuizItem:
    if candidate.quiz and len(candidate.quiz.options) >= 2:
        return candidate.quiz

    region_label = REGION_LABELS.get(candidate.region, "世界史")
    if candidate.region == "china":
        options = [f"中国史 · {candidate.era}", "古罗马与地中海古典史", "大航海与近代欧美史"]
        answer_idx = 0
    else:
        options = ["中国先秦至两汉史", f"世界史 · {candidate.era}", "中国唐宋市民文化史"]
        answer_idx = 1

    return QuizItem(
        question=f"本回故事《{candidate.title}》主要属于以下哪一条历史脉络？",
        options=options,
        answer_index=answer_idx,
        explanation=f"本回故事对应{region_label}的「{candidate.era}」时期（参考时间：{candidate.year_label}）。",
    )


def _default_llm_caller(config: PipelineConfig, system_prompt: str, user_prompt: str) -> str:
    url = f"{config.llm_base_url}/chat/completions"
    payload = {
        "model": config.llm_model,
        "temperature": 0.65,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.llm_api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=max(25.0, config.timeout_seconds * 3)) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("LLM response missing choices")
    content = choices[0].get("message", {}).get("content", "")
    if not content:
        raise ValueError("LLM response content is empty")
    return str(content)


class StorytellerWriter:
    def __init__(
        self,
        config: PipelineConfig,
        llm_caller: Callable[[PipelineConfig, str, str], str] | None = None,
    ) -> None:
        self._config = config
        self._llm_caller = llm_caller or _default_llm_caller
        self._last_llm_call_ts: float = 0.0

    def write_story(self, candidate: CandidateTopic, date_str: str, slot: int) -> Story:
        if candidate.prewritten is not None:
            return self._from_prewritten(candidate, date_str=date_str, slot=slot)

        if self._config.llm_api_key:
            llm_story = self._try_llm_story(candidate, date_str=date_str, slot=slot)
            if llm_story is not None:
                return llm_story

        return self._from_template(candidate, date_str=date_str, slot=slot)

    def _from_prewritten(self, candidate: CandidateTopic, date_str: str, slot: int) -> Story:
        pre = candidate.prewritten or {}
        region = candidate.region if candidate.region in REGION_LABELS else "world"
        opening = str(pre.get("opening") or TEMPLATE_OPENINGS[slot % len(TEMPLATE_OPENINGS)])
        paragraphs = [str(p) for p in (pre.get("paragraphs") or []) if str(p).strip()]
        ending = str(pre.get("ending") or TEMPLATE_ENDINGS[slot % len(TEMPLATE_ENDINGS)])
        return Story(
            id=build_story_id(date_str, region, candidate.topic_key),
            topic_key=candidate.topic_key,
            date=date_str,
            slot=slot,
            title=str(pre.get("title") or candidate.title),
            subtitle=str(pre.get("subtitle") or candidate.subtitle),
            region=region,
            region_label=REGION_LABELS[region],
            era=str(pre.get("era") or candidate.era),
            year_label=str(pre.get("year_label") or candidate.year_label),
            read_minutes=int(pre.get("read_minutes") or _estimate_read_minutes(opening, paragraphs, ending)),
            tags=[str(t) for t in (pre.get("tags") or candidate.tags)],
            opening=opening,
            paragraphs=paragraphs,
            ending=ending,
            fact_card=FactCard.from_dict(pre.get("fact_card") or {}),
            quiz=QuizItem.from_dict(pre.get("quiz") or {}),
            sources=list(candidate.sources),
            generation_mode="curated",
        )

    def _try_llm_story(self, candidate: CandidateTopic, date_str: str, slot: int) -> Story | None:
        source_desc = "\n".join(
            f"- [{s.platform}] {s.title} ({s.url})" for s in candidate.sources
        )
        user_prompt = (
            f"请将以下真实历史素材改写为一篇「醒木书场」每日历史小故事：\n"
            f"- 地区分类：{REGION_LABELS.get(candidate.region, '世界史')}\n"
            f"- 参考标题：{candidate.title}\n"
            f"- 时代/纪年：{candidate.era} / {candidate.year_label}\n"
            f"- 原始语言：{candidate.lang}\n"
            f"- 参考史实摘要：{candidate.summary}\n"
            f"- 来源链接：\n{source_desc}\n"
        )
        for attempt in range(2):
            try:
                if self._last_llm_call_ts > 0 and self._config.llm_min_interval_seconds > 0:
                    elapsed = time.monotonic() - self._last_llm_call_ts
                    wait = self._config.llm_min_interval_seconds - elapsed
                    if wait > 0:
                        time.sleep(wait)
                self._last_llm_call_ts = time.monotonic()
                raw_text = self._llm_caller(self._config, STORYTELLER_SYSTEM_PROMPT, user_prompt)
                parsed = _extract_json_object(raw_text)
                region = candidate.region if candidate.region in REGION_LABELS else "world"
                opening = str(parsed.get("opening") or "").strip()
                paragraphs = [str(p).strip() for p in (parsed.get("paragraphs") or []) if str(p).strip()]
                ending = str(parsed.get("ending") or "").strip()
                story = Story(
                    id=build_story_id(date_str, region, candidate.topic_key),
                    topic_key=candidate.topic_key,
                    date=date_str,
                    slot=slot,
                    title=str(parsed.get("title") or candidate.title).strip(),
                    subtitle=str(parsed.get("subtitle") or candidate.subtitle).strip(),
                    region=region,
                    region_label=REGION_LABELS[region],
                    era=str(parsed.get("era") or candidate.era).strip(),
                    year_label=str(parsed.get("year_label") or candidate.year_label).strip(),
                    read_minutes=_estimate_read_minutes(opening, paragraphs, ending),
                    tags=[str(t).strip() for t in (parsed.get("tags") or candidate.tags) if str(t).strip()][:5],
                    opening=opening,
                    paragraphs=paragraphs,
                    ending=ending,
                    fact_card=FactCard.from_dict(parsed.get("fact_card") or {}),
                    quiz=QuizItem.from_dict(parsed.get("quiz") or {}),
                    sources=list(candidate.sources),
                    generation_mode="llm",
                )
                errors = validate_story_dict(story.to_dict())
                if not errors:
                    return story
                logger.warning("LLM output validation failed (attempt %d): %s", attempt + 1, errors)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError, OSError) as exc:
                logger.warning("LLM generation failed (attempt %d): %s", attempt + 1, exc)
        return None

    def _from_template(self, candidate: CandidateTopic, date_str: str, slot: int) -> Story:
        region = candidate.region if candidate.region in REGION_LABELS else "world"
        opening = TEMPLATE_OPENINGS[(slot - 1) % len(TEMPLATE_OPENINGS)]
        paragraphs = _split_summary_paragraphs(candidate.summary, candidate)
        ending = TEMPLATE_ENDINGS[(slot - 1) % len(TEMPLATE_ENDINGS)]
        fact_card = FactCard(
            time=candidate.year_label,
            location=candidate.location or "见原始出处",
            figures=list(candidate.figures) if candidate.figures else ["见正文与原始资料"],
            summary=candidate.summary[:220],
            takeaway=candidate.takeaway or f"本回聚焦{REGION_LABELS[region]}「{candidate.era}」的关键节点：{candidate.title}。",
        )
        return Story(
            id=build_story_id(date_str, region, candidate.topic_key),
            topic_key=candidate.topic_key,
            date=date_str,
            slot=slot,
            title=candidate.title,
            subtitle=candidate.subtitle or f"{REGION_LABELS[region]} · {candidate.era}",
            region=region,
            region_label=REGION_LABELS[region],
            era=candidate.era,
            year_label=candidate.year_label,
            read_minutes=_estimate_read_minutes(opening, paragraphs, ending),
            tags=list(candidate.tags) if candidate.tags else [REGION_LABELS[region], candidate.era],
            opening=opening,
            paragraphs=paragraphs,
            ending=ending,
            fact_card=fact_card,
            quiz=_build_metadata_quiz(candidate),
            sources=list(candidate.sources),
            generation_mode="template",
        )
