# 真实 Qt 示例

默认开发环境使用 PySide6。使用 PyQt5 时将下面的 `uv run python` 换为 `uv run --locked --no-dev --extra pyqt5 python`。示例随当前绑定运行，不需要下载图片或业务数据。

| 从仓库根目录运行 | 用途 |
| --- | --- |
| `uv run python examples/universal/showcase.py --theme premium` | 外观、文件列表和导出设置。可切换三套预设、明暗、密度、强调色与动效。 |
| `uv run python examples/gallery.py` | 单窗口查看原生控件与所有可选增强组件。挑选浅色、深色或跟随系统；“窗口”菜单可测试弹窗及停靠。 |
| `uv run python examples/theme_editor.py` | 在独立窗口中调整主题、材质、密度、圆角、字体、品牌色、阴影、动效及标题栏。点“应用外观”生效，点“恢复原生”撤回。 |
| `uv run python examples/desktop_app.py` | 以原生 Qt 表单和表格录入合成测量记录，仅将一行 `set_theme("modern")` 接入普通应用。 |
| `uv run --with vtk python examples/vtk_app.py` | 可选的真实 VTK 三维窗口。需桌面图形会话、OpenGL 和 VTK；核心库不依赖 VTK。 |

“输入与反馈 → 操作状态”可以逐点切换合成读数，锁定测点、调整预警阈值；“扩展组件 → 常用”可搜索图纸、按状态筛选、记录复核。这些演示均在本窗口内运行，不需要网络或业务 CAD。

## 通用主题示例

在外观页切换主题后即时预览。“应用更改”更新本次会话的基线，“取消”回到上一次应用的设置。Ctrl+, 返回外观，Ctrl+F 聚焦文件搜索，Ctrl+E 打开导出。列表筛选和收藏操作使用内存里的样本，导出只预览表单。

```sh
uv run python examples/universal/showcase.py --theme studio --mode dark --page files
uv run python examples/universal/showcase.py --theme modern --page export
```

普通应用只需调用 `set_theme()`。示例的 `design.py` 为当前窗口补充样式，`art.py` 用 Qt 绘制图标和缩略图，`showcase.py` 决定布局。它们随源码分发，不参与运行库初始化。[对照相同表单和真实控件](../docs/acceptance/visual-round7.md)。

## 视觉证据

Gallery 的“导出截图”保存当前 Qt 客户区的原尺寸 PNG。“原生对照”启动两个独立的 Qt 子进程，保留当前页面和页签，以同样的初始示例数据和窗口尺寸分别渲染原生与当前主题；不改变被比较窗口的外观，也不会把当前用户输入传给子进程。选择“另存原图”可分别保存。系统窗口边框、贴靠、系统阴影与窗口管理器合成**不属于**这些 PNG，应在目标桌面单独验收。

也可以直接从命令行抓图：

```bash
uv run python -m sindreqtstyle.widgets.gallery --preset premium --mode dark --size 1920x1080 --capture premium-dark.png
uv run python -m sindreqtstyle.widgets.gallery --preset native --size 1920x1080 --capture native.png
uv run python -m sindreqtstyle.widgets.gallery --page input --tab states --preset premium --mode light --capture measurement.png
```

此命令行演示的界面文字为中文，独立进程默认使用 Qt 的 `zh_CN` 区域（不会更改系统设置或翻译应用）；`--locale system` 保留系统区域，或传入如 `--locale en_US`。已有应用调用 `show_gallery()`、`show_theme_editor()` 不会切换宿主的区域。

精简 Linux 系统若只显示方框而不是中文，先安装系统中文字体（如 Debian/Ubuntu 的 `fonts-noto-cjk`，或自行安装已获授权的 CJK 字体），然后重启 Gallery；本包遵从系统字体，不捆绑字体文件。

无图形会话的 Linux 可设置 `QT_QPA_PLATFORM=offscreen` 得到真实 Qt 控件渲染；它不等于 X11/Wayland、系统标题栏或 GPU 实机验收。工作台“局部切换耗时”记录本机切换并抓取一帧的毫秒数，不代表跨平台性能达标，也不代替 VTK FPS 测试。

### 原生偏好设置布局

`uv run python examples/preferences_app.py --preset premium --mode light`

演示合理的标题层级、侧栏和按语义约束字段宽度。无业务 QSS，使用原生 Qt 控件及可选的 panel 角色；颜色、密度、动效和标题栏可在本会话中真实应用，其余设置只是会话示例。
