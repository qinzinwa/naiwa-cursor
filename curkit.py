# -*- coding: utf-8 -*-
# Copyright (c) 2026 qinzinwa
# SPDX-License-Identifier: MIT
# Project: https://github.com/qinzinwa/naiwa-cursor
"""奶蛙指针 · CUR 文件读写与缩放工具（纯 Python + Pillow）。

提供:
    list_entries(path)  列出 .cur 内部所有图像与热点
    resize_cur(src, dst, factor)  按比例缩放整个 .cur（含热点等比缩放）
    decode_entry(data)  解析单个 CUR 条目 (PNG 或 32bpp BMP+DIB)
    encode_dib(rgba)    把 RGBA 图编码为 32bpp BMP DIB + AND 掩码
    write_cur(path, frames)
"""
from __future__ import annotations

import io
import struct
from typing import List, Tuple

from PIL import BmpImagePlugin, Image, ImageFile

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_DIM = 256


# --------------------------------------------------------------------------
# 解析
# --------------------------------------------------------------------------
def parse_cur(data: bytes) -> List[dict]:
    """返回 .cur 内部条目列表。"""
    reserved, ctype, count = struct.unpack("<HHH", data[:6])
    if ctype != 2:
        raise ValueError("不是有效的 CUR 文件（type != 2）")
    entries = []
    off = 6
    for _ in range(count):
        w, h, colors, res, hotx, hoty, size, offset = struct.unpack(
            "<BBBBHHII", data[off:off + 16]
        )
        off += 16
        entries.append(
            {
                "width": w or 256,
                "height": h or 256,
                "hotx": hotx,
                "hoty": hoty,
                "size": size,
                "offset": offset,
            }
        )
    return entries


def list_entries(path: str) -> List[dict]:
    with open(path, "rb") as fh:
        return parse_cur(fh.read())


# --------------------------------------------------------------------------
# 解码
# --------------------------------------------------------------------------
def _decode_dib(data: bytes) -> Image.Image:
    """解析 ICO/CUR 中的 32bpp BMP DIB（XOR + AND 掩码）。"""
    im = BmpImagePlugin.DibImageFile(io.BytesIO(data))
    w, h = im.size
    real_h = h // 2
    im._size = (w, real_h)
    d, e, offset, args = im.tile[0]
    im.tile[0] = ImageFile._Tile(d, (0, 0) + (w, real_h), offset, args)
    im.load()
    im = im.convert("RGBA")

    # 32bpp 时第 4 字节即 alpha（Pillow 的 IcoImagePlugin 同样做法）
    try:
        alpha_bytes = data[offset:offset + w * real_h * 4][3::4]
        if len(alpha_bytes) == w * real_h:
            mask = Image.frombuffer(
                "L", (w, real_h), alpha_bytes, "raw", ("L", 0, -1)
            )
            im.putalpha(mask)
    except Exception:  # pragma: no cover - 容错，保持 RGB
        pass
    return im


def decode_entry(data: bytes) -> Image.Image:
    if data[:8] == PNG_MAGIC:
        im = Image.open(io.BytesIO(data))
        im.load()
        return im.convert("RGBA")
    return _decode_dib(data)


# --------------------------------------------------------------------------
# 编码
# --------------------------------------------------------------------------
def encode_dib(rgba: Image.Image) -> bytes:
    """RGBA -> 32bpp BMP DIB（含 AND 掩码），与仓库原文件的编码保持一致。"""
    rgba = rgba.convert("RGBA")
    w, h = rgba.size
    raw = rgba.tobytes()  # 顶层到底层，每像素 RGBA
    stride = w * 4

    out = bytearray()
    for y in range(h - 1, -1, -1):  # BMP 自下而上
        row = bytearray(raw[y * stride:(y + 1) * stride])
        r = bytes(row[0::4])
        row[0::4] = bytes(row[2::4])
        row[2::4] = r
        out += row

    # AND 掩码（1bpp，每行按 4 字节对齐，全 0 = 全部不透明）
    mask_stride = ((w + 31) // 32) * 4
    out += bytes(mask_stride * h)

    header = struct.pack(
        "<IiiHHIIiiII",
        40,        # biSize
        w,         # biWidth
        h * 2,     # biHeight（颜色 + 掩码）
        1,         # biPlanes
        32,        # biBitCount
        0,         # biCompression = BI_RGB
        0,         # biSizeImage
        0, 0,      # ppm
        0, 0,      # 调色板
    )
    return bytes(header) + bytes(out)


def write_cur(path: str, frames: List[Tuple[Image.Image, int, int]]) -> None:
    """写出 .cur（type=2）。frames = [(RGBA 图, hotx, hoty), ...]"""
    blobs = []
    for rgba, hotx, hoty in frames:
        blobs.append(encode_dib(rgba))

    header = struct.pack("<HHH", 0, 2, len(blobs))
    offset = 6 + 16 * len(blobs)
    dir_bytes = bytearray()
    payload = bytearray()
    for (rgba, hotx, hoty), blob in zip(frames, blobs):
        w, h = rgba.size
        dir_bytes += struct.pack(
            "<BBBBHHII",
            w if w < MAX_DIM else 0,
            h if h < MAX_DIM else 0,
            0,          # bColorCount
            0,          # bReserved
            max(0, min(hotx, w - 1)),
            max(0, min(hoty, h - 1)),
            len(blob),
            offset,
        )
        offset += len(blob)
        payload += blob

    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(dir_bytes)
        fh.write(payload)


# --------------------------------------------------------------------------
# 缩放
# --------------------------------------------------------------------------
def resize_cur(src: str, dst: str, factor: float) -> List[dict]:
    """按 factor 缩放 .cur，输出到 dst。返回新文件条目信息。

    放大（factor > 1）时统一取文件里最大的那张原始帧作素材源缩放，
    而不是把小图硬拉大，这样放大后的指针不会糊。
    """
    with open(src, "rb") as fh:
        data = fh.read()
    entries = parse_cur(data)

    master = None
    if factor > 1.0:
        biggest = max(entries, key=lambda e: e["width"])
        blob = data[biggest["offset"]:biggest["offset"] + biggest["size"]]
        try:
            master = (decode_entry(blob), biggest)
        except Exception:
            master = None

    frames = []
    infos = []
    for entry in entries:
        blob = data[entry["offset"]:entry["offset"] + entry["size"]]
        image = decode_entry(blob)
        w, h = image.size

        new_w = min(MAX_DIM, max(1, int(round(w * factor))))
        new_h = min(MAX_DIM, max(1, int(round(h * factor))))

        if master is not None:
            m_img, m_entry = master
            mw, mh = m_img.size
            new_img = m_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            hotx = int(round(m_entry["hotx"] * new_w / float(mw)))
            hoty = int(round(m_entry["hoty"] * new_h / float(mh)))
        else:
            if new_w == w and new_h == h:
                new_img = image
            else:
                new_img = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
            ratio_x = new_w / float(w)
            ratio_y = new_h / float(h)
            hotx = int(round(entry["hotx"] * ratio_x))
            hoty = int(round(entry["hoty"] * ratio_y))
        hotx = max(0, min(hotx, new_w - 1))
        hoty = max(0, min(hoty, new_h - 1))

        frames.append((new_img, hotx, hoty))
        infos.append(
            {
                "width": new_w,
                "height": new_h,
                "hotx": hotx,
                "hoty": hoty,
                "origin": "%dx%d" % (w, h),
            }
        )

    write_cur(dst, frames)
    return infos
