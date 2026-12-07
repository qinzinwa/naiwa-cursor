# -*- coding: utf-8 -*-
# Copyright (c) 2026 qinzinwa
# SPDX-License-Identifier: MIT
# Project: https://github.com/qinzinwa/naiwa-cursor
"""把 GUI 打包成单文件 exe（PyInstaller）。

用法：
    python build_exe.py

产物：dist\\奶蛙指针安装器.exe（单文件，双击即用）
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RES_DIR = Path(__file__).resolve().parent
APP_NAME = "奶蛙指针安装器"
ENTRY = "naiwa_cursor_gui.py"


def main() -> int:
    if shutil.which("pyinstaller") is None:
        print("未找到 pyinstaller，请先执行： pip install pyinstaller")
        return 1

    cur_files = sorted(RES_DIR.glob("*.cur"))
    if not cur_files:
        print("找不到 .cur 指针文件")
        return 1

    add_data = []
    # 17 个 .cur 约 6MB，压成 zip 约 1.7MB，运行时会自动解压
    zip_dir = Path(tempfile.mkdtemp(prefix="naiwa_zip_"))
    zip_path = zip_dir / "cursors.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in cur_files:
            zf.write(p, p.name)
    print("指针压缩包：%.2f MB -> %.2f MB" % (
        sum(p.stat().st_size for p in cur_files) / 1048576,
        zip_path.stat().st_size / 1048576,
    ))
    add_data.append("%s:%s" % (zip_path, "."))
    for extra in ("qinzinwa_mono.png", "naiwa_icon.png", "naiwa_icon.ico"):
        p = RES_DIR / extra
        if p.exists():
            add_data.append("%s:%s" % (p, "."))
    # 启动动画素材（奶蛙抱着鼠标指针降临）
    assets_dir = RES_DIR / "assets"
    if assets_dir.is_dir():
        for png in sorted(assets_dir.glob("*.png")):
            add_data.append("%s:%s" % (png, "assets"))

    debug_console = os.environ.get("NAIWA_CONSOLE") == "1"
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console" if debug_console else "--noconsole",
        "--name", APP_NAME + ("_dbg" if debug_console else ""),
        "--icon", str(RES_DIR / "naiwa_icon.ico"),
        "--version-file", str(RES_DIR / "version_info.txt"),
        "--distpath", str(RES_DIR / ("dist_dbg" if debug_console else "dist")),
        "--workpath", str(RES_DIR / ("build_dbg" if debug_console else "build")),
        "--specpath", str(RES_DIR / ("build_dbg" if debug_console else "build")),
    ]
    # 剔除用不到的模块，显著减小体积（只用 Pillow 的 PNG / BMP 插件）
    excludes = [
        "PIL.ImageShow", "PIL.ImageQt",
        "PIL._avif", "PIL.AvifImagePlugin", "PIL._imagingcms", "PIL.ImageCms",
        "ssl", "_ssl",
        "PIL.JpegImagePlugin", "PIL.Jpeg2KImagePlugin", "PIL.TiffImagePlugin",
        "PIL.WebPImagePlugin", "PIL.GifImagePlugin", "PIL.FliImagePlugin",
        "PIL.MpoImagePlugin", "PIL.PsdImagePlugin", "PIL.FpxImagePlugin",
        "PIL.DcxImagePlugin", "PIL.EpsImagePlugin", "PIL.HpxImagePlugin",
        "PIL.Jbig2ImagePlugin", "PIL.SpiderImagePlugin", "PIL.XbmImagePlugin",
        "PIL.XpmImagePlugin", "PIL.IcqImagePlugin", "PIL.MicImagePlugin",
        "PIL.PcxImagePlugin", "PIL.SgiImagePlugin", "PIL.TgaImagePlugin",
        "PIL.IbmImagePlugin", "PIL.SunImagePlugin",
        "numpy", "scipy", "matplotlib", "pytest", "setuptools",
        "tkinter.test", "test",
    ]
    for mod in excludes:
        cmd += ["--exclude-module", mod]
    for item in add_data:
        cmd += ["--add-data", item]
    cmd.append(str(RES_DIR / ENTRY))

    print("执行：", " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(RES_DIR))
    if result.returncode != 0:
        return result.returncode

    exe = RES_DIR / "dist" / (APP_NAME + ".exe")
    if exe.exists():
        print("\n打包完成：%s（%.1f MB）" % (exe, exe.stat().st_size / 1024 / 1024))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
