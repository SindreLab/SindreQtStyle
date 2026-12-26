# SindreQtStyle · V1.0 研发与验收计划

这是公开项目的需求基线，不是功能完成清单、实测数据或发布声明。参考图片不属于本项目；只列来源，不转载原图。交付时另附可重现的原生 Qt 截图及测试记录。

## 1. 项目定位

仓库 **SindreLab/SindreQtStyle**，Python 包 **sindreqtstyle**。以 PySide6 原生 Widgets、QSS 和 QPalette 为主，QPainter、QPropertyAnimation 为辅。包管理使用 uv，无额外 C++ 编译、无 QML、无大型第三方 UI 库。目标是轻量、高质感、可热切换、可恢复、维护成本低的商业桌面主题库。支持 Windows、Linux、macOS，默认申请接管系统标题栏；不以替换现有业务控件为前提。仓库可见性为 **公开**；可见性不等于另行授予第三方素材或源码许可。

## 2. 最终用户接口

```python
from PySide6.QtWidgets import QApplication, QMainWindow
from sindreqtstyle import set_theme

app = QApplication([])
set_theme("modern")
window = QMainWindow()
window.setWindowTitle("My Application")
window.resize(1280, 720)
window.show()
app.exec()
```

一行接管已存在和以后创建的合适窗口，跟随系统深浅色，统一控件、字体、图标、颜色、间距和按需动效。已有布局、继承、类型、信号连接不变。高级调用及恢复：

```python
set_theme(theme="premium", mode="system", density="normal", radius="soft",
          material="elevated", animation="subtle", accent="#3478F6", titlebar=True)
set_theme("native")
```

## 3. 三套独立的视觉预设

- **Modern**：克制的浅灰背景、白色内容、细边框、适度圆角与有层次的主按钮。普通工具和管理窗口。参考 [Linear](https://linear.app/) 和 [Radix Colors](https://www.radix-ui.com/colors)。
- **Premium**：更细的层次、局部渐变、柔和阴影、可辨识的按压反馈；标题栏与窗体自然融合。禁止廉价的高饱和大渐变、持续发光。参考 [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/) 与 [Fluent 2](https://fluent2.microsoft.design/)。
- **Studio**：专业工作站，紧凑工具条、低干扰视窗、明确选中态、参数面板及停靠工具，优先保护 VTK 与 OpenGL 帧率。参考 [Autodesk Fusion](https://www.autodesk.com/products/fusion-360/overview) 与 [Blender](https://developer.blender.org/docs/features/interface/)。

三套预设不仅是三种颜色；形体、排布、材质、操作反馈也要区分。与 SindreJS、SindreMobile 共用设计语言，不搬运其私有实现。

## 4. 可组合设计参数

| 维度 | 选项 |
|---|---|
| 视觉 | Modern / Premium / Studio |
| 色彩 | Light / Dark / System |
| 密度 | Compact / Normal / Comfortable |
| 圆角 | Sharp / Rounded / Soft |
| 材质 | Flat / Elevated / Glass / Solid |
| 动效 | Subtle / Spring / Mechanical / None |
| 品牌色、字体 | 自定义；默认系统字体 |
| 阴影、标题栏 | 无 / 轻量 / 增强；Custom / Native |

Modern 初始参考：Light 窗口 `#F3F4F6`、表面 `#FFFFFF`、品牌 `#3478F6`、边线 `#DDE1E7`、文字 `#20242C` 和 `#697386`。Dark 的对应值 `#181B20`、`#22262D`、`#6595FA`、`#353B45`、`#EDF0F5`、`#9BA5B5`。

| Qt 逻辑像素（时间为毫秒） | Compact | Normal | Comfortable |
|---|---:|---:|---:|
| 控件 / 标题栏高 | 26 / 32 | 32 / 38 | 40 / 44 |
| 图标 / 间距 | 16 / 4 | 18 / 8 | 20 / 12 |
| 默认圆角 / 动效 | 4 / 100 | 6 / 150 | 8 / 200 |

这些是起点，不应误报为每种原生控件的固定尺寸；通过真实截图、交互和 DPI 再调整。

## 5. 技术架构

对外 API → 主题管理（配置、状态、系统颜色监听）→ 样式与 Palette 引擎（生成、缓存、原生颜色角色）。窗口管理、按需动效、SVG 图标缓存、平台能力适配分别负责自己的生命周期。QApplication EventFilter 只做必要事件管理；Windows 需要时可用 ctypes 补足原生能力。预设用 JSON，图标用 SVG。Fusion 可作为候选，不默认叠加复杂 QProxyStyle 与全局 QSS。Qt 原生 QStyle 的价值与选用 QSS 降低编译及维护成本不矛盾。

## 6. 原生控件覆盖

- P0：QPushButton / QToolButton；QCheckBox / QRadioButton；QLineEdit / QTextEdit / QPlainTextEdit；QSpinBox / QDoubleSpinBox；QComboBox；QSlider / QScrollBar / QProgressBar。
- P0：QGroupBox / QFrame / QScrollArea；QTabWidget / QTabBar；QTableWidget / QTableView / QHeaderView；QTreeWidget / QTreeView；QListWidget / QListView；QMenu / QMenuBar；QToolBar / QStatusBar / QDockWidget；QMainWindow / QDialog / QWidget / QMessageBox / QToolTip。
- P1：QCalendarWidget / QDateTimeEdit / QDial / QLCDNumber / QToolBox / QMdiArea / QMdiSubWindow / QWizard。
- 按实际适用条件覆盖正常、悬停、按压、选中、聚焦、禁用、只读。避免为原生按钮、文本框、表格强加同名替代类。

## 7. 自动标题栏与平台窗口

接管合适的已有或未来顶层窗口，隐藏系统装饰并安装可恢复的标题栏；同步图标、标题、大小、最大化状态、热切换和业务布局。\
P0：系统拖动、四边四角缩放、最小化/最大化/关闭、双击最大化、固定大小、全屏、模态、多屏、高 DPI、最大化保留任务栏工作区、Windows 贴靠。\
P1：Windows Snap Layout、系统阴影/系统菜单、菜单融合、标题栏自定义组件；P2：Mica、亚克力。\
按平台优先使用 [QWindow.startSystemMove/startSystemResize](https://doc.qt.io/qt-6/qwindow.html)，尤其 Wayland 不应依赖手改窗口位置。

默认范围：普通顶层 QWidget、QMainWindow、适配的 QDialog；QMessageBox、浮动 QDockWidget 经过专项验证再接管。保留 Qt 文件选择器、系统原生对话框；QMenu、QToolTip、Popup 不添加；已无边框不重复；第三方特殊窗口可降级。调用 `set_titlebar(window, enabled=False)` 可单窗排除。对显示中的窗口改 flags 会重建句柄，不能保护 VTK/OpenGL 上下文时保留系统装饰。桌面合成器的原生能力和备选行为必须分别验收。

## 8. 统一交互动效

Button 按压深度/背景，ToolButton 悬停/按压，CheckBox 与 RadioButton 选态，输入框聚焦边框，Slider 拖动，Tab 选中指示，ComboBox 展开，ProgressBar 进度，Dialog 轻量进退，TitleBar 窗口按钮反馈，Switch 弹簧滑动。静态交互优先 QSS；复杂反馈用 Qt 原生动画或局部绘制。不要求替换业务控件，不为没有交互的应用持续运行全局动画定时器。

## 9. 可选增强控件

仅补原生体系缺少的通用能力。P1：Switch、Card、Toast、Loading、Badge、SearchInput、SegmentedControl。P2：RangeSlider、Stepper、Skeleton、EmptyState、CommandPalette。这些优先级不是交付证明，切勿用同名空壳来计数。

## 10. 目录边界

- `sindreqtstyle/__init__.py` 是用户入口；`theme/` 管 manager、tokens、palette 及三套 JSON presets；`style/` 是 QSS engine、缓存与 templates。
- `window/` 归入窗口管理、titlebar、frameless、Windows/Linux/macOS 适配；`animation/`、`icons/`、`widgets/`、`resources/` 按能力聚合。无实际职责不设空文件。
- `examples/` 提供 gallery、theme_editor、desktop_app、vtk_app；`tests/` 分 unit、integration、visual、performance。
- `docs/design/`、`docs/references/`、`docs/screenshots/` 分别保存设计、合法引用、真实截图；GitHub Actions、pyproject.toml、README、CHANGELOG 位于常规位置。

## 11. 公开 API 约定

| API | 用途 |
|---|---|
| set_theme / get_theme | 设置及查看全局已解析主题 |
| get_themes / add_theme | 获得可用预设 / 注册自定义主题 |
| set_titlebar / get_titlebar | 单窗口标题栏 |
| set_animation | 更改反馈档位 |
| get_icon / get_color | 获取统一图标 / 语义色 |
| show_gallery / show_theme_editor | 打开真实控件工作台 / 编辑器 |

不增加重复入口；用户不需要了解内部事件过滤器或平台对象。

## 12. 开发验收工作台

一个 Gallery 集中展示全部原生控件。要求 Native 对照，三套预设、深浅色、密度、圆角、品牌色即时切换；标题栏替换及恢复；状态谱、键盘与鼠标交互、多窗口测试；性能测量和真实截图导出。使用 `from sindreqtstyle import show_gallery; show_gallery()`。概念预览和桌面实测需要明确区分。

## 13. 性能与稳定性（目标，非实测）

| 检查 | 目标 |
|---|---|
| 额外编译、必需运行库、替换业务控件 | 0、仅 PySide6、0 |
| 首次主题加载、普通窗口切换 | ≤200ms、≤150ms |
| 空闲 CPU 增量、基础额外内存 | ≤1 个百分点、≤30MB |
| VTK FPS 损失 | ≤3% |
| 连续切换、创建销毁 | 各 1000 次无崩溃 |
| 内存泄漏、核心功能 | 无持续增长、核心测试全部通过 |

环境：Windows 10/11、Ubuntu X11、Ubuntu Wayland（兼容及降级）、macOS；缩放 100/125/150/200%；1080p/2K/4K；CPU、RTX 3060、RTX 4090；首选 Python 3.12，Qt 版本与后续接入端实际版本核对。注明 Qt/QPA、显示器和显卡、冷/热启动与采样口径。绝不对 VTK/OpenGL 视窗添加整面阴影、模糊或透明度动画。

## 14. 六条并行工作线

1. 主题：配置、QSS、QPalette、缓存、热切换。
2. 原生控件：覆盖、状态与保留布局。
3. 窗口：标题栏替换、原生交互、跨平台降级。
4. 视觉：Modern/Premium/Studio、SVG 与动效。
5. 工作台：Gallery、编辑器、对照截图、真实 Qt 应用。
6. 质量：自动化、性能、打包、CI、兼容性。

统一接口和预设契约，六条主线都是 P0；集中集成后再作整体验收。

## 15. 里程碑（初估，不代表实际进度）

M1 架构/API/设计参数 1–2 天；M2 控件 3–5 天；M3 标题栏与窗口 4–7 天；M4 三套视觉与动效 3–5 天；M5 工作台 2–3 天；M6 真实应用集成及性能 3–5 天；M7 文档、打包与正式发布 1–2 天。部分可并行，初步 2–4 周形成可验收 V1，平台边界可能延长周期。

## 16. 可追溯的设计及技术参考

商业参考：Apple HIG、Fluent 2、Linear、[UINotes](https://uinotes.com/app)、Radix Colors、[shadcn/ui](https://ui.shadcn.com/)、[Lucide](https://lucide.dev/)、Autodesk Fusion。技术参考：QDarkStyleSheet、Qt-Material、PyQtDarkTheme、Qlementine、ElaWidgetTools、QWindowKit、PyQt-Frameless-Window、PyQt-Fluent-Widgets。仅学习交互和架构思路，不复制 GPL 项目代码；字体、图标、图片和源码各自查明授权。

Qt 官方：[QSS](https://doc.qt.io/qt-6/stylesheet.html)、[选择器与属性](https://doc.qt.io/qt-6/stylesheet-reference.html)、[QPalette](https://doc.qt.io/qt-6/qpalette.html)、[QPainter](https://doc.qt.io/qt-6/qpainter.html)、[QPropertyAnimation](https://doc.qt.io/qt-6/qpropertyanimation.html)、[QWindow](https://doc.qt.io/qt-6/qwindow.html)、[QAbstractNativeEventFilter](https://doc.qt.io/qt-6/qabstractnativeeventfilter.html)、[QStyleHints](https://doc.qt.io/qt-6/qstylehints.html)。参考与实际实现证据分开保存。

## 17. 最终发布评分

权重：真实商业视觉 25，原生控件覆盖 15，标题栏稳定性 15，性能 15，API 易用性 10，维护成本 10，跨平台 5，文档示例 5。必须 ≥90/100 且无阻断缺陷。真实 PySide6 应用原图、原始日志、测量环境是证据，禁止以网页或 AI 图片、模拟器或测试替身冒充真机，禁止凭一次自评授予发布资格。

## 18. 最终约束

一行全局美化；默认接管兼容窗口的标题栏；无需额外 C++ 编译；不强制替换原生控件；无大型第三方 UI 库；三套独立视觉；可热切换和恢复；保护真实 CAD/VTK；与 Sindre 设计语言一致。先独立研发和验收，再由 SindrePy 的统一主题入口接入，不逐 App 重构。平台风险优先验证，当前项目阶段与这些目标分别报告。
