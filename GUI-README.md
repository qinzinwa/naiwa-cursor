# 奶蛙指针安装器（Python + Tkinter 二创 GUI）

给 `65636/naiwa-cursor` 的 17 种奶蛙指针做的一键图形化工具：
安装 / 还原 / 调大小，全部在界面里点一下完成。

> 仓库首页见 [README.md](README.md)；素材权利状态见 [CREDITS.md](CREDITS.md)。

## 运行

双击 `启动GUI.cmd`，或手动执行：

```bash
pip install -r requirements.txt      # 仅需要 Pillow（用于缩放 .cur）
python naiwa_cursor_gui.py
```

环境要求：Windows 10/11、Python 3.9+、tkinter（Python 自带）、Pillow。

## 字体

界面**全部使用思源黑体（Source Han Sans）**。启动时会在本机已安装字体中按下列顺序挑选：

1. `思源黑体 CN Regular`（Adobe 思源黑体 CN 在 Windows 里的注册名）
2. `Source Han Sans CN` / `Source Han Sans SC`
3. `Noto Sans SC`（思源黑体的开源同源版本）
4. `Microsoft YaHei UI`（都没有时的回退）

思源黑体不含 `☰` / `✔` 字形，因此汉堡菜单与成功提示改用思源支持的 `≡` / `✓`，
避免出现缺字方块。

## 界面说明

| 区域 | 内容 |
| --- | --- |
| 顶栏 | 居中标题「奶蛙指针安装器」；右上角 ≡ 汉堡菜单 |
| 当前状态 | 显示「已安装 / 未安装」、当前基准大小与安装目录 |
| 鼠标大小 | 10 挡滑块（32 / 40 / 48 / 56 / 64 / 72 / 80 / 96 / 112 / 128 px），拖动有特效，右侧实时预览 |
| 操作区 | `安装并应用`、`仅调整大小`、`卸载并还原` |
| 右下角 | `Powered by` + qinzinwa logo |

汉堡菜单：

* **开源致谢** —— 本软件使用的鼠标光标文件（.cur）与奶蛙形象设计图由上游项目
  https://github.com/65636/naiwa-cursor/ 提供，该作品未标注许可协议，
  奶蛙形象源自网络网友的创作、原作者身份无从查证，特此致谢；
  本工具**只使用上游的光标文件，未使用其源代码**。
* **关于** —— 软件介绍、使用帮助与声明（奶蛙形象属于人民；鼠标光标著作权属于作者，
  暂时无法确认实际归属）。
* **联系我** —— 邮箱 `it@0z.hk`；QQ 群【哈基米集团】`963996530`
  （https://qm.qq.com/q/L9KTPooK8U）。

安装完成后会弹出「安装成功」模态框，内含「点我加入粉丝群」按钮（点击打开群链接）
与「复制群号」。

## 开场动画

程序启动时，主窗口里会先播放一段约 5.6 秒的**「召唤仪式」**：虚空星尘 → 召唤阵浮现
→ 粒子向心漩涡 → 分叉弧光 → 圣光爆发 → 奶蛙凝聚显形 → 标题浮现。

关键点：**没有单独的启动窗口**。动画层直接铺在主窗口上（`Intro` 是一个 `tk.Frame`，
用 `place(relwidth=1, relheight=1)` 盖住整个窗口），播完就移除，下面的正式界面直接露出来。
所以从启动到看到界面，全程只有这一个窗口，也不会出现“加载中”的进度条。

画面元素：
- 背景与暗角用 PNG（`void_bg.png` / `vignette.png`）
- 召唤阵、粒子漩涡、弧光、爆发光芒、奶蛙光环全部用 Tk 画布矢量绘制
  （多层法阵反向旋转、粒子螺旋收心、四向分叉闪电、白色星芒炸开、金色同心圣环）
- 奶蛙抱着鼠标指针（大箭头）从光点凝聚、缓缓降落

素材由 `make_anim_assets.py` 从 1024 母版 `cursor_assets/masters/normal_select.png`
生成，保存在 `assets/`：

| 文件 | 说明 |
| --- | --- |
| `void_bg.png` | 虚空背景（深蓝紫渐变 + 星点 + 淡星云） |
| `vignette.png` | 暗角遮罩（四周压暗，突出中心） |
| `frog_00..05.png` | 奶蛙呼吸帧（6 帧；显现时的缩放由画布连续插值完成） |

> 母版里奶蛙抱着的箭头原本是深炭灰，在暗色背景上会变成一个黑洞；
> `make_anim_assets.py` 里的 `_recolor_arrow()` 会用 floodfill 找到箭头区域，
> 替换成银蓝金属渐变，所以奶蛙中间不再是黑色。

```bash
python make_anim_assets.py   # 重新生成 assets/ 下的动画素材
```

打包时 `assets/` 会随 exe 一起携带；若素材缺失，动画会自动跳过，程序照常启动。

## 注销提示

Windows 的指针基准尺寸（`CursorBaseSize`）只会在下次登录时生效，所以：

* 「仅调整大小」和「卸载并还原」完成后会弹出「需要注销才能生效」对话框，
  提供「立即注销」与「稍后再说」两个选项；
* 点「立即注销」后还会再弹一个「确认注销」二次确认框（红色强调），
  列出注意事项，需再点「确认注销」才会真正注销；
* 真正注销执行 `shutdown /l /t 5`（5 秒延迟，可用 `shutdown /a` 取消）；
* 「安装成功」对话框里也提供了「立即注销」按钮（同样有二次确认）。

## 实现要点

* `curkit.py`：纯 Python 解析 / 缩放 / 重写 `.cur`
  （32bpp BMP + AND 掩码，热点随图像等比缩放），依赖 Pillow 解码。
* `naiwa_cursor_gui.py`：
  * 直接用 `winreg` 写 `HKCU\Control Panel\Cursors` 与 `Schemes`，
    方案名 `NaiwaCursors`，只影响当前用户，**不需要管理员权限**。
  * 安装目录：`%LOCALAPPDATA%\Microsoft\Windows\Cursors\NaiwaCursors`。
  * 同步写入 `CursorBaseSize`（32 ~ 128，共 10 挡），让 Windows 按新基准尺寸取用指针帧。
  * `curkit.resize_cur` 在放大时用 .cur 内最大的那张帧作素材源，避免小图硬拉大变糊。
  * 卸载时优先还原**安装前备份的原方案**（保存于 `state.json`），没有备份才回退到
    Windows 默认（Aero / Windows 11）方案，并恢复原来的 `CursorBaseSize`。
  * 安装 / 还原完成后调用 `SystemParametersInfo(0x57)` 立即刷新指针；
    若个别程序仍显示旧指针，重启资源管理器或注销一次即可。

## 打包成单文件 exe

```bash
pip install pyinstaller
python build_exe.py        # 产物：dist\奶蛙指针安装器.exe
```

打包脚本会自动：写入版本信息（作者 qinzinwa / 描述 / 版权行）、使用 `naiwa_icon.ico`
作为程序图标、把 17 个 `.cur` 压成 `cursors.zip` 随包携带（6MB → 1.75MB，运行时
自动解压到 `%LOCALAPPDATA%\NaiwaCursorSource`）、携带 `assets/` 启动动画帧，
并排除用不到的模块以压缩体积。

## 免责声明

本软件只使用上游项目的鼠标光标文件（.cur），未使用其源代码。
奶蛙形象属于人民，而不是属于某个个人或企业；
鼠标光标作品的著作权属于作者，暂时无法确认实际归属。
如权利人认为不妥，可随时联系移除：`it@0z.hk`。

## 许可

- **源代码**：MIT License（见 `LICENSE`）
- **`.cur` 光标文件与 `cursor_assets/` 母版**：由上游
  https://github.com/65636/naiwa-cursor/ 提供，上游未标注许可协议，
  其中奶蛙形象源自网络网友的创作、原作者身份无从查证，
  **不在 MIT 授权范围内**，详见 `CREDITS.md`。
