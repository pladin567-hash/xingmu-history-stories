"""历史配图解析与主题插画兜底（零额外 API 费用：维基免费共享图 + 本地国风主题插画）。"""

from __future__ import annotations

import io
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from pipeline.models import Story, StoryCover

logger = logging.getLogger("xingmu.media")

WIKI_HEADERS: dict[str, str] = {
    "User-Agent": "XingmuHistoryStoryteller/1.0 (https://github.com/pladin567-hash/xingmu-history-stories)",
    "Api-User-Agent": "XingmuHistoryStoryteller/1.0",
    "Accept": "application/json",
}

HERO_COVER_PATH = "assets/covers/hero-stage.jpg"

THEME_CATALOG: dict[str, tuple[str, str]] = {
    "china-ancient": ("assets/covers/china-ancient.jpg", "醒木书场 · 先秦秦汉风貌插画"),
    "china-tang-song": ("assets/covers/china-tang-song.jpg", "醒木书场 · 唐宋烟火风貌插画"),
    "china-ming-qing": ("assets/covers/china-ming-qing.jpg", "醒木书场 · 明清气象风貌插画"),
    "china-modern": ("assets/covers/china-modern.jpg", "醒木书场 · 近现代史话插画"),
    "world-classical": ("assets/covers/world-classical.jpg", "醒木书场 · 古典世界风貌插画"),
    "world-exploration": ("assets/covers/world-exploration.jpg", "醒木书场 · 探索与文艺复兴插画"),
    "world-modern": ("assets/covers/world-modern.jpg", "醒木书场 · 现当代与科学史插画"),
}

BAD_IMAGE_KEYWORDS: tuple[str, ...] = (
    ".svg",
    ".gif",
    ".ogv",
    ".webm",
    ".pdf",
    "commons-logo",
    "wikisource",
    "wikipedia-logo",
    "question_book",
    "flag_of_",
    "coat_of_arms",
    "nuvola_",
    "ambox_",
    "disambig",
    "icon",
    "stub",
    "blank",
)

YEAR_ONLY_RE = re.compile(r"^(?:公元前?)?\d{1,4}年?$")
GENERIC_TERMS: frozenset[str] = frozenset(
    {
        "中国史",
        "世界史",
        "历史上的今天",
        "历史纵览",
        "公开史料",
        "详见史实简介",
        "见正文与原始资料",
        "冷战史",
        "唐代文学",
        "古代文明",
        "古典时代",
        "现当代史",
        "先秦",
        "秦汉",
        "隋唐",
        "两宋",
        "明清",
    }
)


def select_theme_cover(
    region: str,
    era: str,
    title: str = "",
    tags: list[str] | tuple[str, ...] = (),
) -> tuple[str, str]:
    """根据地区、时代与标签，返回最契合的本地国风/版画主题封面路径与图注。"""
    text = f"{era} {title} {' '.join(tags)}"

    if region == "china":
        if any(k in text for k in ("先秦", "春秋", "战国", "秦", "汉", "三国", "西域", "丝绸之路", "都江堰")):
            return THEME_CATALOG["china-ancient"]
        if any(k in text for k in ("魏晋", "南北朝", "隋", "唐", "五代", "宋", "元", "长安", "汴京", "草堂", "杜甫", "荔枝")):
            return THEME_CATALOG["china-tang-song"]
        if any(k in text for k in ("明", "清", "紫禁城", "故宫", "郑和", "康熙", "乾隆")):
            return THEME_CATALOG["china-ming-qing"]
        if any(k in text for k in ("近代", "现代", "民国", "晚清", "改革开放", "新中国", "洋务")):
            return THEME_CATALOG["china-modern"]
        return THEME_CATALOG["china-tang-song"]

    if any(k in text for k in ("现代", "现当代", "当代", "冷战", "月球", "阿波罗", "太空", "宇航", "二战", "一战", "科学", "地出", "计算机")):
        return THEME_CATALOG["world-modern"]
    if any(k in text for k in ("文艺复兴", "大航海", "近代早期", "佛罗伦萨", "启蒙", "哥伦布", "麦哲伦", "工业革命", "印刷", "穹顶")):
        return THEME_CATALOG["world-exploration"]
    return THEME_CATALOG["world-classical"]


def is_acceptable_wiki_thumb(thumb: dict[str, Any] | None) -> bool:
    """校验维基缩略图是否适合作为历史故事封面（过滤图标、SVG、过小或极端比例图）。"""
    if not isinstance(thumb, dict):
        return False
    src = str(thumb.get("source") or "").strip()
    if not src.startswith("https://"):
        return False
    lower = src.lower()
    if any(bad in lower for bad in BAD_IMAGE_KEYWORDS):
        return False
    if not any(ext in lower for ext in (".jpg", ".jpeg", ".png", ".webp")):
        return False
    width = int(thumb.get("width") or 0)
    height = int(thumb.get("height") or 0)
    if width < 200 or height < 130:
        return False
    ratio = width / max(1, height)
    if ratio < 0.55 or ratio > 2.8:
        return False
    return True


def extract_wiki_image_from_pages(pages: list[dict[str, Any]]) -> tuple[str, str]:
    """从维基 onthisday 的 pages 列表中挑选第一张高质量真实历史缩略图与词条标题。"""
    for page in pages:
        if not isinstance(page, dict):
            continue
        title = str(page.get("normalizedtitle") or page.get("title") or "").strip()
        if YEAR_ONLY_RE.match(title):
            continue
        thumb = page.get("thumbnail")
        if is_acceptable_wiki_thumb(thumb):
            return str(thumb["source"]), title
    return "", ""


def _extract_wiki_title_from_url(url: str) -> str:
    if "wikipedia.org/wiki/" not in url:
        return ""
    part = url.split("wikipedia.org/wiki/", 1)[1].split("#", 1)[0].split("?", 1)[0]
    decoded = urllib.parse.unquote(part).replace("_", " ").strip()
    if not decoded or YEAR_ONLY_RE.match(decoded) or re.match(r"^\d+月\d+日$", decoded):
        return ""
    return decoded


def extract_candidate_wiki_terms(story: Story) -> list[str]:
    """按精确度排序提取用于查询维基免费配图的候选历史词条。"""
    terms: list[str] = []

    def add(term: str) -> None:
        cleaned = term.strip()
        if not cleaned or len(cleaned) < 2 or len(cleaned) > 36:
            return
        if YEAR_ONLY_RE.match(cleaned) or cleaned in GENERIC_TERMS:
            return
        if cleaned not in terms:
            terms.append(cleaned)

    # 1. 优先使用来源里的具体维基词条（非纯年份页）
    for src in story.sources:
        add(_extract_wiki_title_from_url(src.url))

    # 2. 标题里的书名号词条（如《地出》《清明上河图》）
    for m in re.findall(r"《([^》]{2,20})》", story.title):
        add(m)

    # 3. 关键历史人物与标签
    for fig in story.fact_card.figures[:3]:
        add(fig)
    for tag in story.tags[:4]:
        add(tag)

    return terms[:6]


def _default_fetch_json(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=WIKI_HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _default_fetch_bytes(url: str, timeout: float) -> bytes:
    headers = dict(WIKI_HEADERS)
    headers["Accept"] = "image/jpeg,image/png,image/webp,*/*"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _detect_image_ext(raw: bytes) -> str:
    if raw.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return ".webp"
    return ""


def _maybe_optimize_image_bytes(raw: bytes, ext: str) -> tuple[bytes, str]:
    """若环境装有 Pillow，则自动压成宽 <= 720px 的轻量 JPG，进一步减小小程序包体积；无 Pillow 时直接原样返回。"""
    try:
        from PIL import Image  # type: ignore

        with Image.open(io.BytesIO(raw)) as img:
            img = img.convert("RGB")
            max_w = 720
            if img.width > max_w:
                new_h = max(1, round(img.height * (max_w / img.width)))
                img = img.resize((max_w, new_h), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=80, optimize=True)
            optimized = out.getvalue()
            if len(optimized) >= 4000:
                return optimized, ".jpg"
    except Exception:
        pass
    return raw, ext


def _upscale_wiki_thumb_url(url: str) -> list[str]:
    """若维基返回较小缩略图（如 320px），优先尝试 640px 清晰版本，失败则回退原链接。"""
    candidates = []
    upgraded = re.sub(r"/(\d{2,3})px-", lambda m: "/640px-" if int(m.group(1)) < 560 else m.group(0), url)
    if upgraded != url:
        candidates.append(upgraded)
    candidates.append(url)
    return candidates


def resolve_story_cover(
    story: Story,
    web_root: Path,
    offline: bool = False,
    timeout: float = 8.0,
    preferred_image_url: str = "",
    preferred_caption_title: str = "",
    json_fetcher: Callable[[str, float], dict[str, Any]] | None = None,
    bytes_fetcher: Callable[[str, float], bytes] | None = None,
) -> StoryCover:
    """为单篇故事解析配图：优先复用/抓取维基免费真实历史配图，否则自动回退至本地国风主题插画。"""
    theme_path, theme_caption = select_theme_cover(
        region=story.region,
        era=story.era,
        title=story.title,
        tags=story.tags,
    )

    # 若已有真实历史配图且文件仍在本地存在，直接复用，避免重复抓取
    if story.cover and story.cover.kind == "wiki" and story.cover.url:
        existing_file = web_root / story.cover.url
        if existing_file.exists() and existing_file.stat().st_size >= 4000:
            return StoryCover(
                url=story.cover.url,
                fallback=theme_path,
                caption=story.cover.caption or theme_caption,
                kind="wiki",
                source_url=story.cover.source_url,
            )

    if offline:
        return StoryCover(url=theme_path, fallback=theme_path, caption=theme_caption, kind="theme")

    fetch_json = json_fetcher or _default_fetch_json
    fetch_bytes = bytes_fetcher or _default_fetch_bytes

    thumb_url = preferred_image_url.strip()
    caption_title = preferred_caption_title.strip()

    if not thumb_url:
        for term in extract_candidate_wiki_terms(story):
            encoded = urllib.parse.quote(term, safe="")
            api_url = f"https://zh.wikipedia.org/api/rest_v1/page/summary/{encoded}"
            try:
                summary = fetch_json(api_url, timeout)
            except Exception:
                continue
            if not isinstance(summary, dict):
                continue
            thumb = summary.get("thumbnail")
            if is_acceptable_wiki_thumb(thumb):
                thumb_url = str(thumb["source"])
                caption_title = str(summary.get("title") or term).strip()
                break

    if thumb_url:
        for candidate_url in _upscale_wiki_thumb_url(thumb_url):
            try:
                raw = fetch_bytes(candidate_url, timeout)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                logger.debug("Failed to download wiki image %s: %s", candidate_url, exc)
                continue
            if not raw or len(raw) < 4000 or len(raw) > 1_200_000:
                continue
            ext = _detect_image_ext(raw)
            if not ext:
                continue
            final_bytes, final_ext = _maybe_optimize_image_bytes(raw, ext)
            if len(final_bytes) > 360_000:
                continue
            rel_path = f"assets/story-images/{story.id}{final_ext}"
            out_path = web_root / rel_path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(final_bytes)
            label = caption_title or story.title
            return StoryCover(
                url=rel_path,
                fallback=theme_path,
                caption=f"历史影像 · {label}（维基共享资源）",
                kind="wiki",
                source_url=candidate_url,
            )

    return StoryCover(url=theme_path, fallback=theme_path, caption=theme_caption, kind="theme")
