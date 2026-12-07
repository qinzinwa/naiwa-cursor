# -*- coding: utf-8 -*-
# Copyright (c) 2026 qinzinwa
# SPDX-License-Identifier: MIT
# Project: https://github.com/qinzinwa/naiwa-cursor
"""生成应用图标（奶蛙抱着大箭头）。

输出：
    naiwa_icon.png   256x256（窗口图标）
    naiwa_icon.ico   16~256 多尺寸（桌面快捷方式 / 任务栏）

用法： python make_icon.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

RES_DIR = Path(__file__).resolve().parent
MASTER = RES_DIR / "cursor_assets" / "masters" / "normal_select.png"

BG_TOP = (28, 33, 45)
BG_BOTTOM = (11, 13, 18)
ACCENT = (163, 230, 53)
SIZE = 256


def rounded_bg(size: int) -> Image.Image:
    """圆角深色渐变底板。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / max(1, size - 1)
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        draw.line([(0, y), (size, y)], fill=color + (255,))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255
    )
    img.paste(grad, (0, 0), mask)

    # 内侧一点亮色描边
    edge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        [1, 1, size - 2, size - 2], radius=int(size * 0.21),
        outline=ACCENT + (70,), width=max(1, size // 64),
    )
    img.alpha_composite(edge)
    return img


def build() -> Image.Image:
    base = rounded_bg(SIZE)
    frog = Image.open(MASTER).convert("RGBA")

    # 裁掉透明边，让主体更饱满
    bbox = frog.getbbox()
    if bbox:
        frog = frog.crop(bbox)

    target = int(SIZE * 0.94)
    frog.thumbnail((target, target), Image.Resampling.LANCZOS)
    x = (SIZE - frog.size[0]) // 2
    y = (SIZE - frog.size[1]) // 2

    # 轻微投影
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow.paste(frog, (x, y + 5), frog)
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))
    base.alpha_composite(shadow)

    # 高光轮廓，避免深色底上边缘发糊
    edge = frog.split()[3].filter(ImageFilter.FIND_EDGES).point(lambda v: 90 if v > 40 else 0)
    edge = Image.merge("RGBA", (
        Image.new("L", frog.size, 255), Image.new("L", frog.size, 255),
        Image.new("L", frog.size, 255), edge,
    ))
    base.alpha_composite(Image.composite(
        Image.new("RGBA", frog.size, (255, 255, 255, 60)), Image.new("RGBA", frog.size, (0, 0, 0, 0)),
        edge.split()[3],
    ), (x, y))
    base.alpha_composite(frog, (x, y))
    return base


def main() -> None:
    icon = build()
    icon.save(RES_DIR / "naiwa_icon.png")
    sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    icon.save(RES_DIR / "naiwa_icon.ico", sizes=sizes, bitmap_format="bmp")
    print("已生成 naiwa_icon.png / naiwa_icon.ico")


if __name__ == "__main__":
    main()
