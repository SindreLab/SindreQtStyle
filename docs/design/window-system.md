# 原生窗口与自定义标题栏

`set_theme("modern")` 自动为适合的窗口安装标题栏。主窗口、普通顶层窗口和可兼容的模态对话框保留原类、中央控件、菜单、状态栏和业务布局。标题栏占用上边距；普通主题切换只改密度/颜色，不再切换窗口标志。恢复时只撤回引擎自己的窗口标志和边距。

```python
from sindreqtstyle import get_titlebar, set_theme, set_titlebar

set_theme("premium")
set_titlebar(preview_window, enabled=False)     # 仅此窗口使用系统框架
bar = get_titlebar(main_window)                 # 真正已安装的 QWidget，或 None
if bar is not None:
    from PySide6.QtWidgets import QToolButton
    action_button = QToolButton()
    action_button.setDefaultAction(host_action)
    bar.add_widget(action_button)
set_theme("native")                             # 整个应用恢复原生样式
```

传入 `add_widget` 的增强控件将归标题栏拥有，标题栏释放时也随之释放。不应直接把业务窗口已有的主菜单或独占工具栏交给此方法；它们默认留在原位。要集成菜单，请新建一个面向标题栏的轻量菜单控件，复用业务 QAction。

## 何时保留原生标题栏

- 已有无边框/透明窗口、绝对定位且不能安全避让标题栏的子控件、文件选择器、非 Qt 控件式的系统原生对话框、Popup、菜单及工具提示不强行改造。
- `QMessageBox` 已安全适配 Qt Widgets 实现：主题样式已使其使用控件式对话框时，或宿主显式指定 `DontUseNativeDialog` / `AA_DontUseNativeDialogs` 时，显示前自动添加标题栏。没有改动按钮、图标、默认按钮、Escape 目标、详细信息布局。真实平台原生提示框不被强制改造。一般 `QDialog` 和消息框若已在显示/运行 `exec()`，不强制修改 flags；热切换回 native 时，可见的自绘提示框先正常结束，再恢复原框架。
- 浮动、停靠及自建 `QDockWidget.titleBarWidget()` 使用原有 Qt Dock 标题与控制，不叠加通用标题栏，不改变 Floatable/Movable/Closable 特性。Qt 样式作用于可绘的 Dock 内容；系统浮动标题由平台负责。
- QVTKRenderWindowInteractor、QOpenGLWidget、QQuickWidget、QWindowContainer、WebEngine 及原生子表面保留系统框架。检查不调用 `winId()`，避免检测行为创建窗口。
- 若应用在接管**之后**才向同一窗口动态加原生渲染表面，恢复时保留当前可用标题栏，不为还原装饰而重建活跃上下文。只有处于这种延迟还原状态的真实子表面及其父级才会被监听；等销毁/移除事件完成且不再存在危险原生表面后，自动恢复系统框架。本库自己的标题栏和缩放条会因 Qt 的同级 native 窗口传播而获得原生句柄，但不会被当成业务渲染面。若仍有其他潜在原生业务控件则继续保留窗口；宿主也可在其销毁之后显式调用 `set_titlebar(window, False)` 重试。面向 VTK 等已知场景，优先在建立渲染表面前排除标题栏。
- 窗口标题、图标和可用的最小化/最大化/关闭按钮跟随宿主；全屏隐藏标题栏和缩放区，退出后恢复。固定尺寸不出现无效的缩放或最大化入口。

## 可选菜单融合

普通用户不需要操作菜单。现有 `QMainWindow.menuBar()` 默认留在业务布局；开发者可选择，把非原生系统菜单融合进入自绘标题栏：

```python
from sindreqtstyle import get_titlebar

bar = get_titlebar(main_window)
if bar is not None:
    source = main_window.menuBar()
    if not source.isNativeMenuBar():
        bar.add_menu_bar(source)  # 返回标题栏内实际 Qt 菜单栏
        # 可选：bar.clear_menu_bar()，恢复原菜单而不切换主题
```

只复用原始 QAction，菜单及信号的所属对象不迁移；标题栏显示的是独立的 Qt 客户区菜单 Widget。融合期间隐藏原菜单，恢复时还原其原先的显隐状态。添加、删除和修改菜单动作由 Qt 原生事件同步。原生系统菜单栏、已含独立左右角控件的菜单栏或其他窗口的菜单栏不允许迁入，避免丢失系统桌面和业务控制。

## 平台约束与验收

| 能力 | 实现和证据边界 |
|---|---|
| 拖动/八方向缩放 | 交给 [QWindow.startSystemMove / startSystemResize](https://doc.qt.io/qt-6/qwindow.html#startSystemMove)；Wayland 不手写坐标。真实宿主拒绝手势时恢复系统装饰。 |
| 全屏/最大化 | 使用 Qt 原生窗口状态而非填满屏幕坐标；多个显示器、异构高 DPI、不同任务栏停靠位置必须桌面验收。|
| Windows Snap Layout | 按 [Microsoft 文档](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-snap-layout-menu)以 WM_NCHITTEST/HTMAXBUTTON 报告真正的最大化按钮区域；客户区换算按窗口 DPI，保留负坐标屏幕。系统是否显示菜单还取决于 Windows 版本和用户的多任务设置。|
| 窗口系统菜单 | Windows 使用系统菜单；其余平台显示只包含宿主可用命令的 Qt 菜单，不伪称系统菜单。|
| 系统阴影/亚克力/Mica | 默认保留系统管理阴影，Qt `material="glass"` 不代替 Windows 系统材质参数。可显式请求 `backdrop="mica"` 或 `"acrylic"`；不为主题重建渲染句柄。保留 Qt 内容背景，平台合成的实际视觉效果需真机验收。|

`get_titlebar(window).get_window_effects()` 可读取请求值、平台实际 API 结果、支持不足的原因及视觉验收状态。返回副本，不会再次修改系统。系统合成效果尚未由人工验收，不以设置成功宣称画面已确认。

### Windows 可选独占窗口阴影

系统阴影默认由 Windows 自己管理，不尝试读写已有窗口不可读的 DWM 扩展边距。
仅当业务创建的是专属新窗口、当前 HWND 已显示，而且调用者确认其初始 DWM 扩展边距为零、
无任何其他写入者时，才允许显式请求：

```python
bar = get_titlebar(main_window)
if bar is not None:
    result = bar.set_system_shadow(True, owns_frame=True)
    # result["shadow"] == "frame-extended"：系统接受扩展，不代表实际阴影视觉已确认。
    bar.set_system_shadow(False)  # 撤销本库的扩展边距，保留主题的显式 backdrop
```

无法确认独占的宿主不要传 `owns_frame=True`。已显示的受管 QWidget 若未记录 internalWinId，
只会读取其真实已暴露的顶层 QWindow 对应平台句柄，并核验属于当前进程。不会为隐藏/未暴露窗口或子控件创建 HWND。
若已设置系统效果的窗口后来隐藏，仅在确认仍是同一个 QWindow 平台表面且 Win32 身份复核通过时允许精确恢复；
平台表面即将销毁的事件会终止旧授权，旧 HWND 数值即使重用也不继承。非 Windows、原生渲染或其他不兼容窗口自动保留原行为，
不修改未知边距。若窗口句柄改变，旧 HWND 的所有权不会传递到新窗口；有需要必须重新确认。
禁用主题前恢复自己设置的扩展，原生系统调用不成功时诊断返回失败，不宣称已还原。

### 复现窗口测试

安装项目后，从仓库根目录运行：

```bash
python -m unittest discover -s tests/integration -p 'test_window_*.py' -v
```

Qt offscreen 可以验证真实控件的行为、布局、标题栏生命周期、全屏状态和 VTK 句柄保护，但不能验证窗口管理器、Snap 菜单、硬件 GPU 或任务栏。Windows 的原生命中测试需要 `windows` QPA 后端，非 Windows 设备会明确跳过。实际发布验收仍应覆盖双显示器跨 DPI、工作区最大化、Snap 悬停与拖至屏幕边缘、Wayland 真会话、macOS 桌面及真实 CAD/VTK 性能。
