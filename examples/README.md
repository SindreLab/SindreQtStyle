# 真实 Qt 示例

安装项目后直接运行，不需要下载图片或业务数据。

| 从仓库根目录运行 | 用途 |
| --- | --- |
| `uv run python examples/gallery.py` | 单窗口查看原生控件与所有可选增强组件。挑选浅色、深色或跟随系统；“窗口”菜单可测试弹窗及停靠。 |
| `uv run python examples/theme_editor.py` | 在独立窗口中调整主题、材质、密度、圆角、字体、品牌色、阴影、动效及标题栏。点“应用外观”生效，点“恢复原生”撤回。 |
| `uv run python examples/desktop_app.py` | 以原生 Qt 表单和表格录入合成测量记录，仅将一行 `set_theme("modern")` 接入普通应用。 |
| `uv run --with vtk python examples/vtk_app.py` | 可选的真实 VTK 三维窗口。需桌面图形会话、OpenGL 和 VTK；核心库不依赖 VTK。 |

## 视觉证据

Gallery 的“导出截图”保存当前 Qt 客户区的原尺寸 PNG。“原生对照”启动两个独立的 Qt 子进程，以同样的初始数据和窗口尺寸分别渲染原生与当前主题；不改变被比较窗口的外观，也不会把当前用户输入传给子进程。选择“另存原图”可分别保存。系统窗口边框、贴靠、系统阴影与窗口管理器合成**不属于**这些 PNG，应在目标桌面单独验收。

也可以直接从命令行抓图：

```bash
uv run python -m sindreqtstyle.widgets.gallery --preset premium --mode dark --size 1920x1080 --capture premium-dark.png
uv run python -m sindreqtstyle.widgets.gallery --preset native --size 1920x1080 --capture native.png
```

精简 Linux 系统若只显示方框而不是中文，先安装系统中文字体（如 Debian/Ubuntu 的 `fonts-noto-cjk`，或自行安装已获授权的 CJK 字体），然后重启 Gallery；本包遵从系统字体，不捆绑字体文件。

无图形会话的 Linux 可设置 `QT_QPA_PLATFORM=offscreen` 得到真实 Qt 控件渲染；它不等于 X11/Wayland、系统标题栏或 GPU 实机验收。工作台“局部切换耗时”记录本机切换并抓取一帧的毫秒数，不代表跨平台性能达标，也不代替 VTK FPS 测试。
