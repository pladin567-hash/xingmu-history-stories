"""每日选题器：去重、语言门控、中外史平衡与模式感知排序。"""

from __future__ import annotations

import datetime as dt
import re
from typing import Iterable

from pipeline.models import CandidateTopic


def _normalize_title(title: str) -> str:
    return re.sub(r"[\W_]+", "", title.lower())


def _is_duplicate_title(title: str, existing_norm_titles: set[str]) -> bool:
    norm = _normalize_title(title)
    if not norm:
        return False
    if norm in existing_norm_titles:
        return True
    for old in existing_norm_titles:
        if len(norm) >= 6 and len(old) >= 6 and (norm in old or old in norm):
            return True
    return False


def _effective_score(candidate: CandidateTopic, llm_enabled: bool, prefer_live: bool) -> int:
    score = candidate.priority
    if not llm_enabled and not prefer_live and candidate.prewritten is not None:
        # 无大模型时优先使用完整精编的说书长文，保证 800-1200 字阅读质量
        score += 50
    elif llm_enabled and candidate.prewritten is None:
        # 接入大模型时优先采用外部实时抓取的多源新鲜选题
        score += 25
    elif prefer_live and candidate.prewritten is None:
        score += 35
    return score


def select_daily_topics(
    candidates: Iterable[CandidateTopic],
    target_date: dt.date,
    count: int = 3,
    existing_topic_keys: set[str] | None = None,
    existing_titles: Iterable[str] = (),
    llm_enabled: bool = False,
    prefer_live: bool = False,
) -> list[CandidateTopic]:
    """从多源候选中选出当日 2–3 篇不重复且中外均衡的选题。"""
    target_count = max(1, count)
    seen_keys: set[str] = set(existing_topic_keys or ())
    seen_titles: set[str] = {_normalize_title(t) for t in existing_titles if _normalize_title(t)}

    filtered: list[CandidateTopic] = []
    for item in candidates:
        if item.topic_key in seen_keys:
            continue
        if _is_duplicate_title(item.title, seen_titles):
            continue
        if not llm_enabled and item.lang != "zh":
            # 无大模型时过滤未翻译的外语源，避免中文书场出现生硬英文段落
            continue
        seen_keys.add(item.topic_key)
        seen_titles.add(_normalize_title(item.title))
        filtered.append(item)

    filtered.sort(
        key=lambda c: (_effective_score(c, llm_enabled=llm_enabled, prefer_live=prefer_live), c.topic_key),
        reverse=True,
    )

    china_pool = [c for c in filtered if c.region == "china"]
    world_pool = [c for c in filtered if c.region != "china"]

    if target_count == 1:
        china_quota, world_quota = (1, 0) if target_date.toordinal() % 2 == 0 else (0, 1)
    elif target_count == 2:
        china_quota, world_quota = 1, 1
    else:
        if target_date.toordinal() % 2 == 0:
            china_quota = (target_count + 1) // 2
            world_quota = target_count - china_quota
        else:
            world_quota = (target_count + 1) // 2
            china_quota = target_count - world_quota

    chosen: list[CandidateTopic] = []
    chosen.extend(china_pool[:china_quota])
    chosen.extend(world_pool[:world_quota])

    # 若某一侧候选不足，从另一侧剩余高分池补足
    chosen_keys = {c.topic_key for c in chosen}
    if len(chosen) < target_count:
        remainder = [c for c in filtered if c.topic_key not in chosen_keys]
        chosen.extend(remainder[: target_count - len(chosen)])

    # 交替排布中国史与世界史，提升每日阅读节奏感
    china_chosen = [c for c in chosen if c.region == "china"]
    world_chosen = [c for c in chosen if c.region != "china"]
    interleaved: list[CandidateTopic] = []
    first_china = target_date.toordinal() % 2 == 0
    while china_chosen or world_chosen:
        if first_china:
            if china_chosen:
                interleaved.append(china_chosen.pop(0))
            if world_chosen:
                interleaved.append(world_chosen.pop(0))
        else:
            if world_chosen:
                interleaved.append(world_chosen.pop(0))
            if china_chosen:
                interleaved.append(china_chosen.pop(0))
    return interleaved[:target_count]
