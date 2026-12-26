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

- 已有无边框/透明窗口、绝对定位且不能安全避让标题栏的子控件、文件选择器、系统原生对话框、QMessageBox、浮动停靠板、Popup、菜单及工具提示不强行改造。
- QVTKRenderWindowInteractor、QOpenGLWidget、QQuickWidget、QWindowContainer、WebEngine 及原生子表面保留系统框架。检查不调用 `winId()`，避免检测行为创建窗口。
- 若应用在接管**之后**才向同一窗口动态加原生渲染表面，恢复时保留当前可用标题栏，不为还原装饰而重建活跃上下文。此类宿主应在建立渲染表面前 `set_titlebar(window, False)`。新建的安全窗口仍可使用原生装饰。
- 窗口标题、图标和可用的最小化/最大化/关闭按钮跟随宿主；全屏隐藏标题栏和缩放区，退出后恢复。固定尺寸不出现无效的缩放或最大化入口。

## 平台约束与验收

| 能力 | 实现和证据边界 |
|---|---|
| 拖动/八方向缩放 | 交给 [QWindow.startSystemMove / startSystemResize](https://doc.qt.io/qt-6/qwindow.html#startSystemMove)；Wayland 不手写坐标。真实宿主拒绝手势时恢复系统装饰。 |
| 全屏/最大化 | 使用 Qt 原生窗口状态而非填满屏幕坐标；多个显示器、异构高 DPI、不同任务栏停靠位置必须桌面验收。|
| Windows Snap Layout | 按 [Microsoft 文档](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-snap-layout-menu)以 WM_NCHITTEST/HTMAXBUTTON 报告真正的最大化按钮区域；客户区换算按窗口 DPI，保留负坐标屏幕。系统是否显示菜单还取决于 Windows 版本和用户的多任务设置。|
| 窗口系统菜单 | Windows 使用系统菜单；其余平台显示只包含宿主可用命令的 Qt 菜单，不伪称系统菜单。|
| 系统阴影/亚克力/Mica | 首版不强制原生材质，不对原生/VTK 内容加阴影或透明动画。未在当前平台实证的合成效果不计为已支持。|

### 复现窗口测试

安装项目后，从仓库根目录运行：

```bash
python -m unittest discover -s tests/integration -p test_window_system.py -v
```

Qt offscreen 可以验证真实控件的行为、布局、标题栏生命周期、全屏状态和 VTK 句柄保护，但不能验证窗口管理器、Snap 菜单、硬件 GPU 或任务栏。Windows 的原生命中测试需要 `windows` QPA 后端，非 Windows 设备会明确跳过。实际发布验收仍应覆盖双显示器跨 DPI、工作区最大化、Snap 悬停与拖至屏幕边缘、Wayland 真会话、macOS 桌面及真实 CAD/VTK 性能。
