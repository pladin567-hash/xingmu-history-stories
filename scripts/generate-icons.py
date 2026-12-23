"""纯标准库生成微信小程序 TabBar 图标（纯黑 #000000 与朱砂红 #9E2A2B，严格零蓝色）。"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

SIZE = 64
INK = (0, 0, 0, 255)
VERMILION = (158, 42, 43, 255)
TRANSPARENT = (0, 0, 0, 0)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_png(path: Path, pixels: list[list[tuple[int, int, int, int]]]) -> None:
    height = len(pixels)
    width = len(pixels[0])
    raw_rows = bytearray()
    for row in pixels:
        raw_rows.append(0)  # filter type 0
        for r, g, b, a in row:
            raw_rows.extend((r, g, b, a))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=9)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)


def _blank() -> list[list[tuple[int, int, int, int]]]:
    return [[TRANSPARENT for _ in range(SIZE)] for _ in range(SIZE)]


def _rect(canvas, x0: int, y0: int, x1: int, y1: int, color, thickness: int = 0) -> None:
    for y in range(max(0, y0), min(SIZE, y1)):
        for x in range(max(0, x0), min(SIZE, x1)):
            if thickness <= 0:
                canvas[y][x] = color
            else:
                if (
                    x < x0 + thickness
                    or x >= x1 - thickness
                    or y < y0 + thickness
                    or y >= y1 - thickness
                ):
                    canvas[y][x] = color


def draw_today_icon(color) -> list[list[tuple[int, int, int, int]]]:
    """打开的古书/醒木书场图标。"""
    c = _blank()
    _rect(c, 10, 14, 31, 50, color, thickness=4)
    _rect(c, 33, 14, 54, 50, color, thickness=4)
    _rect(c, 30, 16, 34, 52, color)
    _rect(c, 16, 24, 26, 27, color)
    _rect(c, 16, 32, 26, 35, color)
    _rect(c, 38, 24, 48, 27, color)
    _rect(c, 38, 32, 48, 35, color)
    return c


def draw_archive_icon(color) -> list[list[tuple[int, int, int, int]]]:
    """层叠书卷图标。"""
    c = _blank()
    _rect(c, 12, 13, 52, 23, color, thickness=4)
    _rect(c, 12, 27, 52, 37, color, thickness=4)
    _rect(c, 12, 41, 52, 51, color, thickness=4)
    return c


def draw_profile_icon(color) -> list[list[tuple[int, int, int, int]]]:
    """竖式书签图标。"""
    c = _blank()
    _rect(c, 18, 10, 46, 52, color, thickness=4)
    # 底部书签倒三角缺口
    for dy in range(14):
        y = 52 - 1 - dy
        left = 20 + dy
        right = 44 - dy
        for x in range(left, right):
            c[y][x] = TRANSPARENT
        if 0 <= y < SIZE:
            for t in range(4):
                if 0 <= left - t < SIZE:
                    c[y][left - t] = color
                if 0 <= right + t < SIZE:
                    c[y][right + t] = color
    return c


def main() -> None:
    out_dir = Path(__file__).resolve().parent.parent / "miniprogram" / "assets" / "icons"
    write_png(out_dir / "today.png", draw_today_icon(INK))
    write_png(out_dir / "today-active.png", draw_today_icon(VERMILION))
    write_png(out_dir / "archive.png", draw_archive_icon(INK))
    write_png(out_dir / "archive-active.png", draw_archive_icon(VERMILION))
    write_png(out_dir / "profile.png", draw_profile_icon(INK))
    write_png(out_dir / "profile-active.png", draw_profile_icon(VERMILION))
    print(f"Generated 6 zero-blue TabBar PNG icons in {out_dir}")


if __name__ == "__main__":
    main()
