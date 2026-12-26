"""不重排应用控件的窗口标题栏管理器。危险原生渲染表面始终优先保留。"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QMargins, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from .frameless import E, ResizeEdge, compatible, has_native_surface, position_edges, set_frame_flag
from .titlebar import TitleBar
from .platform.windows import create_adapter

W = Qt.WindowType
T = QEvent.Type
_OVERRIDE = "_sindreQtStyleTitlebarEnabled"


class Decoration:
    """记录自己创建的控件和边距；不持有业务控件树的副本。"""

    def __init__(self, window: QWidget, adapter=None):
        self.window = window
        self.base = QMargins(window.contentsMargins())
        self.applied = QMargins(self.base)
        self.bar = TitleBar(window)
        self.bar.native_adapter = adapter
        self.destruction = None
        self.grips = [ResizeEdge(window, edge) for edge in (
            E.LeftEdge, E.RightEdge, E.TopEdge, E.BottomEdge, E.TopEdge | E.LeftEdge,
            E.TopEdge | E.RightEdge, E.BottomEdge | E.LeftEdge, E.BottomEdge | E.RightEdge,
        )]
        self.normal_height = 38

    def layout(self):
        """仅预留内容上边距。全屏时不留下空栏，业务边距变化仍保留。"""
        window = self.window
        current = window.contentsMargins()
        if current != self.applied:
            self.base = QMargins(current)
        inset = 0 if window.isFullScreen() else self.normal_height
        self.applied = QMargins(self.base.left(), self.base.top() + inset,
                                self.base.right(), self.base.bottom())
        if current != self.applied:
            window.setContentsMargins(self.applied)
        self.bar.setGeometry(0, 0, window.width(), self.normal_height)
        self.bar.setVisible(bool(inset))
        self.bar.raise_()
        position_edges(window, self.grips)

    def configure(self, height: int, animation: str):
        """应用新的逻辑像素密度，不重设窗口标志或重建窗口。"""
        self.normal_height = height
        self.bar.configure(height, animation)
        self.layout()

    def remove(self):
        """删除主题自有控件并归还边距，不碰业务布局、菜单或焦点顺序。"""
        if self.window.contentsMargins() == self.applied:
            self.window.setContentsMargins(self.base)
        for widget in [self.bar, *self.grips]:
            widget.hide()
            widget.deleteLater()


class WindowManager(QObject):
    """一个 QApplication 对应一个管理器。重复热切换不叠加过滤器。"""

    def __init__(self, app: QApplication):
        super().__init__(app)
        self.app = app
        self.active = False
        self.height = 38
        self.animation = "subtle"
        self.records: dict[int, Decoration] = {}
        self.busy: set[int] = set()
        self.native_adapter = create_adapter(self)

    def configure(self, enabled: bool, tokens: dict):
        """启用或调整全局标题栏，已有与后建窗口使用同一组参数。"""
        height = int(tokens.get("titlebar_height", 38))
        if height < 20 or height > 160:
            raise ValueError("titlebar_height must be between 20 and 160 logical pixels")
        self.height = height
        self.animation = str(tokens.get("animation", "subtle"))
        if not enabled:
            self.restore()
            return
        if not self.active:
            self.active = True
            self.app.installEventFilter(self)
            if self.native_adapter is not None:
                self.app.installNativeEventFilter(self.native_adapter)
            for record in self.records.values():
                record.window.removeEventFilter(self)
        for window in self.app.topLevelWidgets():
            self.apply_window(window)

    def set_window(self, window: QWidget, enabled: bool = True):
        """设置单窗排除开关；不修改其他窗口，仍遵守渲染上下文保护。"""
        if not isinstance(window, QWidget) or not window.isWindow():
            raise ValueError("expected a top-level QWidget")
        window.setProperty(_OVERRIDE, bool(enabled))
        self.apply_window(window)

    def get_window(self, window: QWidget) -> QWidget | None:
        """返回实际安装的标题栏；原生、排除或不受支持时返回 None。"""
        record = self.records.get(id(window))
        return record.bar if record and isValid(record.bar) else None

    def restore(self):
        """恢复原生标题栏，提高特殊窗口的原生上下文优先级。"""
        if self.active:
            self.active = False
            self.app.removeEventFilter(self)
            if self.native_adapter is not None:
                self.app.removeNativeEventFilter(self.native_adapter)
        for record in tuple(self.records.values()):
            self.apply_window(record.window)

    def apply_window(self, window: QWidget):
        """幂等地接管或恢复一个窗口；失败时绝不继续叠加自定义标题栏。"""
        key = id(window)
        if key in self.busy or not isValid(window):
            return
        self.busy.add(key)
        try:
            record = self.records.get(key)
            enabled = self.active and window.property(_OVERRIDE) is not False
            if not enabled:
                if record is not None:
                    # 若在接管之后应用才创建 VTK/GL 表面，不能为了还原窗口旗标
                    # 销毁活跃上下文。保留可操作的标题栏直至该窗口安全关闭。
                    if has_native_surface(window):
                        if not self.active:
                            window.installEventFilter(self)
                        return
                    window.removeEventFilter(self)
                    self.records.pop(key)
                    if record.destruction:
                        QObject.disconnect(record.destruction)
                    record.remove()
                    if window.windowFlags() & W.FramelessWindowHint:
                        set_frame_flag(window, False)
                return
            if record is None:
                if not compatible(window):
                    return
                set_frame_flag(window, True)
                try:
                    record = Decoration(window, self.native_adapter)
                except Exception:
                    set_frame_flag(window, False)
                    raise
                self.records[key] = record
                # 以整数索引而非 QWidget 闭包做析构清理。
                record.destruction = window.destroyed.connect(lambda _=None, k=key: self.records.pop(k, None))
                # 仅当真实系统拒绝这次移动/缩放才回退；不在正在处理鼠标事件时重建窗口。
                for control in (record.bar, *record.grips):
                    control.unsupported_interaction.connect(
                        lambda k=key: QTimer.singleShot(0, self, lambda: self.fallback_window(k))
                    )
            record.configure(self.height, self.animation)
        finally:
            self.busy.discard(key)

    def fallback_window(self, key: int):
        """合成器不提供请求的手势时恢复系统装饰；绝不通过坐标模拟 Wayland 拖移。"""
        record = self.records.get(key)
        if record is not None and isValid(record.window):
            self.set_window(record.window, False)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind not in (T.Polish, T.Show, T.Resize, T.WindowStateChange, T.WindowTitleChange,
                        T.WindowIconChange, T.ModifiedChange, T.ContentsRectChange, T.LayoutRequest):
            return False
        if not isinstance(obj, QWidget) or not obj.isWindow():
            return False
        key = id(obj)
        if key in self.busy:
            return False
        record = self.records.get(key)
        if record is None:
            if self.active and kind in (T.Polish, T.Show):
                self.apply_window(obj)
            return False
        self.busy.add(key)
        try:
            if kind in (T.Resize, T.Show, T.LayoutRequest, T.WindowStateChange, T.ContentsRectChange):
                record.layout()
            if kind in (T.WindowStateChange, T.WindowTitleChange, T.WindowIconChange, T.ModifiedChange, T.LayoutRequest):
                record.bar.sync()
        finally:
            self.busy.discard(key)
        return False
