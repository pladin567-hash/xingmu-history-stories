"""管线配置加载（支持环境变量与命令行参数覆盖）。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_RSS_URLS: tuple[str, ...] = (
    "https://www.historytoday.com/feed/rss.xml",
    "https://www.historyextra.com/feed/",
)
GEMINI_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _resolve_llm_defaults() -> tuple[str, str, str]:
    """优先读取通用 LLM_* 配置；若仅配置 GEMINI_API_KEY / GOOGLE_API_KEY 则自动启用 Google Gemini。"""
    llm_key = os.environ.get("LLM_API_KEY", "").strip()
    gemini_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    env_base_url = os.environ.get("LLM_BASE_URL", "").strip().rstrip("/")
    env_model = os.environ.get("LLM_MODEL", "").strip()

    if llm_key:
        return llm_key, (env_base_url or "https://api.openai.com/v1"), (env_model or "gpt-4o-mini")

    if gemini_key:
        return gemini_key, (env_base_url or GEMINI_OPENAI_BASE_URL), (env_model or DEFAULT_GEMINI_MODEL)

    return "", (env_base_url or "https://api.openai.com/v1"), (env_model or "gpt-4o-mini")


def _parse_bool_env(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}


def _parse_rss_env() -> tuple[str, ...]:
    raw = os.environ.get("HISTORY_RSS_URLS", "").strip()
    if not raw:
        return DEFAULT_RSS_URLS
    urls = [u.strip() for u in raw.split(",") if u.strip()]
    return tuple(urls) if urls else DEFAULT_RSS_URLS


@dataclass(frozen=True)
class PipelineConfig:
    root_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    count: int = 3
    timeout_seconds: float = 8.0
    offline: bool = False
    force: bool = False
    bundle_limit: int = 30
    miniprogram_image_limit: int = 15
    llm_api_key: str = field(default_factory=lambda: _resolve_llm_defaults()[0])
    llm_base_url: str = field(default_factory=lambda: _resolve_llm_defaults()[1])
    llm_model: str = field(default_factory=lambda: _resolve_llm_defaults()[2])
    llm_min_interval_seconds: float = 1.5
    rss_urls: tuple[str, ...] = field(default_factory=_parse_rss_env)
    enable_wiki: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_WIKI_COLLECTOR", True))
    enable_bilibili: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_BILIBILI_COLLECTOR", True))
    enable_rss: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_RSS_COLLECTOR", True))

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def web_dir(self) -> Path:
        return self.root_dir / "web"

    @property
    def miniprogram_dir(self) -> Path:
        return self.root_dir / "miniprogram"

    @property
    def web_data_path(self) -> Path:
        return self.root_dir / "web" / "data" / "stories.json"

    @property
    def miniprogram_bundle_path(self) -> Path:
        return self.root_dir / "miniprogram" / "data" / "stories-bundle.js"
