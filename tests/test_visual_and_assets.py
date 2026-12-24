import json
import re
import struct
import unittest
import zlib
from pathlib import Path

from pipeline.models import validate_story_dict

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_BLUE_NAMES = re.compile(
    r"\b(blue|navy|cyan|aqua|teal|indigo|dodgerblue|royalblue|skyblue|steelblue|cornflowerblue|slateblue|deepskyblue|lightblue|darkblue)\b",
    re.IGNORECASE,
)
HEX_COLOR_RE = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    if len(hex_str) == 3:
        hex_str = "".join(ch * 2 for ch in hex_str)
    return int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16)


def _is_bluish(r: int, g: int, b: int) -> bool:
    return b > r + 12 and b >= g


def _read_png_rgba_pixels(path: Path) -> list[tuple[int, int, int, int]]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {path}"
    pos = 8
    width = height = 0
    idat_chunks: list[bytes] = []
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height = struct.unpack(">II", chunk[:8])
        elif tag == b"IDAT":
            idat_chunks.append(chunk)
    raw = zlib.decompress(b"".join(idat_chunks))
    stride = width * 4 + 1
    pixels: list[tuple[int, int, int, int]] = []
    for y in range(height):
        row = raw[y * stride + 1 : (y + 1) * stride]
        for x in range(width):
            r, g, b, a = row[x * 4 : (x + 1) * 4]
            pixels.append((r, g, b, a))
    return pixels


class TestVisualAndAssets(unittest.TestCase):
    def test_zero_blue_colors_across_web_and_miniprogram(self) -> None:
        targets = (
            list((ROOT / "web").rglob("*.css"))
            + list((ROOT / "web").rglob("*.html"))
            + list((ROOT / "miniprogram").rglob("*.wxss"))
            + list((ROOT / "miniprogram").rglob("*.wxml"))
            + [ROOT / "miniprogram" / "app.json"]
        )
        self.assertGreater(len(targets), 5)

        for file_path in targets:
            text = file_path.read_text(encoding="utf-8")
            self.assertIsNone(
                FORBIDDEN_BLUE_NAMES.search(text),
                f"Forbidden blue CSS name found in {file_path}",
            )
            for match in HEX_COLOR_RE.finditer(text):
                r, g, b = _hex_to_rgb(match.group(1))
                self.assertFalse(
                    _is_bluish(r, g, b),
                    f"Bluish color #{match.group(1)} ({r},{g},{b}) found in {file_path}",
                )

    def test_miniprogram_tabbar_icons_exist_and_have_zero_blue_pixels(self) -> None:
        icons_dir = ROOT / "miniprogram" / "assets" / "icons"
        expected = [
            "today.png",
            "today-active.png",
            "archive.png",
            "archive-active.png",
            "profile.png",
            "profile-active.png",
        ]
        for name in expected:
            icon_path = icons_dir / name
            self.assertTrue(icon_path.exists(), f"Missing icon: {icon_path}")
            pixels = _read_png_rgba_pixels(icon_path)
            non_transparent = [p for p in pixels if p[3] > 0]
            self.assertGreater(len(non_transparent), 20)
            for r, g, b, _ in non_transparent:
                self.assertFalse(_is_bluish(r, g, b), f"Bluish pixel {(r,g,b)} found in {name}")

    def test_miniprogram_pages_and_configs_are_consistent(self) -> None:
        app_json = json.loads((ROOT / "miniprogram" / "app.json").read_text(encoding="utf-8"))
        for page_rel in app_json["pages"]:
            for ext in (".js", ".json", ".wxml", ".wxss"):
                page_file = ROOT / "miniprogram" / f"{page_rel}{ext}"
                self.assertTrue(page_file.exists(), f"Missing page file: {page_file}")
                if ext == ".json":
                    json.loads(page_file.read_text(encoding="utf-8"))

        for tab in app_json["tabBar"]["list"]:
            self.assertTrue((ROOT / "miniprogram" / tab["iconPath"]).exists())
            self.assertTrue((ROOT / "miniprogram" / tab["selectedIconPath"]).exists())

    def test_theme_cover_illustrations_exist_for_web_and_miniprogram(self) -> None:
        expected_covers = [
            "hero-stage.jpg",
            "china-ancient.jpg",
            "china-tang-song.jpg",
            "china-ming-qing.jpg",
            "china-modern.jpg",
            "world-classical.jpg",
            "world-exploration.jpg",
            "world-modern.jpg",
        ]
        for name in expected_covers:
            web_img = ROOT / "web" / "assets" / "covers" / name
            mp_img = ROOT / "miniprogram" / "assets" / "covers" / name
            self.assertTrue(web_img.exists(), f"Missing web cover: {web_img}")
            self.assertTrue(mp_img.exists(), f"Missing miniprogram cover: {mp_img}")
            self.assertGreater(web_img.stat().st_size, 5000)

    def test_seeded_data_files_are_valid_and_synced(self) -> None:
        main_data = json.loads((ROOT / "data" / "stories.json").read_text(encoding="utf-8"))
        web_data = json.loads((ROOT / "web" / "data" / "stories.json").read_text(encoding="utf-8"))
        self.assertEqual(len(main_data["stories"]), len(web_data["stories"]))
        self.assertGreaterEqual(len(main_data["stories"]), 9)
        for story in main_data["stories"]:
            self.assertEqual(validate_story_dict(story), [])
            self.assertIn("cover", story)
            self.assertTrue((ROOT / "web" / story["cover"]["url"]).exists(), f"Missing story cover: {story['cover']['url']}")

        bundle_text = (ROOT / "miniprogram" / "data" / "stories-bundle.js").read_text(encoding="utf-8")
        json_part = bundle_text.split("module.exports =", 1)[1].strip().rstrip(";")
        bundle_data = json.loads(json_part)
        self.assertEqual(len(bundle_data["stories"]), len(main_data["stories"]))


if __name__ == "__main__":
    unittest.main()
