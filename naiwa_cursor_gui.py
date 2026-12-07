# -*- coding: utf-8 -*-
# Copyright (c) 2026 qinzinwa
# SPDX-License-Identifier: MIT
# Project: https://github.com/qinzinwa/naiwa-cursor
"""奶蛙指针安装器 · Tkinter 图形界面

功能：
    · 一键安装 / 一键还原（卸载）Windows 奶蛙鼠标指针皮肤
    · 调整鼠标指针大小（重新生成 .cur 并同步系统基准尺寸）
    · 当前状态显示
    · 右上角汉堡菜单：开源致谢 / 关于 / 联系我
    · 安装成功后弹窗：点我加入粉丝群（QQ 群 963996530）

依赖：Python 3.9+、tkinter、Pillow

许可：程序源代码采用 MIT 协议。
本程序包含上游项目的 .cur 光标文件（未标注许可协议，著作权状态无法确认），
相关声明见仓库 CREDITS.md。
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
from pathlib import Path

try:
    import winreg
except ImportError:  # pragma: no cover - 非 Windows
    winreg = None

try:
    import tkinter as tk
    from tkinter import font as tkfont
except ImportError:  # pragma: no cover
    tk = None

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover
    Image = None
    ImageTk = None

import curkit

# --------------------------------------------------------------------------
# 常量
# --------------------------------------------------------------------------
APP_NAME = "奶蛙指针安装器"
APP_VERSION = "v1.0"
SCHEME_NAME = "NaiwaCursors"

# 打包成 exe 后，资源在 PyInstaller 的临时解压目录里
if getattr(sys, "frozen", False):
    RES_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    RES_DIR = Path(__file__).resolve().parent

REPO_URL = "https://github.com/65636/naiwa-cursor/"        # 上游：光标素材来源
PROJECT_URL = "https://github.com/qinzinwa/naiwa-cursor"  # 本项目：安装器源码
GROUP_NAME = "【哈基米集团】"
GROUP_URL = "https://qm.qq.com/q/L9KTPooK8U"
GROUP_NUMBER = "963996530"
CONTACT_EMAIL = "it@0z.hk"

# 17 种指针状态 -> 仓库文件名（顺序与 Windows 主题顺序一致）
CURSOR_ROLES = [
    ("Arrow", "normal_select.cur"),
    ("Help", "help_select.cur"),
    ("AppStarting", "working_in_background.cur"),
    ("Wait", "busy.cur"),
    ("Crosshair", "precision_select.cur"),
    ("IBeam", "text_select.cur"),
    ("NWPen", "handwriting.cur"),
    ("No", "unavailable.cur"),
    ("SizeNS", "vertical_resize.cur"),
    ("SizeWE", "horizontal_resize.cur"),
    ("SizeNWSE", "diagonal_resize_nwse.cur"),
    ("SizeNESW", "diagonal_resize_nesw.cur"),
    ("SizeAll", "move.cur"),
    ("UpArrow", "alternate_select.cur"),
    ("Hand", "link_select.cur"),
    ("Pin", "location_select.cur"),
    ("Person", "person_select.cur"),
]

# 大小档位（10 挡）：名称 -> (缩放倍率, 说明)
SIZE_OPTIONS = [
    ("标准", 1.0, "32px"),
    ("小", 1.25, "40px"),
    ("中", 1.5, "48px"),
    ("偏大", 1.75, "56px"),
    ("大", 2.0, "64px"),
    ("较大", 2.25, "72px"),
    ("超大", 2.5, "80px"),
    ("特大", 3.0, "96px"),
    ("巨大", 3.5, "112px"),
    ("最大", 4.0, "128px"),
]

# 主题
BG = "#0e1015"
CARD = "#171a22"
CARD2 = "#1e222c"
FG = "#eceef5"
MUTED = "#8b93a7"
ACCENT = "#a3e635"
ACCENT2 = "#2a3040"
DANGER = "#f87171"
OK = "#4ade80"


# 启动动画素材（由 make_anim_assets.py 从 1024 母版生成）
ASSET_DIR = RES_DIR / "assets"
INTRO_W = 800
INTRO_H = 700
INTRO_FROG = 6
INTRO_FPS = 30
INTRO_SECONDS = 5.6

# --------------------------------------------------------------------------
# 字体：思源黑体（Source Han Sans）优先，逐级回退
# --------------------------------------------------------------------------
# 本机装有 Adobe 思源黑体时，Tk 里的家族名是注册名「思源黑体 CN Regular」；
# 其它环境可能是「Source Han Sans SC/CN」或开源同源的「Noto Sans SC」。
# 都没有则退回微软雅黑，保证始终有可显示的中文字体。
FONT_CANDIDATES = (
    "思源黑体 CN Regular",
    "Source Han Sans CN",
    "Source Han Sans SC",
    "Noto Sans SC",
    "Microsoft YaHei UI",
)
FONT_FALLBACK = "Microsoft YaHei UI"

# 思源黑体没有的符号字形（☰ / ✔），改用思源支持的等价符号
GLYPH_MENU = "≡"
GLYPH_OK = "✓"


def _pick_font_family() -> str:
    """在已安装字体中挑选思源黑体，没有则回退。"""
    if tk is None:
        return FONT_FALLBACK
    try:
        import tkinter.font as tkfont
        available = set(tkfont.families())
    except Exception:
        return FONT_FALLBACK
    for name in FONT_CANDIDATES:
        if name in available:
            return name
    return FONT_FALLBACK


# 实际使用的字体家族名，在 App 启动时根据本机字体解析
UI_FONT = FONT_FALLBACK


def fnt(size, weight=None):
    """构造 Tk 字体元组，统一使用思源黑体。"""
    if weight:
        return (UI_FONT, size, weight)
    return (UI_FONT, size)


# --------------------------------------------------------------------------
# 神秘仪式配色
VOID = "#06070c"
CYAN = "#7fe3ff"
VIOLET = "#b39cff"
GOLD = "#ffd479"
PALE = "#fff4dc"

# 星尘亮度分级（画布无透明通道，用颜色深浅模拟闪烁）
MOTE_COLORS = ("#3a3f52", "#8a7a55", "#ffe9ad")


def install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "Microsoft" / "Windows" / "Cursors" / SCHEME_NAME


def source_dir() -> Path:
    """原始 .cur 所在目录。

    源码运行时就是仓库目录；打包成单文件 exe 后，指针以 cursors.zip 随包携带，
    首次运行时解压到 %LOCALAPPDATA%\\NaiwaCursorSource 缓存。
    """
    if (RES_DIR / "normal_select.cur").exists():
        return RES_DIR
    archive = RES_DIR / "cursors.zip"
    if archive.exists():
        base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
        target = Path(base) / "NaiwaCursorSource"
        if any(not (target / name).exists() for _role, name in CURSOR_ROLES):
            target.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(target)
        return target
    return RES_DIR


def state_file() -> Path:
    return install_dir() / "state.json"


# --------------------------------------------------------------------------
# 系统交互（注册表 / 刷新）
# --------------------------------------------------------------------------
def refresh_cursors() -> None:
    """通知系统重新载入指针。"""
    try:
        import ctypes

        ctypes.windll.user32.SystemParametersInfoW(0x0057, 0, None, 0x0002)
    except Exception:
        pass


def _cursor_key(write: bool = False):
    return winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER,
        r"Control Panel\Cursors",
        0,
        winreg.KEY_READ | (winreg.KEY_WRITE if write else 0),
    )


def read_scheme_name() -> str:
    if winreg is None:
        return ""
    try:
        with _cursor_key() as key:
            value, _ = winreg.QueryValueEx(key, "")
            return str(value)
    except OSError:
        return ""


def read_cursor_base_size() -> int:
    if winreg is None:
        return 32
    try:
        with _cursor_key() as key:
            value, _ = winreg.QueryValueEx(key, "CursorBaseSize")
            return int(value)
    except (OSError, ValueError):
        return 32


def write_cursor_base_size(size: int) -> None:
    if winreg is None:
        return
    try:
        with _cursor_key(write=True) as key:
            winreg.SetValueEx(key, "CursorBaseSize", 0, winreg.REG_DWORD, int(size))
    except OSError:
        pass


def default_scheme_paths() -> list[str]:
    """读取系统默认（Windows Aero / Windows 11）指针方案。"""
    if winreg is None:
        return []
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors\Schemes"
    for name in ("Windows Aero", "Windows 11", "Windows Default"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                value, _ = winreg.QueryValueEx(key, name)
                parts = [p.strip() for p in str(value).split(",") if p.strip()]
                if len(parts) >= len(CURSOR_ROLES):
                    return parts
        except OSError:
            continue
    return []


def install_scheme(files: dict[str, str]) -> None:
    """把指针方案写入当前用户注册表。"""
    role_names = [role for role, _ in CURSOR_ROLES]
    paths = [files[filename] for _role, filename in CURSOR_ROLES]
    with _cursor_key(write=True) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, SCHEME_NAME)
        for role, path in zip(role_names, paths):
            winreg.SetValueEx(key, role, 0, winreg.REG_SZ, path)
        winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 2)
        schemes = winreg.CreateKeyEx(key, "Schemes", 0, winreg.KEY_WRITE)
        with schemes:
            winreg.SetValueEx(schemes, SCHEME_NAME, 0, winreg.REG_SZ, ",".join(paths))


def restore_default_scheme() -> None:
    """恢复 Windows 默认指针方案。"""
    paths = default_scheme_paths()
    if not paths:
        raise RuntimeError("未能读取 Windows 默认指针方案")
    role_names = [role for role, _ in CURSOR_ROLES]
    with _cursor_key(write=True) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Windows Aero")
        for role, path in zip(role_names, paths):
            winreg.SetValueEx(key, role, 0, winreg.REG_SZ, path)
        winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 2)
        try:
            schemes = winreg.CreateKeyEx(key, "Schemes", 0, winreg.KEY_WRITE)
            with schemes:
                try:
                    winreg.DeleteValue(schemes, SCHEME_NAME)
                except OSError:
                    pass
        except OSError:
            pass


def is_installed() -> bool:
    return read_scheme_name() == SCHEME_NAME and install_dir().exists()


def snapshot_scheme() -> dict:
    """备份当前用户的指针方案（名称 + 17 个角色路径）。"""
    snap = {"name": read_scheme_name(), "paths": {}}
    try:
        with _cursor_key() as key:
            for role, _ in CURSOR_ROLES:
                try:
                    value, _ = winreg.QueryValueEx(key, role)
                    snap["paths"][role] = str(value)
                except OSError:
                    pass
    except OSError:
        pass
    return snap


def restore_snapshot(snap: dict) -> bool:
    """恢复备份的方案；无备份时返回 False。"""
    paths = snap.get("paths") or {}
    if not paths:
        return False
    name = snap.get("name") or "Windows Aero"
    with _cursor_key(write=True) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, name)
        for role, _ in CURSOR_ROLES:
            if role in paths:
                winreg.SetValueEx(key, role, 0, winreg.REG_SZ, paths[role])
        winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 2)
    return True


def saved_scale() -> float:
    try:
        data = json.loads(state_file().read_text(encoding="utf-8"))
        return float(data.get("scale", 1.0))
    except Exception:
        return 1.0


def saved_base_size() -> int:
    try:
        data = json.loads(state_file().read_text(encoding="utf-8"))
        return int(data.get("base_size_backup", 32))
    except Exception:
        return 32


# --------------------------------------------------------------------------
# 核心：生成并安装
# --------------------------------------------------------------------------
def build_cursors(scale: float, dest: Path, log=None) -> dict[str, str]:
    """按倍率生成缩放后的 .cur，返回 {文件名: 路径}。"""
    if Image is None:
        raise RuntimeError("缺少 Pillow 库，无法调整指针大小（pip install pillow）")
    dest.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    src_dir = source_dir()
    for _role, name in CURSOR_ROLES:
        src = src_dir / name
        if not src.exists():
            raise FileNotFoundError("缺少指针文件：%s" % name)
        out = dest / name
        if abs(scale - 1.0) < 1e-6:
            shutil.copyfile(src, out)
        else:
            curkit.resize_cur(str(src), str(out), scale)
        files[name] = str(out)
        if log:
            log("已生成 %s（%d%%）" % (name, int(scale * 100)))
    return files


def do_install(scale: float, log=None) -> str:
    dest = install_dir()
    backup = read_cursor_base_size()
    old_state = {}
    if state_file().exists():
        try:
            old_state = json.loads(state_file().read_text(encoding="utf-8"))
        except Exception:
            old_state = {}
    snapshot = old_state.get("backup_scheme") or snapshot_scheme()
    files = build_cursors(scale, dest, log)
    install_scheme(files)
    write_cursor_base_size(max(16, int(round(32 * scale))))
    state = {
        "scale": scale,
        "base_size_backup": backup,
        "backup_scheme": snapshot,
        "installed_at": __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
    }
    state_file().write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    refresh_cursors()
    if log:
        log("注册表已写入，方案名：%s" % SCHEME_NAME)
    return str(dest)


def do_uninstall(log=None) -> None:
    restored = False
    try:
        with open(state_file(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        restored = restore_snapshot(data.get("backup_scheme") or {})
    except Exception:
        restored = False
    if not restored:
        restore_default_scheme()
    write_cursor_base_size(saved_base_size())
    dest = install_dir()
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    refresh_cursors()
    if log:
        log("已恢复 Windows 默认指针方案")


def do_resize(scale: float, log=None) -> None:
    """仅调整大小（需已安装）。"""
    dest = install_dir()
    if not dest.exists():
        raise RuntimeError("尚未安装指针，请先点击「安装并应用」")
    files = build_cursors(scale, dest, log)
    install_scheme(files)
    write_cursor_base_size(max(16, int(round(32 * scale))))
    data = json.loads(state_file().read_text(encoding="utf-8")) if state_file().exists() else {}
    data["scale"] = scale
    data.setdefault("base_size_backup", 32)
    data.setdefault("backup_scheme", snapshot_scheme())
    state_file().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    refresh_cursors()
    if log:
        log("指针大小已更新为 %d%%" % int(scale * 100))


# --------------------------------------------------------------------------
# 界面
# --------------------------------------------------------------------------
class SizeSlider(tk.Canvas):
    """10 挡位滑块。

    特效：按下时旋钮放大 + 光晕环、拖动时已选档位高亮、松手后弹性吸附到最近档位。
    """

    def __init__(self, master, options, on_move, on_commit):
        super().__init__(master, height=72, bg=CARD, highlightthickness=0, bd=0)
        self.options = options
        self.n = len(options)
        self.on_move = on_move
        self.on_commit = on_commit
        self.pos = 0.0            # 连续位置 0..n-1
        self.target = 0.0
        self.press = 0.0          # 按下动画 0..1
        self.dragging = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._up)

    # ---------------- 几何 ----------------
    def _x(self, idx):
        w = max(self.winfo_width(), 1)
        pad = 26
        if self.n <= 1:
            return pad
        return pad + (w - 2 * pad) * (idx / float(self.n - 1))

    def _index_at(self, x):
        w = max(self.winfo_width(), 1)
        pad = 26
        span = w - 2 * pad
        if span <= 0:
            return 0.0
        v = (x - pad) / float(span) * (self.n - 1)
        return max(0.0, min(self.n - 1.0, v))

    def _scale_at(self, idx):
        """连续位置 -> 缩放倍率（相邻档位之间线性插值）。"""
        i = int(idx)
        frac = idx - i
        if i >= self.n - 1:
            return self.options[self.n - 1][1]
        a = self.options[i][1]
        b = self.options[i + 1][1]
        return a + (b - a) * frac

    # ---------------- 交互 ----------------
    def _down(self, event):
        self.dragging = True
        c = self._index_at(event.x)
        self.pos = c
        self.target = c
        self.on_move(self._scale_at(c))
        self._animate()

    def _drag(self, event):
        if not self.dragging:
            return
        c = self._index_at(event.x)
        self.pos = c
        self.target = c
        self.on_move(self._scale_at(c))
        self._draw()

    def _up(self, _event):
        if not self.dragging:
            return
        self.dragging = False
        idx = int(round(self.pos))
        self.target = float(idx)
        self.on_commit(idx)
        self._animate()

    def set_index(self, index, notify=True):
        """外部（如状态刷新）设置档位。"""
        idx = max(0, min(self.n - 1, index))
        self.pos = float(idx)
        self.target = float(idx)
        if notify:
            self.on_move(self.options[idx][1])
        self._draw()

    def index_of_scale(self, scale):
        best = 0
        best_d = None
        for i, (_name, s, _px) in enumerate(self.options):
            d = abs(s - scale)
            if best_d is None or d < best_d:
                best, best_d = i, d
        return best

    # ---------------- 动画 ----------------
    def _animate(self):
        moved = False
        if not self.dragging:
            diff = self.target - self.pos
            if abs(diff) > 0.001:
                self.pos += diff * 0.3
                moved = True
            else:
                self.pos = self.target
        p_target = 1.0 if self.dragging else 0.0
        if abs(p_target - self.press) > 0.01:
            self.press += (p_target - self.press) * 0.35
            moved = True
        else:
            self.press = p_target
        self._draw()
        if moved:
            self.after(16, self._animate)

    def _draw(self):
        self.delete("all")
        w = max(self.winfo_width(), 1)
        if w <= 1:
            return
        cy = 46
        x0 = self._x(0)
        x1 = self._x(self.n - 1)
        kx = self._x(self.pos)

        # 轨道
        self.create_line(x0, cy, x1, cy, fill=ACCENT2, width=7, capstyle="round")
        self.create_line(x0, cy, kx, cy, fill=ACCENT, width=7, capstyle="round")

        # 档位刻度
        for i in range(self.n):
            tx = self._x(i)
            passed = i <= self.pos + 0.001
            self.create_line(tx, cy - 12, tx, cy + 8,
                             fill=ACCENT if passed else "#333a4a", width=2)
            self.create_text(tx, cy + 22, text=self.options[i][2],
                             fill=FG if passed else "#5b6478",
                             font=fnt(7))

        # 旋钮（按下放大 + 光晕）
        r = 11 + 5 * self.press
        if self.press > 0.02:
            gr = r + 12 * self.press
            self.create_oval(kx - gr, cy - gr, kx + gr, cy + gr,
                             outline="#4a6b12", width=2)
            self.create_oval(kx - gr * 0.72, cy - gr * 0.72, kx + gr * 0.72, cy + gr * 0.72,
                             outline="#33500c", width=2)
        self.create_oval(kx - r, cy - r, kx + r, cy + r, fill=ACCENT, outline="#d9ff8a", width=2)
        self.create_oval(kx - r * 0.34, cy - r * 0.34, kx + r * 0.34, cy + r * 0.34,
                         fill="#171a22", outline="")


class Intro(tk.Frame):
    """开场动画层：一场神秘的「召唤仪式」，奶蛙抱着鼠标指针从圣光中降临。

    直接铺在主窗口里（不是单独弹窗），整个启动过程只有这一个窗口。

    时间线（秒）：
        0.0 ~ 1.1   虚空：只有远景星尘缓缓漂浮
        1.1 ~ 2.6   召唤阵浮现：多层法阵反向旋转，符文点亮
        2.6 ~ 3.9   聚能：粒子漩涡向心加速，弧光四射，阵眼发亮
        3.9 ~ 4.5   爆发：白光炸开，奶蛙自光中显形
        4.5 ~ 6.0   降世：奶蛙缓缓降落，环绕金光，标题浮现
        6.0 ~ 6.4   余韵：光晕收缩，画面交给主界面
    """

    def __init__(self, master, on_done):
        super().__init__(master, bg=VOID)
        self.on_done = on_done
        self.frame = 0
        self.started = time.time()
        self.photos = {"bg": None, "vignette": None, "frog": []}
        self._load_assets()

        self.canvas = tk.Canvas(self, width=INTRO_W, height=INTRO_H,
                                bg=VOID, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.motes = self._seed_motes()        # 远景漂浮星尘
        self.sparks = self._seed_sparks()      # 向心汇聚的粒子

        # 启动动画循环
        if not self.photos["bg"] and not self.photos["frog"]:
            self.after(60, self._finish)
        else:
            self.after(40, self._tick)

    # ---------------- 素材 ----------------
    def _load_assets(self):
        if Image is None or ImageTk is None:
            return

        def photo(name, size=None):
            p = ASSET_DIR / name
            if not p.exists():
                return None
            try:
                im = Image.open(p).convert("RGBA")
                if size:
                    im = im.resize(size, Image.Resampling.LANCZOS)
                return ImageTk.PhotoImage(im)
            except Exception:
                return None

        self.photos["bg"] = photo("void_bg.png", (INTRO_W, INTRO_H))
        self.photos["vignette"] = photo("vignette.png", (INTRO_W, INTRO_H))
        for i in range(INTRO_FROG):
            img = photo("frog_%02d.png" % i)
            if img is None:
                break
            self.photos["frog"].append(img)

    # ---------------- 随机粒子 ----------------
    def _seed_motes(self):
        """远景漂浮的星尘。"""
        seed = 987654321
        out = []
        for _ in range(70):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x = seed % INTRO_W
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            y = seed % INTRO_H
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            r = 1 + seed % 3
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            speed = 0.18 + (seed % 100) / 100.0 * 0.5
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            phase = seed % 628 / 100.0
            out.append([float(x), float(y), r, speed, phase])
        return out

    def _seed_sparks(self):
        """向心汇聚的粒子：起始角度、轨道半径、角速度、层级。"""
        seed = 424242
        out = []
        for i in range(90):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            ang = (seed % 10000) / 10000.0 * math.tau
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            rad = 130 + (seed % 1000) / 1000.0 * 260
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            spin = (0.25 + (seed % 100) / 100.0 * 0.75) * (1 if i % 3 else -1)
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            delay = (seed % 100) / 100.0 * 1.6
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            size = 1 + seed % 3
            out.append([ang, rad, spin, delay, size])
        return out

    # ---------------- 动画主循环 ----------------
    def _tick(self):
        if not self.winfo_exists():
            return
        self.frame += 1
        try:
            self._draw()
        except Exception:
            # 单帧出错不应该卡死动画，直接结束
            import traceback
            traceback.print_exc()
            self._finish()
            return
        if (time.time() - self.started) >= INTRO_SECONDS:
            self._finish()
            return
        self.after(max(1, int(1000 / INTRO_FPS)), self._tick)

    def _draw(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), INTRO_W)
        h = max(c.winfo_height(), INTRO_H)
        t = time.time() - self.started
        cx, cy = w / 2, h / 2

        if self.photos["bg"]:
            c.create_image(cx, cy, image=self.photos["bg"])

        # --- 阶段 1：虚空远景星尘 ---
        for m in self.motes:
            x, y, r, spd, phase = m
            y = y - spd * 2.0
            if y < -6:
                y = h + 6
            tw = 0.3 + 0.7 * abs(math.sin(t * 1.1 + phase))
            c.create_oval(x - r, y - r, x + r, y + r,
                          fill=MOTE_COLORS[min(2, int(tw * 3))], outline="")

        # --- 阶段 2：召唤阵浮现（爆发后逐渐消散）---
        circle_a = _clamp01((t - 0.8) / 1.2) * (1 - _clamp01((t - 3.5) / 0.8))
        charge = _clamp01((t - 2.2) / 1.1)
        if circle_a > 0.01:
            self._draw_magic_circle(c, cx, cy, t, circle_a, charge)

        # --- 阶段 3：向心汇聚的粒子 ---
        vortex = _clamp01((t - 1.6) / 1.6) * (1 - _clamp01((t - 3.4) / 0.6))
        if vortex > 0.01:
            self._draw_vortex(c, cx, cy, t, vortex)

        # --- 阶段 3：弧光 ---
        if 2.4 < t < 3.4:
            self._draw_arcs(c, cx, cy, t)

        # --- 阶段 4：爆发 ---
        burst = _clamp01((t - 3.1) / 0.6)
        if burst > 0:
            self._draw_burst(c, cx, cy, burst)

        # --- 阶段 4/5：奶蛙凝聚显形 ---
        appear = _clamp01((t - 3.15) / 0.95)
        if appear > 0:
            self._draw_frog(c, cx, cy, t, appear)

        # --- 阶段 5：标题 ---
        title = _clamp01((t - 4.3) / 1.0)
        if title > 0:
            c.create_text(cx, h - 96, text="奶 蛙 指 针 安 装 器",
                          fill=_mix(VOID, PALE, title),
                          font=fnt(24, "bold"))
            c.create_text(cx, h - 64, text="N A I W A   C U R S O R",
                          fill=_mix(VOID, GOLD, title * 0.85),
                          font=fnt(10))
            c.create_line(cx - 120, h - 79, cx + 120, h - 79,
                          fill=_mix(VOID, "#7a6234", title))

        # --- 暗角 ---
        if self.photos["vignette"]:
            self._vignette_img = self.photos["vignette"]
            c.create_image(cx, cy, image=self._vignette_img)

    # ---------------- 召唤阵 ----------------
    def _draw_magic_circle(self, c, cx, cy, t, alpha, charge):
        """多层反向旋转的法阵：外环符纹、中环刻度、内环三角、阵眼。"""
        base = min(c.winfo_width() or INTRO_W, c.winfo_height() or INTRO_H)
        R = base * 0.40

        spin1 = t * 14
        spin2 = -t * 21

        col_cyan = _mix(VOID, CYAN, alpha * 0.85)
        col_vio = _mix(VOID, VIOLET, alpha * 0.8)
        col_gold = _mix(VOID, GOLD, alpha * 0.7)

        # 外环：断续圆弧 + 外侧刻度
        for k in range(6):
            a0 = spin1 + k * 60
            c.create_arc(cx - R, cy - R, cx + R, cy + R,
                         start=a0, extent=44, style="arc",
                         outline=col_cyan, width=2)
        for k in range(48):
            a = math.radians(spin1 * 0.5 + k * 7.5)
            r1 = R * 1.03
            r2 = R * (1.10 if k % 4 == 0 else 1.06)
            c.create_line(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                          cx + r2 * math.cos(a), cy + r2 * math.sin(a),
                          fill=col_cyan, width=1)

        # 中环：细线 + 反向旋转的符文方块
        c.create_oval(cx - R * 0.78, cy - R * 0.78, cx + R * 0.78, cy + R * 0.78,
                      outline=col_vio, width=1)
        for k in range(12):
            a = math.radians(spin2 + k * 30)
            rr = R * 0.86
            px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
            s = 4 + 2 * charge
            c.create_rectangle(px - s, py - s, px + s, py + s,
                               outline=col_vio, fill="", width=1)

        # 内环：两个反向三角（召唤阵标志）
        for k in range(2):
            a0 = math.radians(spin1 * 0.6 + k * 60)
            pts = []
            for j in range(3):
                a = a0 + math.radians(j * 120)
                rr = R * 0.56
                pts.extend([cx + rr * math.cos(a), cy + rr * math.sin(a)])
            c.create_line(*pts, fill=col_gold, width=1)

        # 阵眼：聚能时越来越亮
        core = _mix(VOID, GOLD, alpha * (0.25 + 0.75 * charge))
        rr = R * (0.10 + 0.05 * charge)
        c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                      outline=core, width=2)
        c.create_oval(cx - rr * 0.35, cy - rr * 0.35,
                      cx + rr * 0.35, cy + rr * 0.35,
                      fill=core, outline="")

    # ---------------- 粒子漩涡 ----------------
    def _draw_vortex(self, c, cx, cy, t, alpha):
        """粒子从四面八方螺旋收向阵眼。"""
        for ang, rad, spin, delay, size in self.sparks:
            p = (t - 2.0 - delay) * 0.55
            if p <= 0:
                continue
            k = min(1.0, p)
            # 半径随时间收缩，角速度随收缩加快
            r = rad * (1 - 0.88 * k)
            a = ang + spin * p * 3.4 * (0.4 + k)
            x = cx + r * math.cos(a)
            y = cy + r * math.sin(a) * 0.82
            fade = alpha * (1 - 0.35 * k)
            col = _mix(VOID, CYAN if k < 0.6 else GOLD, fade * 0.9)
            s = size * (1 + k * 1.4)
            c.create_oval(x - s, y - s, x + s, y + s, fill=col, outline="")
            # 拖尾
            if k > 0.15:
                r2 = r * 1.05
                a2 = a - spin * 0.10
                c.create_line(x, y,
                              cx + r2 * math.cos(a2), cy + r2 * math.sin(a2) * 0.82,
                              fill=_mix(VOID, VIOLET, fade * 0.5), width=1)

    # ---------------- 弧光 ----------------
    def _draw_arcs(self, c, cx, cy, t):
        """阵眼向外喷发的分叉闪电。"""
        base = min(c.winfo_width() or INTRO_W, c.winfo_height() or INTRO_H)
        R = base * 0.40
        intensity = _clamp01((t - 2.4) / 0.5) * (1 - _clamp01((t - 3.0) / 0.45))
        if intensity <= 0:
            return
        # 每一小段时间换一次形状
        seed = int(t * 20)
        for b in range(4):
            s = (seed * 7 + b * 977) & 0x7FFFFFFF
            # 4 条弧均匀分布在不同方位，避免挤在一起
            ang = (b * 90 + (s % 1000) / 1000.0 * 50) * math.pi / 180.0
            reach = R * (0.62 + (s % 300) / 1000.0 * 0.4)
            pts = [cx, cy]
            steps = 12
            for i in range(1, steps + 1):
                s2 = (s * 31 + i * 613) & 0x7FFFFFFF
                # 抖动幅度随向外递增，但整体收敛
                jitter = ((s2 % 1000) / 1000.0 - 0.5) * (12 + i * 1.6)
                rr = reach * i / steps
                a = ang + jitter / 110.0
                pts.extend([cx + rr * math.cos(a), cy + rr * math.sin(a)])
            # 外层辉光 + 内层亮芯
            c.create_line(*pts, fill=_mix(VOID, CYAN, intensity * 0.30),
                          width=10, smooth=True, splinesteps=24)
            c.create_line(*pts, fill=_mix(VOID, PALE, intensity * 0.8),
                          width=3, smooth=True, splinesteps=24)
            c.create_line(*pts, fill="#ffffff", width=1, smooth=True, splinesteps=24)

    # ---------------- 爆发 ----------------
    def _draw_burst(self, c, cx, cy, k):
        """白光炸开：扩散冲击环 + 短促的放射光芒。"""
        if k <= 0:
            return
        base = min(c.winfo_width() or INTRO_W, c.winfo_height() or INTRO_H)
        R = base * 0.40
        fade = (1 - k) ** 0.5

        # 冲击环（两道）
        for i, (mul, wd) in enumerate(((0.25 + k * 1.5, 3), (0.25 + k * 1.05, 2))):
            rr = R * mul
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline=_mix(VOID, "#dff2ff", fade * (0.85 - i * 0.3)), width=wd)

        # 放射光芒（短促、明亮，像闪光的星芒）
        rays = 22
        for i in range(rays):
            a = math.radians(i * (360.0 / rays) + k * 9)
            r0 = R * 0.08
            r1 = R * (0.45 + k * 1.35) * (0.55 + ((i * 37) % 100) / 100.0 * 0.45)
            c.create_line(cx + r0 * math.cos(a), cy + r0 * math.sin(a),
                          cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                          fill=_mix(VOID, "#9fd8ff", fade * 0.6), width=5)
            c.create_line(cx + r0 * math.cos(a), cy + r0 * math.sin(a),
                          cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                          fill=_mix(VOID, "#ffffff", fade * 0.95), width=2)

        # 中央白光球（多层递变，模拟辉光）
        glow = R * (0.12 + k * 0.7)
        for i in range(5):
            rr = glow * (1 + i * 0.26)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline=_mix(VOID, "#dff2ff", fade * (0.6 - i * 0.09)), width=3)
        core = R * 0.16 * (1 - k * 0.6)
        c.create_oval(cx - core, cy - core, cx + core, cy + core,
                      fill=_mix(VOID, "#ffffff", fade * 0.85), outline="")

    # ---------------- 奶蛙 ----------------
    def _draw_frog(self, c, cx, cy, t, appear):
        """光点凝聚 -> 显形放大 -> 定居阵心。"""
        base = min(c.winfo_width() or INTRO_W, c.winfo_height() or INTRO_H)
        R = base * 0.40

        # 显形前的小光点
        if appear < 0.45:
            k = appear / 0.45
            rr = R * 0.09 * (1 - k) + 5
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          fill=_mix(VOID, PALE, k), outline="")

        grow = _clamp01((appear - 0.25) / 0.75)
        # 从阵心缓缓上浮到最终位置
        settle = _clamp01((t - 3.6) / 1.2)
        ease = 1 - (1 - settle) ** 3
        y = cy + R * 0.26 * (1 - ease)

        # 背后的金色光环（多层递亮，模拟辉光）
        halo = _clamp01((t - 3.4) / 0.7)
        halo_r = R * (0.60 + 0.03 * math.sin(t * 1.7)) * (0.35 + 0.65 * grow)

        # 圣光：多层同心光环，由内向外递亮
        for i in range(6):
            rr = halo_r * (0.92 - i * 0.13)
            c.create_oval(cx - rr, cy - rr * 0.97, cx + rr, cy + rr * 0.97,
                          outline=_mix(VOID, "#ffe9a8", halo * (0.30 + i * 0.13)),
                          width=2)
        # 头顶光环
        if halo > 0:
            hy = y - R * 0.40
            hr = R * 0.15
            c.create_oval(cx - hr, hy - hr * 0.34, cx + hr, hy + hr * 0.34,
                          outline=_mix(VOID, GOLD, halo * 0.95), width=3)

        frogs = self.photos["frog"]
        if not frogs:
            return
        fi = int(t * 8) % INTRO_FROG
        img = frogs[fi]
        self._frog_img = img
        item = c.create_image(cx, y, image=img)
        # 用 canvas.scale 做连续缩放（显现时从小放大）
        if grow < 1.0:
            s = 0.12 + 0.88 * grow
            c.scale(item, cx, y, s, s)

    def _finish(self):
        try:
            self.on_done()
        finally:
            self.destroy()


def _mix(c1: str, c2: str, t: float) -> str:
    """两个 #rrggbb 之间线性插值。"""
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("%s %s" % (APP_NAME, APP_VERSION))
        self.configure(bg=BG)
        self.geometry("800x700")
        self.minsize(760, 660)

        # 字体：优先思源黑体，没有则回退
        global UI_FONT
        UI_FONT = _pick_font_family()

        self.scale = 1.0
        self._live_scale = 1.0
        self._logo_photo = None
        self._preview_photo = None
        self._preview_base = None
        self._preview_px = 48          # 预览当前显示的边长（用于滑动动画）
        self._preview_target = 48
        self._preview_after = None

        self._set_app_icon()
        self._build_header()
        self._build_body()
        self._build_footer()
        self.refresh_status()
        self._select_size(self.scale if is_installed() else 1.0)
        self._update_preview()

        # 开场动画：直接铺在主窗口上，结束后移除，露出下面的界面
        self.intro = Intro(self, self._intro_done)
        self.intro.place(x=0, y=0, relwidth=1, relheight=1)
        self.intro.lift()

    def _intro_done(self):
        """开场动画结束：移除动画层，界面已在下方就位。"""
        self.intro = None

    # ---------------- 顶栏 ----------------
    def _set_app_icon(self):
        """设置窗口图标（奶蛙抱着大箭头）。"""
        png = RES_DIR / "naiwa_icon.png"
        if png.exists():
            try:
                self._icon_photo = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._icon_photo)
            except Exception:
                pass
        ico = RES_DIR / "naiwa_icon.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception:
                pass

    def _logo_image(self, height, color):
        """把黑色 qinzinwa logo 染成指定颜色（深色背景上才看得见）。"""
        logo = RES_DIR / "qinzinwa_mono.png"
        im = Image.open(logo).convert("RGBA")
        width = max(1, int(height * im.size[0] / im.size[1]))
        im = im.resize((width, height), Image.Resampling.LANCZOS)
        alpha = im.getchannel("A")
        im = Image.new("RGBA", im.size, color)
        im.putalpha(alpha)
        return ImageTk.PhotoImage(im)

    def _build_header(self):
        header = tk.Frame(self, bg=CARD, height=76)
        header.pack(fill="x")
        header.pack_propagate(False)

        # 居中标题
        center = tk.Frame(header, bg=CARD)
        center.place(relx=0.5, rely=0.5, anchor="center")

        if Image is not None:
            logo = RES_DIR / "qinzinwa_mono.png"
            if logo.exists():
                try:
                    self._logo_photo = self._logo_image(38, FG)
                except Exception:
                    pass

        titles = tk.Frame(center, bg=CARD)
        titles.pack(side="left")
        tk.Label(titles, text=APP_NAME, bg=CARD, fg=FG,
                 font=fnt(17, "bold")).pack(anchor="w")
        tk.Label(titles, text="naiwa-cursor · 一键安装 / 还原 / 改大小", bg=CARD,
                 fg=MUTED, font=fnt(9)).pack(anchor="w")

        # 右上角汉堡菜单
        self.menu_btn = tk.Button(
            header, text=GLYPH_MENU, bg=CARD, fg=FG, bd=0, relief="flat",
            activebackground=CARD2, activeforeground=ACCENT,
            font=fnt(16), cursor="hand2",
            command=self.show_menu, highlightthickness=0,
        )
        self.menu_btn.place(relx=1.0, rely=0.5, anchor="e", x=-18)

        self.menu = tk.Menu(self, tearoff=0, bg=CARD2, fg=FG, activebackground=ACCENT,
                            activeforeground="#10130a", font=fnt(10),
                            borderwidth=0, relief="flat")
        self.menu.add_command(label="开源致谢", command=self.show_credits)
        self.menu.add_command(label="关于", command=self.show_about)
        self.menu.add_command(label="联系我", command=self.show_contact)
        self.menu.add_separator()
        self.menu.add_command(label="GitHub", command=self.open_github)
        self.menu.add_command(label="退出", command=self.destroy)

    def open_github(self):
        """打开本项目的 GitHub 仓库。"""
        webbrowser.open(PROJECT_URL)

    def show_menu(self):
        try:
            self.menu.tk_popup(self.menu_btn.winfo_rootx(),
                              self.menu_btn.winfo_rooty() + self.menu_btn.winfo_height())
        finally:
            self.menu.grab_release()

    # ---------------- 主体 ----------------
    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=(18, 6))

        # 状态卡片
        card1 = self._card(body)
        card1.pack(fill="x")
        tk.Label(card1, text="当前状态", bg=CARD, fg=MUTED,
                 font=fnt(10)).pack(anchor="w", padx=18, pady=(12, 0))
        self.status_value = tk.Label(card1, text="检测中…", bg=CARD, fg=OK,
                                     font=fnt(15, "bold"))
        self.status_value.pack(anchor="w", padx=18)
        self.status_detail = tk.Label(card1, text="", bg=CARD, fg=MUTED,
                                      font=fnt(9), justify="left")
        self.status_detail.pack(anchor="w", padx=18, pady=(0, 12))

        # 大小卡片
        card2 = self._card(body)
        card2.pack(fill="x", pady=(14, 0))
        tk.Label(card2, text="鼠标大小", bg=CARD, fg=MUTED,
                 font=fnt(10)).pack(anchor="w", padx=18, pady=(12, 6))

        row = tk.Frame(card2, bg=CARD)
        row.pack(fill="x", padx=18)

        left = tk.Frame(row, bg=CARD)
        left.pack(side="left", fill="x", expand=True)

        self.size_label = tk.Label(left, text="", bg=CARD, fg=ACCENT,
                                   font=fnt(13, "bold"),
                                   anchor="w")
        self.size_label.pack(anchor="w")

        self.slider = SizeSlider(left, SIZE_OPTIONS,
                                 self._on_slider_move, self._on_slider_commit)
        self.slider.pack(fill="x", pady=(2, 0))

        # 预览
        preview = tk.Frame(row, bg=CARD)
        preview.pack(side="right", padx=(10, 0))
        self.preview_canvas = tk.Canvas(preview, width=190, height=120, bg=CARD2,
                                        highlightthickness=0, bd=0)
        self.preview_canvas.pack()
        tk.Label(preview, text="预览（32px 基准）", bg=CARD, fg=MUTED,
                 font=fnt(8)).pack(pady=(4, 0))

        tk.Label(card2, text="提示：大小在「安装并应用」或「仅调整大小」时生效。",
                 bg=CARD, fg=MUTED, font=fnt(9)).pack(
            anchor="w", padx=18, pady=(8, 12))

        # 操作按钮
        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x", pady=(16, 0))
        self.btn_install = self._button(actions, "安装并应用", ACCENT, "#11150a",
                                        self.action_install)
        self.btn_install.pack(side="left", padx=(0, 10))
        self.btn_resize = self._button(actions, "仅调整大小", CARD2, FG, self.action_resize)
        self.btn_resize.pack(side="left", padx=(0, 10))
        self.btn_uninstall = self._button(actions, "卸载并还原", CARD2, DANGER,
                                           self.action_uninstall)
        self.btn_uninstall.pack(side="left")

        # 日志
        self.log_label = tk.Label(body, text="", bg=BG, fg=MUTED, anchor="w",
                                  justify="left", font=fnt(9))
        self.log_label.pack(fill="x", pady=(12, 0))

    def _card(self, parent):
        return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground="#242936")

    def _button(self, parent, text, bg, fg, command):
        return tk.Button(parent, text=text, bg=bg, fg=fg, bd=0, relief="flat",
                         activebackground=ACCENT2, activeforeground=ACCENT,
                         font=fnt(11, "bold"), cursor="hand2",
                         padx=20, pady=11, command=command)

    # ---------------- 底栏 ----------------
    def _build_footer(self):
        footer = tk.Frame(self, bg=BG, height=34)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        tk.Label(footer, text="仅供学习交流 · Windows 10/11", bg=BG, fg="#4d5568",
                 font=fnt(8)).pack(side="left", padx=24)
        # logo 放在右下角、“Powered by”文字的右边
        if Image is not None and (RES_DIR / "qinzinwa_mono.png").exists():
            try:
                self._footer_photo = self._logo_image(15, "#8b93a7")
                tk.Label(footer, image=self._footer_photo, bg=BG, bd=0).pack(
                    side="right", padx=(8, 24))
            except Exception:
                pass
        tk.Label(footer, text="Powered by", bg=BG, fg="#8b93a7",
                 font=fnt(10)).pack(side="right")

    # ---------------- 状态 / 预览 ----------------
    def refresh_status(self):
        installed = is_installed()
        if installed:
            scale = saved_scale()
            self.status_value.configure(text="已安装 · 奶蛙指针", fg=OK)
            self.status_detail.configure(
                text="方案：%s    基准大小：%d px（%d%%）\n安装目录：%s"
                     % (SCHEME_NAME, int(round(32 * scale)), int(scale * 100), install_dir())
            )
            self.scale = scale
        else:
            self.status_value.configure(text="未安装 · 当前为 Windows 默认指针", fg=MUTED)
            self.status_detail.configure(
                text="点击「安装并应用」即可一键换上 17 种奶蛙状态指针。\n安装仅修改当前用户设置，无需管理员权限。"
            )
        self._select_size(self.scale)

    def _select_size(self, factor: float):
        self.scale = factor
        self._live_scale = factor
        self.slider.set_index(self.slider.index_of_scale(factor), notify=False)
        self._update_size_label(factor)
        self._set_preview_target(factor)

    def _update_size_label(self, factor: float):
        """根据倍率显示当前档位名称与像素值。"""
        idx = self.slider.index_of_scale(factor)
        name, _scale, px = SIZE_OPTIONS[idx]
        shown_px = int(round(32 * factor))
        self.size_label.configure(text="%s　%d px（%d%%）" % (name, shown_px, int(factor * 100)))

    # ---------------- 滑块回调 ----------------
    def _on_slider_move(self, factor: float):
        """拖动过程中：实时更新文字与预览（连续插值）。"""
        self._live_scale = factor
        self._update_size_label(factor)
        self._set_preview_target(factor)

    def _on_slider_commit(self, index: int):
        """松手：吸附到档位并记住倍率。"""
        name, factor, px = SIZE_OPTIONS[index]
        self.scale = factor
        self._live_scale = factor
        self._update_size_label(factor)
        self._set_preview_target(factor)
        self.log("已选择：%s（%s，%d%%）" % (name, px, int(factor * 100)))

    # ---------------- 预览动画 ----------------
    def _set_preview_target(self, factor: float):
        target = max(20, min(88, int(round(32 * factor))))
        self._preview_target = target
        self._animate_preview()

    def _animate_preview(self):
        """弹性缓动：预览图平滑缩放。"""
        if self._preview_after is not None:
            try:
                self.after_cancel(self._preview_after)
            except Exception:
                pass
            self._preview_after = None
        cur = self._preview_px
        tgt = self._preview_target
        if abs(tgt - cur) < 1.2:
            self._preview_px = tgt
        else:
            self._preview_px = cur + (tgt - cur) * 0.28
            self._preview_after = self.after(16, self._animate_preview)
        self._update_preview()

    def _preview_base_image(self):
        if getattr(self, "_preview_base", None) is not None:
            return self._preview_base
        if Image is None:
            return None
        src = source_dir() / "normal_select.cur"
        if not src.exists():
            return None
        try:
            data = src.read_bytes()
            entries = curkit.list_entries(str(src))
            base = min(entries, key=lambda e: e["width"])
            blob = data[base["offset"]:base["offset"] + base["size"]]
            self._preview_base = curkit.decode_entry(blob)
        except Exception:
            self._preview_base = None
        return self._preview_base

    def _update_preview(self):
        canvas = self.preview_canvas
        canvas.delete("all")
        if Image is None:
            canvas.create_text(95, 60, text="缺少 Pillow", fill=MUTED)
            return
        im = self._preview_base_image()
        if im is None:
            canvas.create_text(95, 60, text="预览不可用", fill=MUTED)
            return
        try:
            px = max(16, int(self._preview_px))
            im = im.resize((px, px), Image.Resampling.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(im)
            canvas.create_image(95, 48, image=self._preview_photo)
            live = self._live_scale
            canvas.create_text(95, 106, text="%d px（%d%%）" % (int(round(32 * live)),
                                                                int(live * 100)),
                               fill=MUTED, font=fnt(8))
        except Exception:
            canvas.create_text(95, 60, text="预览不可用", fill=MUTED)

    def log(self, text: str):
        """线程安全的日志输出。"""
        try:
            self.after(0, lambda: self.log_label.configure(text=text))
        except Exception:
            pass

    # ---------------- 操作 ----------------
    def _busy(self, func, *args):
        """在后台线程执行耗时操作，避免界面卡死。"""
        def worker():
            try:
                func(*args)
            except Exception as exc:  # pragma: no cover
                self.after(0, lambda: self.log("失败：%s" % exc))
                self.after(0, self._error_dialog, "操作失败", str(exc))
            else:
                self.after(0, self.refresh_status)
            finally:
                self.after(0, self._enable_buttons)

        self.configure(cursor="watch")
        for btn in (self.btn_install, self.btn_resize, self.btn_uninstall):
            btn.configure(state="disabled")
        threading.Thread(target=worker, daemon=True).start()

    def _enable_buttons(self):
        self.configure(cursor="")
        for btn in (self.btn_install, self.btn_resize, self.btn_uninstall):
            btn.configure(state="normal")

    def action_install(self):
        def work():
            self.log("正在生成并安装指针…")
            path = do_install(self.scale, log=self.log)
            self.after(0, lambda: self._success_dialog(path))
        self._busy(work)

    def action_resize(self):
        def work():
            self.log("正在调整指针大小…")
            do_resize(self.scale, log=self.log)
            self.after(0, self._toast("指针大小已更新"))
            self.after(0, self._ask_logout)
        self._busy(work)

    def action_uninstall(self):
        def work():
            self.log("正在恢复 Windows 默认指针…")
            do_uninstall(log=self.log)
            self.after(0, lambda: self._toast("已恢复 Windows 默认指针"))
            self.after(0, self._ask_logout)
        self._busy(work)

    # ---------------- 注销提示 ----------------
    def _do_logout(self):
        """注销前的二次确认。"""
        body = ("即将注销当前 Windows 账户。\n\n"
                "· 注销会立即结束当前会话，请先保存所有工作\n"
                "· 注销后重新登录，即可看到新的指针大小\n"
                "· 若反悔，可在倒计时期间运行 shutdown /a 取消\n\n"
                "确定要现在注销吗？")

        def really():
            try:
                subprocess.Popen(["shutdown", "/l", "/t", "5"],
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self._toast("5 秒后注销，可运行 shutdown /a 取消")
            except Exception as exc:
                self._error_dialog("注销失败", str(exc))

        def make_buttons(on_close):
            return [("取消", on_close, False),
                    ("确认注销", really, True)]

        top, close = self._dialog("确认注销", body, make_buttons, accent=DANGER)
        return top, close

    def _ask_logout(self):
        """提示需要注销才能生效，并询问是否立即注销。"""
        body = ("指针大小已更新，但 Windows 只在下次登录时才会应用新的指针尺寸。\n\n"
                "是否现在注销？注销后重新登录即可看到新的大小。\n"
                "（若选择稍后再说，随时可以自己重启或注销）")

        def make_buttons(on_close):
            def go():
                on_close()
                self.after(80, self._do_logout)
            return [("稍后再说", on_close, False),
                    ("立即注销", go, True)]

        top, close = self._dialog("需要注销才能生效", body, make_buttons)
        return top, close

    # ---------------- 弹窗 ----------------
    def _dialog(self, title, body, buttons_factory, accent=ACCENT):
        top = tk.Toplevel(self)
        top.title(title)
        top.configure(bg=CARD)
        top.resizable(False, False)
        top.transient(self)
        top.grab_set()

        wrap = tk.Frame(top, bg=CARD, padx=28, pady=24)
        wrap.pack(fill="both", expand=True)

        tk.Label(wrap, text=title, bg=CARD, fg=FG,
                 font=fnt(15, "bold")).pack(anchor="w")
        tk.Frame(wrap, bg=accent, height=2, width=54).pack(anchor="w", pady=(8, 12))

        tk.Label(wrap, text=body, bg=CARD, fg=MUTED, justify="left",
                 font=fnt(10), wraplength=430).pack(anchor="w")

        bar = tk.Frame(wrap, bg=CARD)
        bar.pack(anchor="e", pady=(20, 0))

        def on_close():
            top.grab_release()
            top.destroy()

        for label, command, primary in buttons_factory(on_close):
            tk.Button(bar, text=label, bg=accent if primary else CARD2,
                      fg="#11150a" if primary else FG, bd=0, relief="flat",
                      activebackground=ACCENT2, activeforeground=ACCENT,
                      font=fnt(10, "bold" if primary else "normal"),
                      cursor="hand2", padx=16, pady=8,
                      command=command).pack(side="left", padx=(8, 0))

        top.protocol("WM_DELETE_WINDOW", on_close)
        top.bind("<Escape>", lambda e: on_close())
        top.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - top.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - top.winfo_height()) // 3
        top.geometry("+%d+%d" % (max(0, x), max(0, y)))
        return top, on_close

    def _success_dialog(self, path):
        body = ("奶蛙指针已安装并生效！\n\n"
                "粉丝群：\n%s\n%s\n\n"
                "安装目录：%s\n\n"
                "提示：若指针大小没有立刻改变，注销一次即可生效。"
                % (GROUP_NAME, GROUP_URL, path))

        def join_group():
            webbrowser.open(GROUP_URL)

        def copy_group():
            self._copy(GROUP_NUMBER)

        def make_buttons(on_close):
            def logout_now():
                on_close()
                self.after(80, self._do_logout)
            return [("稍后再说", on_close, False),
                    ("复制群号", copy_group, False),
                    ("立即注销", logout_now, False),
                    ("点我加入粉丝群", join_group, True)]

        top, close = self._dialog("安装成功", body, make_buttons)
        return top, close

    def _toast(self, text):
        top = tk.Toplevel(self)
        top.overrideredirect(True)
        top.configure(bg=CARD)
        top.attributes("-topmost", True)
        label = tk.Label(top, text=GLYPH_OK + "  " + text, bg=CARD, fg=OK, padx=22, pady=14,
                         font=fnt(11, "bold"))
        label.pack()
        top.update_idletasks()
        x = self.winfo_rootx() + self.winfo_width() - top.winfo_width() - 30
        y = self.winfo_rooty() + self.winfo_height() - top.winfo_height() - 60
        top.geometry("+%d+%d" % (max(0, x), max(0, y)))
        top.after(2600, top.destroy)

    def _error_dialog(self, title, message):
        top, close = self._dialog(title, message,
                                   lambda close: [("知道了", close, True)])

    def _copy(self, text):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制：%s" % text)
        except Exception:
            pass

    # ---------------- 菜单内容 ----------------
    def show_credits(self):
        body = ("本软件使用的鼠标光标文件（.cur）与奶蛙形象设计图\n"
                "由以下上游项目提供：\n%s\n\n"
                "上游未标注明确的许可协议，其中奶蛙形象源自网络网友的创作，\n"
                "原作者身份无从查证，上游作者亦无法联系。\n"
                "在此向原始创作者、上游项目及所有贡献者致以诚挚的感谢。\n\n"
                "本工具只使用上游的光标文件，未使用上游项目的源代码，\n"
                "安装 / 还原 / 尺寸调整等逻辑均为自行实现。\n"
                "如权利人认为不妥，可随时联系移除。\n\n"
                "许可：程序源代码采用 MIT 协议；\n"
                "上游的 .cur 文件与设计母版未纳入该授权，详见仓库 CREDITS.md。" % REPO_URL)

        def open_repo():
            webbrowser.open(REPO_URL)

        def open_project():
            webbrowser.open(PROJECT_URL)

        top, close = self._dialog("开源致谢", body,
                                   lambda close: [("关闭", close, False),
                                                  ("打开素材来源", open_repo, True),
                                                  ("打开本项目", open_project, False)])
        return top, close

    def show_about(self):
        body = ("%s %s\n\n"
                "一个用于管理 Windows 奶蛙鼠标指针皮肤的小工具：\n"
                "· 一键安装 17 种状态的奶蛙指针\n"
                "· 一键卸载并还原 Windows 默认指针\n"
                "· 10 挡滑块自由调整指针大小（32 ~ 128 px）\n"
                "· 仅修改当前用户，无需管理员权限\n\n"
                "使用帮助：\n"
                "1. 拖动滑块选择大小，点击「安装并应用」。\n"
                "2. 想换回系统默认，点击「卸载并还原」。\n"
                "3. 改完大小需注销（重新登录）一次才会完全生效。\n\n"
                "声明：\n"
                "本软件只使用上游项目的鼠标光标文件（.cur），未使用其源代码。\n"
                "奶蛙形象属于人民，而不是属于某个个人或企业。\n"
                "我不是原作者，只是把上游的光标文件做成一键安装工具。\n"
                "鼠标光标作品的著作权属于作者，暂时无法确认实际归属。\n\n"
                "许可：程序源代码采用 MIT 协议，\n"
                "上游的 .cur 文件与设计母版不在该授权范围内。\n\n"
                "源码：https://github.com/qinzinwa/naiwa-cursor\n\n"
                "适用系统：Windows 10 / 11" % (APP_NAME, APP_VERSION))
        top, close = self._dialog("关于", body, lambda close: [("关闭", close, True)])
        return top, close

    def show_contact(self):
        body = ("邮箱：%s\n\n"
                "欢迎反馈问题、提出建议，或洽谈二次开发合作。\n\n"
                "粉丝群：%s\n%s\n群号：%s"
                % (CONTACT_EMAIL, GROUP_NAME, GROUP_URL, GROUP_NUMBER))

        def mail():
            webbrowser.open("mailto:%s" % CONTACT_EMAIL)

        def open_group():
            webbrowser.open(GROUP_URL)

        top, close = self._dialog(
            "联系我", body,
            lambda close: [("关闭", close, False),
                           ("复制邮箱", lambda: self._copy(CONTACT_EMAIL), False),
                           ("打开群聊", open_group, False),
                           ("发送邮件", mail, True)],
        )
        return top, close


def main():
    if sys.platform != "win32":
        print("本程序仅支持 Windows。")
        return
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
