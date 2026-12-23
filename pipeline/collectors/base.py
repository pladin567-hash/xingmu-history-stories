"""采集器基类、标准库 HTTP 工具与文本清洗辅助函数。"""

from __future__ import annotations

import datetime as dt
import gzip
import html
import json
import logging
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any

from pipeline.models import CandidateTopic

logger = logging.getLogger("xingmu.collectors")

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36 XingmuStoryteller/1.0"
    ),
    "Accept": "application/json, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
    "Accept-Encoding": "gzip",
}

CHINA_KEYWORDS: tuple[str, ...] = (
    "中国", "中华", "北京", "长安", "洛阳", "汴京", "南京", "杭州", "成都", "敦煌",
    "夏朝", "商朝", "周朝", "春秋", "战国", "秦朝", "秦始皇", "西汉", "东汉", "三国",
    "晋朝", "南北朝", "隋朝", "唐朝", "盛唐", "宋朝", "北宋", "南宋", "元朝", "明朝",
    "清朝", "民国", "丝绸之路", "长城", "科举", "故宫", "黄河", "长江", "台湾", "香港",
    "孔子", "老子", "屈原", "司马迁", "诸葛亮", "李白", "杜甫", "苏轼", "岳飞", "郑和",
    "朱元璋", "康熙", "乾隆", "孙中山", "皇帝", "朝廷", "宰相", "翰林", "史记", "资治通鉴",
)

WORLD_KEYWORDS: tuple[str, ...] = (
    "罗马", "希腊", "埃及", "巴比伦", "波斯", "欧洲", "英国", "法国", "德国", "意大利",
    "西班牙", "葡萄牙", "美国", "日本", "印度", "俄国", "苏联", "美洲", "非洲", "玛雅",
    "文艺复兴", "大航海", "工业革命", "中世纪", "奥斯曼", "十字军", "拿破仑", "亚历山大",
    "凯撒", "麦哲伦", "哥伦布", "达芬奇", "牛顿", "伽利略", "图灵", "Rome", "Greece",
    "Egypt", "Europe", "Britain", "France", "Germany", "Italy", "America", "Japan", "India",
    "Medieval", "Renaissance", "Empire", "King", "Queen", "War", "Revolution",
)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def strip_html(raw: str) -> str:
    """移除 HTML 标签并折叠空白字符。"""
    if not raw:
        return ""
    parser = _TextExtractor()
    parser.feed(raw)
    parser.close()
    text = html.unescape(parser.get_text())
    return re.sub(r"\s+", " ", text).strip()


def detect_lang(text: str) -> str:
    """检测文本主语言（zh 或 en），用于在无大模型时过滤未翻译的外语源。"""
    if not text:
        return "zh"
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_count = len(re.findall(r"[A-Za-z]", text))
    if cjk_count >= 6 or cjk_count * 2 >= latin_count:
        return "zh"
    return "en"


def infer_region(text: str) -> str:
    """基于关键词粗判主题归属中国史还是世界史。"""
    china_hits = sum(1 for kw in CHINA_KEYWORDS if kw in text)
    world_hits = sum(1 for kw in WORLD_KEYWORDS if kw.lower() in text.lower())
    if china_hits > world_hits:
        return "china"
    if world_hits > china_hits:
        return "world"
    # 纯中文且含常见中式纪年/年号特征偏向中国史
    if re.search(r"[汉唐宋元明清秦晋隋周商夏]代|[汉唐宋元明清]朝|年号|太祖|高祖|武帝", text):
        return "china"
    return "world"


def infer_era(text: str, year: int | None = None, region: str = "world") -> str:
    """根据年份或关键词给出简洁时代标签。"""
    dynasty_patterns = [
        ("先秦", r"夏朝|商朝|西周|春秋|战国|公元前[3-9]\d\d"),
        ("秦汉", r"秦朝|秦始皇|西汉|东汉|汉武帝"),
        ("三国两晋", r"三国|赤壁|诸葛亮|魏晋|南北朝"),
        ("隋唐", r"隋朝|唐朝|盛唐|长安|贞观|开元"),
        ("两宋", r"北宋|南宋|宋朝|汴京|临安|辽金"),
        ("元明", r"元朝|明朝|郑和|永乐|万历"),
        ("清代", r"清朝|康熙|雍正|乾隆|晚清"),
        ("近现代", r"民国|19\d\d|20\d\d"),
    ]
    if region == "china":
        for label, pat in dynasty_patterns:
            if re.search(pat, text):
                return label
    if year is not None:
        if year < 0:
            return "古代文明" if region == "world" else "先秦秦汉"
        if year < 500:
            return "古典时代" if region == "world" else "汉晋时期"
        if year < 1400:
            return "中世纪" if region == "world" else "唐宋元时期"
        if year < 1750:
            return "大航海与近代早期" if region == "world" else "明清时期"
        if year < 1900:
            return "近代变革"
        return "现当代史"
    return "中国史话" if region == "china" else "世界史话"


def fetch_text(url: str, timeout: float = 8.0, headers: dict[str, str] | None = None) -> str:
    merged_headers = dict(DEFAULT_HEADERS)
    if headers:
        merged_headers.update(headers)
    req = urllib.request.Request(url, headers=merged_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        encoding = (resp.headers.get("Content-Encoding") or "").lower()
        if "gzip" in encoding:
            raw = gzip.decompress(raw)
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def fetch_json(url: str, timeout: float = 8.0, headers: dict[str, str] | None = None) -> Any:
    body = fetch_text(url, timeout=timeout, headers=headers)
    return json.loads(body)


class BaseCollector:
    name: str = "base"

    def collect(self, target_date: dt.date, timeout: float = 8.0) -> list[CandidateTopic]:
        raise NotImplementedError

    def safe_collect(self, target_date: dt.date, timeout: float = 8.0) -> list[CandidateTopic]:
        try:
            items = self.collect(target_date=target_date, timeout=timeout)
            logger.info("collector=%s fetched=%d", self.name, len(items))
            return items
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
            logger.warning("collector=%s skipped due to error: %s", self.name, exc)
            return []
