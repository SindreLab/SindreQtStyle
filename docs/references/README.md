# 设计与技术参考

以下是设计取舍的依据，不是素材包。三个预设、20 单位图标路径、交互绘制均独立编写；本仓库不收录参考产品截图、Logo、商业字体或第三方 QSS。示例和验收图应由真实 PySide6 程序生成，并标出平台；离屏渲染不是物理平台验收。

## 三套主题的分工

| | Modern：日常桌面工具 | Premium：精致的设置与编辑 | Studio：高密度专业工作台 |
|---|---|---|---|
| 信息层次 | 浅灰工作面与白色内容面分离；状态优先于装饰 | 暖白或炭灰底，细内缘和适量明暗分出实体层级 | 面板冷灰，视口低干扰；仅对正在使用的工具突出标记 |
| 按钮 | 平坦控件；强调操作用蓝色，不把普通操作全部染蓝 | 较软圆角、轻量纵向明暗；按下时深浅关系翻转 | 紧凑、近直角的轮廓；选中标记清楚，行列对齐 |
| 动效 | subtle：小范围短响应 | spring：细微回弹，只用于主动交互 | mechanical：明确、短促；不在三维区域做特效 |
| 默认配置 | normal / rounded / flat | normal / soft / elevated | compact / sharp / solid |

预设不是锁定选项。全局入口可分别覆盖 density、radius、material、animation、accent。原生字体优先，避免为外观加载网络字体。

### 色彩要读得清

通用主题示例的 24 单位线性图标、主题缩略图、渐变和波纹在 `examples/universal/art.py` 内独立绘制。示例通过 Qt 选择本机已有字体，不分发字体或行业图标。

`surface` 是阅读面，`surface_alt` 是辅助面，`selected` 是选中区域，不用主按钮底色代替整行选中。Modern Light 的实心主按钮使用较深的 `#175DE3` 和小白字；按下时收掉表面光边，不改变控件外框大小。六个明暗预设对正文/阅读面、次要文字/阅读面、强调文字/强调底色、选中文字/选中行做 4.5:1 数值回归；这不是对所有宿主自定义配色的无障碍认证。

## 商业视觉观察（不复用实现）

| 一手资料/参考入口 | 参考点 | 在本项目中如何取舍 |
|---|---|---|
| [Linear 设计团队：界面重设](https://linear.app/now/how-we-redesigned-the-linear-ui) | 减少无意义框线、工具层次 | Modern 让内容区与外围底面区分，留白和描边不同时加重 |
| [Apple HIG：材质](https://developer.apple.com/design/human-interface-guidelines/materials) | 表面层次、可读性、材质服务于内容 | Premium 用细微明暗模拟层次；不要求平台模糊或透明窗口 |
| [Microsoft Fluent 2：动效](https://fluent2.microsoft.design/motion) | 动效表达状态及因果关系 | 有输入才启动；不过度回弹，能立即关闭 |
| [Radix Colors：色阶角色](https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale) | 正常、悬停、按压、实心底色、前景分开 | 用语义色，不把十六进制颜色散落在业务界面 |
| [Autodesk Fusion](https://www.autodesk.com/products/fusion-360/overview) · [Blender 使用手册](https://docs.blender.org/manual/en/5.0/interface/window_system/areas.html) | 视口、停靠面板、工具上下文 | Studio 降低非活动面板强调程度，不在 VTK/OpenGL 上叠加效果 |
| [UINotes](https://uinotes.com/app) · [shadcn/ui](https://ui.shadcn.com/docs/components) | 常见界面组织、组件状态覆盖 | 仅为视觉检查索引，不加载网页、React 或外部组件代码 |
| [Lucide](https://lucide.dev/contribute/icons/design-principles) | 图标的描边和尺寸规范 | 自绘 20×20 统一网格；没有打包 Lucide 图标或其 SVG 路径 |

### 本次桌面视觉复核

- 对照 [Apple 的 Mac 系统设置实图](https://support.apple.com/guide/mac-help/change-system-settings-mh15217/mac)：导航归为一块窗口材质；在细分隔和分组标题中保留信息，而不是为每个集合叠一层白框。只参考层级与间距，不复刻系统按钮或图标。
- 对照 [Fluent 2 的实体材质](https://fluent2.microsoft.design/material) 与 [层高](https://fluent2.microsoft.design/elevation)：把材质放在控件的受光边缘，下压时收平，背景降噪。实现仅用原生 palette / QSS 和已有按钮，不依赖模糊、DWM 或全窗投影。
- 三套预设不是三份布局：Modern 用中性底和冷蓝行动色，Premium 的表面更柔和、上下边缘有方向，Studio 保持紧凑、工具轮廓接近直角。默认 dark/light 和局部覆盖接口保持不变。
- 检验图纸中的铝制法兰是 Gallery 为演示写的合成 QPainter 工件，不属于主题引擎的全局特效，也不是 VTK 性能证据。

### 第四轮：原生窗口，不是卡片合集

参考 [macOS 系统设置的真实窗口](https://support.apple.com/guide/mac-help/change-system-settings-mh15217/mac)，借鉴持续导航、内容分组标题和明确的主操作；参考 [Microsoft 原生 NavigationView 及示例图](https://learn.microsoft.com/windows/apps/develop/ui/controls/navigationview) 与 [Fluent 2 层高](https://fluent2.microsoft.design/elevation)，借鉴紧凑侧栏、选中定位和有方向的实体边缘。这些是设计推导，不是对系统窗口行为、原生材质或相似度的认证；没有复用原图或源码。

另阅读 [Windows 设计的原生分层体验](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)，将浅色普通按钮压低到一像素光边，并保留小面积选中方向。

本库的一组对照，是在同一份没有业务 QSS 的普通 Qt 设置窗中只换 wheel；另有独立偏好设置示例，明确展示宿主布置有语义的短选择器及分组标题。还有一组单独看 Gallery 如何组织工具与工件。两种证据不可互相替代，详见[第四轮证据](../acceptance/visual-round4.md)。

## 同类工程技术阅读（非运行依赖）

| 项目 | 可用于对照的问题 |
|---|---|
| [QDarkStyleSheet](https://github.com/ColinDuquesnoy/QDarkStyleSheet) · [Qt Material](https://github.com/UN-GCPDS/qt-material) · [PyQtDarkTheme](https://github.com/5yutan5/PyQtDarkTheme) | QSS 控件状态、参数化配色和亮暗切换 |
| [Qlementine](https://github.com/oclero/qlementine) | 原生控件一致性、绘制与风格边界 |
| [ElaWidgetTools](https://github.com/Liniyous/ElaWidgetTools) · [QWindowKit](https://github.com/stdware/qwindowkit) | 标题栏和不同平台窗口管理器的边界 |
| [PyQt-Frameless-Window](https://github.com/zhiyiYo/PyQt-Frameless-Window) · [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) | 无边框交互、状态及过渡表现 |

以上项目只作为链接及观察对象，不表示许可相同或可以复制。GPL 组件不复制源码；将来若引入外部代码、字体、图片或图标，须逐件核对来源、许可、版本和署名要求。

## Qt 接口依据

- [Qt Style Sheets](https://doc.qt.io/qt-6/stylesheet.html)、[QSS 控件及状态参考](https://doc.qt.io/qt-6/stylesheet-reference.html)、[QPalette](https://doc.qt.io/qt-6/qpalette.html)：QSS 负责状态，调色板为原生及自绘路径提供共同颜色。
- [QPainter](https://doc.qt.io/qt-6/qpainter.html)、[QPropertyAnimation](https://doc.qt.io/qt-6/qpropertyanimation.html)：只在正在交互的控件上短暂绘制，不移动布局、不修改业务值、不挂全局动画时钟。
- [QIconEngine](https://doc.qt.io/qt-6/qiconengine.html)、[QSvgRenderer](https://doc.qt.io/qt-6/qsvgrenderer.html)：根据实际逻辑尺寸、显示倍率和调色板渲染矢量，在 Qt 图像缓存中复用。
- [QAccessibilityHints](https://doc.qt.io/qt-6/qaccessibilityhints.html)：可用时遵从系统减少动效偏好；不提供该属性的 Qt 版本可指定 `animation="none"`。
- [QWindow](https://doc.qt.io/qt-6/qwindow.html)、[QAbstractNativeEventFilter](https://doc.qt.io/qt-6/qabstractnativeeventfilter.html)：系统移动/缩放优先；保留平台或特殊窗口降级路径。

### 动效的明确边界

按钮的按压深度和颜色持续状态由原生控件与 QSS 保持，短期动画只补充内缘变化；选项指示器、滑块、标签和进度在局部绘制。进度动画不反写 `value`；程序读到的是真实业务值。对话框不会为退出动画扣住关闭事件或改变返回值：能安全覆盖已显示父窗时短暂显示退场边缘，没有安全宿主就立即关闭。系统文件框、特殊原生或三维窗口不叠加这类效果。

在自有布局中特别密集、或需自行绘制的控件上可用 `widget.setProperty("sindreMotion", False)` 关闭局部动态反馈；全局关闭请用 `set_animation("none")`。把开关关掉后原生按钮、焦点、快捷键和进度值仍可用。
