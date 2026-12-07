# 奶蛙指针安装器 · naiwa-cursor

> 奶蛙 Windows 鼠标指针的图形化安装工具：一键安装 / 还原、10 挡尺寸调节、开场召唤仪式动画。
> 指针素材来自上游 [65636/naiwa-cursor](https://github.com/65636/naiwa-cursor/)，本仓库提供安装器。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?logo=windows)
![Python: 3.9+](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)

**English**

> GUI installer for the Naiwa Windows cursor theme — one-click install/restore,
> 10-step size scaling, a mystical summoning animation on launch.
> Cursor assets from upstream [65636/naiwa-cursor](https://github.com/65636/naiwa-cursor/);
> this repository ships the installer only.

---

## 这是什么

一个 Windows 鼠标指针皮肤的管理工具。没有它的话，安装一套 `.cur` 指针需要手动改注册表；
有了它，双击 exe，点两下按钮就完事。

- **一键安装** 17 种状态的奶蛙指针，只影响当前用户，**不需要管理员权限**
- **一键卸载** 并还原安装前的原方案（Windows 默认 Aero / Windows 11 方案）
- **10 挡滑块** 自由调节指针大小（32 ~ 128 px），拖动有特效、预览实时缩放
- 改完大小会**提示注销**并提供二次确认，避免「为什么没变」的困惑
- **开场召唤仪式**：奶蛙抱着鼠标指针从圣光中降临
- 单文件 exe，双击即用，无需安装 Python

## 快速开始

### 直接用

从 [Releases](https://github.com/qinzinwa/naiwa-cursor/releases) 下载 `奶蛙指针安装器.exe`，双击运行。

### 从源码运行

```bash
pip install -r requirements.txt   # 仅需 Pillow（用于缩放 .cur）
python naiwa_cursor_gui.py
```

Windows 10/11、Python 3.9+、tkinter（Python 自带）。

## 使用

1. 拖动滑块选择指针大小（32 / 40 / 48 / 56 / 64 / 72 / 80 / 96 / 112 / 128 px）
2. 点「**安装并应用**」
3. 想换回系统默认，点「**卸载并还原**」
4. 如果指针大小没有立刻改变，**注销一次**即可完全生效

> ⚠️ Windows 的指针基准尺寸（`CursorBaseSize`）只会在下次登录时生效，这是系统限制，不是 bug。

## 界面预览

| | |
| --- | --- |
| 开场召唤仪式 | 虚空星尘 → 召唤阵浮现 → 粒子漩涡 → 分叉弧光 → 圣光爆发 → 奶蛙凝聚显形 |
| 10 挡滑块 | 拖动时旋钮放大 + 双层金色光晕环，已过档位高亮，松手弹性吸附 |
| 注销确认 | 「需要注销才能生效」→「立即注销」→ 红色强调的二次确认 |

## 目录结构

```
naiwa_cursor_gui.py    主程序（界面、滑块、开场动画）
curkit.py               纯 Python 的 .cur 解析 / 缩放 / 重写
build_exe.py            PyInstaller 打包脚本
make_anim_assets.py     生成开场动画素材
make_icon.py            生成应用图标
assets/                 开场动画素材（背景、暗角、奶蛙帧）
cursor_assets/masters/  上游设计母版（保留 normal_select.png）
启动GUI.cmd             Windows 一键启动脚本
```

## 打包

```bash
pip install pyinstaller
python build_exe.py     # 产物：dist\奶蛙指针安装器.exe
```

打包脚本会自动压缩 17 个 `.cur`（5.98 MB → 1.75 MB，运行时解压到
`%LOCALAPPDATA%\NaiwaCursorSource`）、携带 `assets/` 动画素材，并排除用不到的模块。

## 文档

- [GUI-README.md](GUI-README.md) —— 界面说明、实现要点、打包细节
- [CREDITS.md](CREDITS.md) —— 素材来源与权利状态

## 许可

- **源代码**：MIT License，见 [LICENSE](LICENSE)
- **`.cur` 光标文件与设计母版**：由上游 [65636/naiwa-cursor](https://github.com/65636/naiwa-cursor/) 提供，
  上游未标注许可协议，其中奶蛙形象源自网络网友的创作，原作者身份无从查证，
  **不包含在 MIT 授权范围内**。详情见 [CREDITS.md](CREDITS.md)。

奶蛙形象属于人民，而不是属于某个个人或企业。
如权利人认为不妥，可随时联系移除：`it@0z.hk`

## 致谢

本工具只使用上游项目的鼠标光标文件（`.cur`），未使用其源代码。
上游未标注明确的许可协议，其中奶蛙形象源自网络网友的创作，原作者身份无从查证。
在此向原始创作者、上游项目及所有贡献者致以诚挚的感谢。
