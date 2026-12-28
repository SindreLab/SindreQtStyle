# 第七轮通用主题与同窗对照

在 PR #3 的 `885ea3a` 上更新三个内置预设，沿用公开调用方式、原生控件和动效策略。下面的图均来自安装 wheel 后运行的 PySide6 客户区。

## 只换主题

[原生 Qt 表单](../screenshots/universal/native-light-plain.png)和以下六张图使用同一份 `QDialog`、相同字体和 960 × 740 逻辑尺寸。焦点放在配置名称上。没有给控件指定业务样式表、调色板或角色。长输入框由原来的表单布局决定。窗口管理器可用时，标题栏会占用部分客户区。

| 预设 | 默认控件高度 / 间距 / 标题栏高度（逻辑像素） | 浅色 | 深色 |
| --- | --- | --- | --- |
| Modern · 常规 | 36 / 10 / 46 | [白色阅读面](../screenshots/universal/modern-light-plain.png) | [深灰蓝](../screenshots/universal/modern-dark-plain.png) |
| Premium · 常规 | 38 / 11 / 46 | [浅冰蓝](../screenshots/universal/premium-light-plain.png) | [海军蓝](../screenshots/universal/premium-dark-plain.png) |
| Studio · 紧凑 | 30 / 8 / 38 | [冷灰](../screenshots/universal/studio-light-plain.png) | [青色焦点](../screenshots/universal/studio-dark-plain.png) |

尺寸是当前预设的设计参数，实际控件还受 Qt 字体度量、布局及显式尺寸约束。竖排页签沿文字方向增加留白，左右内边距固定为 4 个逻辑像素，避免 42 像素宽的页签栏裁掉选中线。已有的动效时长、关闭动效以及恢复 `native` 的路径保持不变。

## 带布局的示例

[Modern 文件列表](../screenshots/universal/modern-light-files.png) · [Premium 文件列表](../screenshots/universal/premium-light-files.png) · [Studio 深色文件列表](../screenshots/universal/studio-dark-files.png) · [真实 QMenu](../screenshots/universal/premium-light-menu.png) · [导出对话框](../screenshots/universal/premium-light-dialog.png)

[示例窗口](../../examples/universal/showcase.py)自行安排侧栏、分隔、表单宽度和标题层次。线性图标、缩略图和侧栏高光由 Qt 绘制。渐变模拟磨砂质感，不开启系统背景模糊。示例使用窗口级 QSS，不向已有应用注入导航、图标、模板或特定行业数据。

## 复现

从仓库根目录准备环境。每次截图在新进程中运行，下面以 Premium 浅色为例。PowerShell 对应的环境变量为 `$env:QT_QPA_PLATFORM="offscreen"`、`$env:QT_SCALE_FACTOR="2"`。

```sh
uv sync --locked --python 3.12
export QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2
uv run python examples/universal/capture.py premium light captures
uv run python tests/visual/capture_native_settings.py premium-light captures/premium-light-plain --height 740 --example-font
uv run python tests/visual/capture_native_settings.py native-light captures/native-light-plain --height 740 --example-font
```

- [示例及同窗对照清单](../screenshots/universal/manifest.json)记录 Windows 离屏截图的尺寸与 SHA-256。使用 Noto Sans SC 和已有 Segoe UI，DPR 为 2。示例主窗 1120 × 764，PNG 为 2240 × 1528。普通表单 PNG 为 1920 × 1480。`--example-font` 使两组使用相同的中文字体环境。旧命令默认仍用 650 高的表单。
- 原有 Gallery 使用 Linux（WSL2）、Noto Sans CJK SC 和相同的库版本。运行 `uv run python tests/visual/capture_matrix.py --output gallery --dpi-samples`，使用新输出目录。[原生](../screenshots/universal/gallery/native-system-1x.png)、[Modern 浅色](../screenshots/universal/gallery/modern-light-1x.png)、[Premium 浅色](../screenshots/universal/gallery/premium-light-1x.png)、[Studio 深色](../screenshots/universal/gallery/studio-dark-1x.png)均在同一工作台上比较。[十张原图的清单](../screenshots/universal/gallery/manifest.json)另含其余明暗组合和 Studio 深色 1.25、1.5、2 倍缩放。

## 自动化验证

Python 3.12.16、Qt / PySide6 6.12.1，使用独立环境安装本次构建的 wheel，从源码树外运行测试并检查导入来源。Windows 的 offscreen 后端先注册本机可用的中文字体。两端均使用 Qt offscreen。

| 环境 | 通过 | 跳过 |
| --- | ---: | ---: |
| Windows | 178 | 6 |
| Linux（WSL2） | 178 | 6 |

新回归覆盖六种组合、强调色、密度、撤销与应用、缩放、关闭动效、搜索、收藏、菜单、导出表单校验和恢复原生。Windows 额外在 1.25、1.5、2 倍缩放下运行这组交互。保留旧版 Premium 深色强调色作为显式覆盖的进度文字对比测试。

本轮离屏测试跳过四项依赖原生 Windows 窗口的检查及两项可选 VTK 检查。系统贴靠、合成器材质、实体多屏切换、真实 VTK / GPU 性能和 macOS 原生交互未在本轮本地验证。视觉取舍仍需结合目标桌面复核。
