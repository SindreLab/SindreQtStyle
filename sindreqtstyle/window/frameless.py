"""窗口接管策略、几何状态保护和八方向系统缩放。"""
from __future__ import annotations

from sindreqtstyle._qt import (
    QApplication,
    QDialog,
    QDockWidget,
    QFileDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
    QRect,
    Qt,
    QWidget,
    Signal,
    is_valid,
)

from .platform.linux import requires_native_frame as linux_native
from .platform.macos import requires_native_frame as macos_native
from .titlebar import CaptionButton, TitleBar

E, F, W = Qt.Edge, Qt.FindChildOption, Qt.WindowType

def native_surface_widgets(window: QWidget):
    """枚举已有原生绘制表面；检查本身从不创建原生句柄。"""
    for widget in (window, *window.findChildren(QWidget)):
        meta = widget.metaObject()
        native = widget.testAttribute(Qt.WidgetAttribute.WA_PaintOnScreen)
        # Qt 同级原生窗口传播会令本库自己的标题栏/缩放条拥有 native handle。
        # 这不构成业务渲染表面：只豁免由本库负责销毁的确切装饰类型。
        owns_frame_part = type(widget) in (TitleBar, CaptionButton, ResizeEdge)
        native = native or (widget is not window and not owns_frame_part
                            and widget.testAttribute(Qt.WidgetAttribute.WA_NativeWindow))
        while meta is not None and not native:
            name = meta.className().lower()
            native = any(tag in name for tag in ("opengl", "vtk", "windowcontainer", "quickwidget", "webengine"))
            meta = meta.superClass()
        if native:
            yield widget


def has_native_surface(window: QWidget) -> bool:
    """判断活跃或潜在原生渲染表面是否仍需保护。"""
    return next(native_surface_widgets(window), None) is not None


def compatible(window: QWidget) -> bool:
    """仅处理可覆盖、不会遮住绝对定位子控件的普通窗口。"""
    if not window.isWindow() or window.windowType() not in (W.Window, W.Dialog):
        return False
    if isinstance(window, (QMenu, QFileDialog, QDockWidget)):
        # QDockWidget 本身负责停靠/浮动标题，不能给浮动态再套一条通用标题。
        return False
    if isinstance(window, QDialog) and window.isVisible():
        # QWidget.setWindowFlag 可能隐藏对话框并结束其 exec()，只能在显示前接管。
        return False
    if isinstance(window, QMessageBox):
        widget_dialog = ((hasattr(QMessageBox, "Option") and window.testOption(QMessageBox.Option.DontUseNativeDialog))
                         or QApplication.testAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
                         or window.testAttribute(Qt.WidgetAttribute.WA_StyleSheet))
        if not widget_dialog or window.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen):
            return False
    if window.windowFlags() & W.FramelessWindowHint:
        return False
    if window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground):
        return False
    platform = QApplication.platformName().lower()
    if platform.startswith(('xcb', 'wayland')) and linux_native(window, platform):
        return False
    if platform == 'cocoa' and macos_native(window):
        return False
    if has_native_surface(window):
        return False
    if not isinstance(window, QMainWindow):
        # Qt 的 margins 不会平移固定坐标的业务控件，这类窗口保留原生标题栏。
        layout = window.layout()
        children = window.findChildren(QWidget, options=F.FindDirectChildrenOnly)
        if layout is None and any(not child.isWindow() for child in children):
            return False
    return True


def set_frame_flag(window: QWidget, frameless: bool):
    """只改本库负责的一位标志，恢复显示、正常尺寸、全屏/最大化与焦点。

    QWidget.setWindowFlag 可能导致窗口隐藏，因此不可在活跃原生渲染表面调用。
    """
    state, visible = window.windowState(), window.isVisible()
    normal = QRect(window.normalGeometry() if state else window.geometry())
    focus = window.focusWidget() if visible and window.isActiveWindow() else None
    window.setWindowFlag(W.FramelessWindowHint, frameless)
    if normal.isValid() and not state and window.geometry() != normal:
        window.setGeometry(normal)
    if window.windowState() != state:
        window.setWindowState(state)
    if visible and not window.isVisible():
        window.show()
    if focus is not None and is_valid(focus):
        focus.setFocus(Qt.FocusReason.OtherFocusReason)


class ResizeEdge(QWidget):
    """只在边缘接收鼠标；适配单轴固定尺寸、最大化及全屏窗口。"""

    unsupported_interaction = Signal()

    def __init__(self, window: QWidget, edges):
        super().__init__(window)
        self.setObjectName("sindreWindowResizeEdge")
        self.edges = edges
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        cursor = Qt.CursorShape
        self.setCursor({
            E.LeftEdge: cursor.SizeHorCursor, E.RightEdge: cursor.SizeHorCursor,
            E.TopEdge: cursor.SizeVerCursor, E.BottomEdge: cursor.SizeVerCursor,
            E.TopEdge | E.LeftEdge: cursor.SizeFDiagCursor,
            E.BottomEdge | E.RightEdge: cursor.SizeFDiagCursor,
            E.TopEdge | E.RightEdge: cursor.SizeBDiagCursor,
            E.BottomEdge | E.LeftEdge: cursor.SizeBDiagCursor,
        }[edges])

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            handle = window.windowHandle()
            if handle is not None and handle.startSystemResize(self.edges):
                event.accept()
                return
            if QApplication.platformName().lower().startswith(("wayland", "xcb", "cocoa", "windows")):
                self.unsupported_interaction.emit()
        super().mousePressEvent(event)


def position_edges(window: QWidget, edges: list[ResizeEdge]):
    """在逻辑像素空间排列边缘命中区，避免拦截内部控件。"""
    w, h = window.width(), window.height()
    n = min(4, w // 2, h // 2)
    allow_x = window.minimumWidth() < window.maximumWidth()
    allow_y = window.minimumHeight() < window.maximumHeight()
    for grip in edges:
        edge = grip.edges
        horizontal = bool(edge & (E.LeftEdge | E.RightEdge))
        vertical = bool(edge & (E.TopEdge | E.BottomEdge))
        visible = (n > 0 and not (window.isMaximized() or window.isFullScreen())
                   and (not horizontal or allow_x) and (not vertical or allow_y))
        if visible:
            x = 0 if edge & E.LeftEdge else w - n if edge & E.RightEdge else n
            y = 0 if edge & E.TopEdge else h - n if edge & E.BottomEdge else n
            grip.setGeometry(x, y, n if horizontal else w - 2*n, n if vertical else h - 2*n)
            grip.raise_()
        grip.setVisible(visible)
