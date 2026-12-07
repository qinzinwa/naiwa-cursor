# -*- coding: utf-8 -*-
# Copyright (c) 2026 qinzinwa
# SPDX-License-Identifier: MIT
# Project: https://github.com/qinzinwa/naiwa-cursor
"""生成开场动画素材（神秘召唤仪式）。

产物（assets/）：
    void_bg.png      虚空背景（深色渐变 + 星点 + 淡淡星云）
    vignette.png     暗角遮罩（四周压暗）
    frog_00..05      奶蛙呼吸帧（显现时由画布连续缩放，无需小尺寸帧）

其余效果（魔法阵、粒子漩涡、弧光、爆发光芒）全部用 Tk 画布矢量绘制，
既清晰又几乎不占体积。

原因：打包时 build_exe.py 排除了 PIL.WebPImagePlugin，exe 内无法解码 WebP，
所以仓库里统一使用 PNG。

用法：
    python make_anim_assets.py
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

RES_DIR = Path(__file__).resolve().parent
OUT_DIR = RES_DIR / "assets"

CANVAS = 800
CANVAS_H = 700
FROG_FRAMES = 6
FROG_H = 360


def make_bg() -> None:
    """虚空背景：深蓝紫渐变 + 星点 + 淡星云。"""
    w, h = CANVAS, CANVAS_H
    bg = Image.new("RGBA", (w, h), (6, 7, 13, 255))
    draw = ImageDraw.Draw(bg)
    for y in range(h):
        t = y / float(h - 1)
        r = int(10 + 14 * (1 - t))
        g = int(11 + 12 * (1 - t))
        b = int(24 + 22 * (1 - t))
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))

    # 淡紫星云
    cloud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cloud)
    cd.ellipse([-120, 40, 420, 400], fill=(48, 40, 92, 60))
    cd.ellipse([420, 200, 940, 620], fill=(30, 44, 84, 55))
    cloud = cloud.filter(ImageFilter.GaussianBlur(120))
    bg = Image.alpha_composite(bg, cloud)

    # 星点（确定性随机，保证每次生成一致）
    seed = 20241207
    for _ in range(300):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % w
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % h
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        a = 26 + seed % 130
        rad = 1 if a < 125 else 2
        dot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(dot).ellipse([x - rad, y - rad, x + rad, y + rad],
                                    fill=(214, 226, 255, a))
        bg = Image.alpha_composite(bg, dot.filter(ImageFilter.GaussianBlur(0.5)))

    bg.save(OUT_DIR / "void_bg.png", optimize=True)


def make_vignette() -> None:
    """暗角遮罩：四周压暗，突出中心。"""
    w, h = CANVAS, CANVAS_H
    vig = Image.new("L", (w, h), 0)
    grad = Image.radial_gradient("L").resize((w, h), Image.Resampling.BILINEAR)
    # radial_gradient 中心 0、边缘 255 -> 取反得到中心亮
    grad = Image.eval(grad, lambda v: 255 - v)
    vig = Image.eval(grad, lambda v: int(max(0.0, (v / 255.0 - 0.34) / 0.66) ** 1.7 * 205))
    mask = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mask.putalpha(vig)
    mask.save(OUT_DIR / "vignette.png", optimize=True)


def _recolor_arrow(frog: Image.Image) -> Image.Image:
    """把奶蛙抱着的箭头从深炭灰改成发光的金属渐变。

    母版里的箭头接近纯黑（#3a3a3e），放在暗色开场背景上会变成一个黑洞。
    这里用 floodfill 找到箭头填充区域，替换成由浅到深的银蓝金属色。
    """
    w, h = frog.size
    px = frog.load()

    # 找一个箭头填充区的种子点（深灰、亮度适中、位于画面左侧）
    seed = None
    for y in range(h // 5, h * 3 // 4):
        for x in range(w // 5, w // 2):
            r, g, b, a = px[x, y]
            if a > 200 and 30 <= r <= 95 and abs(r - g) <= 14 and abs(g - b) <= 14:
                seed = (x, y)
                break
        if seed:
            break
    if seed is None:
        return frog

    # 用亮度图做连通域扩散，避开蛙身、眼睛与白边
    lum = Image.new("L", (w, h), 0)
    lum_px = lum.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 128:
                lum_px[x, y] = (r * 299 + g * 587 + b * 114) // 1000
    ImageDraw.floodfill(lum, seed, 255, thresh=14)
    mask = lum.point(lambda v: 255 if v == 255 else 0)

    top = (238, 246, 255)
    bottom = (128, 158, 196)
    out = frog.copy()
    o_px = out.load()
    m_px = mask.load()
    for y in range(h):
        t = y / float(max(1, h - 1))
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            if m_px[x, y]:
                r, g, b, a = o_px[x, y]
                o_px[x, y] = (col[0], col[1], col[2], a)
    return out


def make_frog() -> None:
    """奶蛙抱着大箭头指针（1024 母版），做呼吸缩放。"""
    src = RES_DIR / "cursor_assets" / "masters" / "normal_select.png"
    frog = _recolor_arrow(Image.open(src).convert("RGBA"))
    bbox = frog.getbbox()
    if bbox:
        frog = frog.crop(bbox)

    for i in range(FROG_FRAMES):
        t = i / float(FROG_FRAMES - 1)
        # 1.0 -> 1.035 -> 1.0 的平滑呼吸
        s = 1.0 + 0.035 * math.sin(t * 2 * math.pi)
        h = int(FROG_H * s)
        w = max(1, int(frog.size[0] * h / frog.size[1]))
        img = frog.resize((w, h), Image.Resampling.LANCZOS)
        img.save(OUT_DIR / ("frog_%02d.png" % i), optimize=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_bg()
    print("虚空背景完成")
    make_vignette()
    print("暗角完成")
    make_frog()
    print("奶蛙 %d 帧完成" % FROG_FRAMES)


if __name__ == "__main__":
    main()
