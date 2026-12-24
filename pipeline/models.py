"""共享数据模型、去重键工具与 Schema 校验。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

REGION_LABELS: dict[str, str] = {
    "china": "中国史",
    "world": "世界史",
}

VALID_GENERATION_MODES: frozenset[str] = frozenset({"llm", "template", "curated"})
VALID_COVER_KINDS: frozenset[str] = frozenset({"wiki", "theme"})


def slugify_topic_key(text: str, prefix: str = "topic") -> str:
    """将任意标题转为稳定的 ASCII 去重键。"""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    if len(cleaned) >= 4:
        return cleaned[:48]
    digest = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:10]
    return f"{prefix}-{digest}"


def build_story_id(date_str: str, region: str, topic_key: str) -> str:
    digest = hashlib.sha1(f"{date_str}:{topic_key}".encode("utf-8")).hexdigest()[:6]
    safe_region = region if region in REGION_LABELS else "world"
    return f"{date_str}-{safe_region}-{digest}"


@dataclass(frozen=True)
class SourceRef:
    title: str
    platform: str
    url: str

    def to_dict(self) -> dict[str, str]:
        return {
            "title": self.title,
            "platform": self.platform,
            "url": self.url,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> SourceRef:
        return cls(
            title=str(raw.get("title", "公开史料")),
            platform=str(raw.get("platform", "公开资料")),
            url=str(raw.get("url", "")),
        )


@dataclass(frozen=True)
class FactCard:
    time: str
    location: str
    figures: list[str]
    summary: str
    takeaway: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "time": self.time,
            "location": self.location,
            "figures": list(self.figures),
            "summary": self.summary,
            "takeaway": self.takeaway,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> FactCard:
        figures_raw = raw.get("figures") or []
        return cls(
            time=str(raw.get("time", "历史时期待考")),
            location=str(raw.get("location", "见史实简介")),
            figures=[str(x) for x in figures_raw if str(x).strip()],
            summary=str(raw.get("summary", "")),
            takeaway=str(raw.get("takeaway", "")),
        )


@dataclass(frozen=True)
class QuizItem:
    question: str
    options: list[str]
    answer_index: int
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "options": list(self.options),
            "answer_index": int(self.answer_index),
            "explanation": self.explanation,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> QuizItem:
        options = [str(x) for x in (raw.get("options") or [])]
        answer_index = int(raw.get("answer_index", 0))
        if options:
            answer_index = max(0, min(answer_index, len(options) - 1))
        return cls(
            question=str(raw.get("question", "")),
            options=options,
            answer_index=answer_index,
            explanation=str(raw.get("explanation", "")),
        )


@dataclass(frozen=True)
class StoryCover:
    url: str
    fallback: str
    caption: str
    kind: str = "theme"  # "wiki" | "theme"
    source_url: str = ""

    def to_dict(self) -> dict[str, str]:
        data: dict[str, str] = {
            "url": self.url,
            "fallback": self.fallback,
            "caption": self.caption,
            "kind": self.kind if self.kind in VALID_COVER_KINDS else "theme",
        }
        if self.source_url:
            data["source_url"] = self.source_url
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> StoryCover | None:
        if not isinstance(raw, dict):
            return None
        url = str(raw.get("url") or "").strip()
        fallback = str(raw.get("fallback") or url).strip()
        if not url and not fallback:
            return None
        kind = str(raw.get("kind") or "theme").strip()
        if kind not in VALID_COVER_KINDS:
            kind = "theme"
        return cls(
            url=url or fallback,
            fallback=fallback or url,
            caption=str(raw.get("caption") or "").strip(),
            kind=kind,
            source_url=str(raw.get("source_url") or "").strip(),
        )


@dataclass(frozen=True)
class CandidateTopic:
    topic_key: str
    title: str
    subtitle: str
    region: str  # "china" | "world"
    era: str
    year_label: str
    summary: str
    sources: list[SourceRef]
    priority: int = 50
    figures: list[str] = field(default_factory=list)
    location: str = ""
    tags: list[str] = field(default_factory=list)
    takeaway: str = ""
    quiz: QuizItem | None = None
    prewritten: dict[str, Any] | None = None
    lang: str = "zh"
    image_url: str = ""
    image_caption: str = ""


@dataclass
class Story:
    id: str
    topic_key: str
    date: str
    slot: int
    title: str
    subtitle: str
    region: str
    region_label: str
    era: str
    year_label: str
    read_minutes: int
    tags: list[str]
    opening: str
    paragraphs: list[str]
    ending: str
    fact_card: FactCard
    quiz: QuizItem
    sources: list[SourceRef]
    generation_mode: str
    cover: StoryCover | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "topic_key": self.topic_key,
            "date": self.date,
            "slot": int(self.slot),
            "title": self.title,
            "subtitle": self.subtitle,
            "region": self.region,
            "region_label": self.region_label,
            "era": self.era,
            "year_label": self.year_label,
            "read_minutes": int(self.read_minutes),
            "tags": list(self.tags),
            "opening": self.opening,
            "paragraphs": list(self.paragraphs),
            "ending": self.ending,
            "fact_card": self.fact_card.to_dict(),
            "quiz": self.quiz.to_dict(),
            "sources": [s.to_dict() for s in self.sources],
            "generation_mode": self.generation_mode,
        }
        if self.cover is not None:
            payload["cover"] = self.cover.to_dict()
        return payload

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Story:
        region = raw.get("region", "world")
        if region not in REGION_LABELS:
            region = "world"
        mode = str(raw.get("generation_mode", "template"))
        if mode not in VALID_GENERATION_MODES:
            mode = "template"
        return cls(
            id=str(raw["id"]),
            topic_key=str(raw.get("topic_key") or slugify_topic_key(str(raw.get("title", "")))),
            date=str(raw["date"]),
            slot=int(raw.get("slot", 1)),
            title=str(raw["title"]),
            subtitle=str(raw.get("subtitle", "")),
            region=region,
            region_label=str(raw.get("region_label") or REGION_LABELS[region]),
            era=str(raw.get("era", "历史纵览")),
            year_label=str(raw.get("year_label", "史海拾贝")),
            read_minutes=max(1, int(raw.get("read_minutes", 3))),
            tags=[str(t) for t in (raw.get("tags") or [])],
            opening=str(raw.get("opening", "")),
            paragraphs=[str(p) for p in (raw.get("paragraphs") or []) if str(p).strip()],
            ending=str(raw.get("ending", "")),
            fact_card=FactCard.from_dict(raw.get("fact_card") or {}),
            quiz=QuizItem.from_dict(raw.get("quiz") or {}),
            sources=[SourceRef.from_dict(s) for s in (raw.get("sources") or [])],
            generation_mode=mode,
            cover=StoryCover.from_dict(raw.get("cover")),
        )


def validate_story_dict(story: dict[str, Any]) -> list[str]:
    """返回校验错误列表，空列表代表完全符合契约。"""
    errors: list[str] = []
    required_str = ["id", "topic_key", "date", "title", "opening", "ending", "era", "year_label"]
    for key in required_str:
        if not isinstance(story.get(key), str) or not story[key].strip():
            errors.append(f"missing or empty field: {key}")

    if story.get("region") not in REGION_LABELS:
        errors.append(f"invalid region: {story.get('region')}")
    if story.get("generation_mode") not in VALID_GENERATION_MODES:
        errors.append(f"invalid generation_mode: {story.get('generation_mode')}")
    paragraphs = story.get("paragraphs")
    if not isinstance(paragraphs, list) or not paragraphs:
        errors.append("paragraphs must be a non-empty list")
    sources = story.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources must be a non-empty list")
    fact_card = story.get("fact_card")
    if not isinstance(fact_card, dict) or not fact_card.get("summary"):
        errors.append("fact_card.summary is required")
    quiz = story.get("quiz")
    if not isinstance(quiz, dict) or len(quiz.get("options") or []) < 2:
        errors.append("quiz must include at least 2 options")
    cover = story.get("cover")
    if cover is not None:
        if not isinstance(cover, dict) or not str(cover.get("url") or "").strip():
            errors.append("cover.url must be a non-empty string when cover is present")
        elif cover.get("kind") not in VALID_COVER_KINDS:
            errors.append(f"invalid cover.kind: {cover.get('kind')}")
    return errors
