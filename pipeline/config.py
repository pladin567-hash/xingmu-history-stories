"""管线配置加载（支持环境变量与命令行参数覆盖）。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_RSS_URLS: tuple[str, ...] = (
    "https://www.historytoday.com/feed/rss.xml",
    "https://www.historyextra.com/feed/",
)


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
    llm_api_key: str = field(default_factory=lambda: os.environ.get("LLM_API_KEY", "").strip())
    llm_base_url: str = field(
        default_factory=lambda: os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    )
    llm_model: str = field(default_factory=lambda: os.environ.get("LLM_MODEL", "gpt-4o-mini").strip())
    rss_urls: tuple[str, ...] = field(default_factory=_parse_rss_env)
    enable_wiki: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_WIKI_COLLECTOR", True))
    enable_bilibili: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_BILIBILI_COLLECTOR", True))
    enable_rss: bool = field(default_factory=lambda: _parse_bool_env("ENABLE_RSS_COLLECTOR", True))

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def web_data_path(self) -> Path:
        return self.root_dir / "web" / "data" / "stories.json"

    @property
    def miniprogram_bundle_path(self) -> Path:
        return self.root_dir / "miniprogram" / "data" / "stories-bundle.js"
