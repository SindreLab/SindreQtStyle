"""不重排应用控件的窗口标题栏管理器。危险原生渲染表面始终优先保留。"""
from __future__ import annotations

from weakref import ref

from sindreqtstyle._qt import (
    QApplication,
    QDialog,
    QEvent,
    QMargins,
    QObject,
    Qt,
    QWidget,
    QWindow,
    defer,
    is_valid,
)

from .frameless import (
    E,
    ResizeEdge,
    compatible,
    has_native_surface,
    native_surface_widgets,
    position_edges,
    set_frame_flag,
)
from .platform.material import WindowEffects
from .platform.windows import create_adapter
from .titlebar import TitleBar

W = Qt.WindowType
T = QEvent.Type
# PyQt5 只暴露一部分事件。原生表面的销毁另有 destroyed 信号兜底。
SURFACE_EVENTS = (T.ParentChange, T.WinIdChange, getattr(T, "Destroy", None))
_OVERRIDE = "_sindreQtStyleTitlebarEnabled"


class Decoration:
    """记录自己创建的控件和边距；不持有业务控件树的副本。"""

    def __init__(self, window: QWidget, adapter=None, motion=None):
        self.window = window
        self.base = QMargins(window.contentsMargins())
        self.applied = QMargins(self.base)
        self.bar = TitleBar(window, motion)
        self.bar.native_adapter = adapter
        self.effects = WindowEffects(window)
        self.bar.window_effects = self.effects
        self.effects.ownership_lost.connect(self.bar.reset_effect_authority)
        self.destruction = None
        self.surface_watch = {}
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

    def configure(self, height: int, animation: str, duration: int):
        """应用新的逻辑像素密度，不重设窗口标志或重建窗口。"""
        self.normal_height = height
        self.bar.configure(height, animation, duration)
        self.layout()

    def remove(self):
        """删除主题自有控件并归还边距，不碰业务布局、菜单或焦点顺序。"""
        if self.window.contentsMargins() == self.applied:
            self.window.setContentsMargins(self.base)
        self.bar.clear_menu_bar()
        for widget in [self.bar, *self.grips]:
            widget.hide()
            widget.deleteLater()


class WindowManager(QObject):
    """一个 QApplication 对应一个管理器。重复热切换不叠加过滤器。"""

    def __init__(self, app: QApplication, motion=None):
        super().__init__(app)
        self.app = app
        self.active = False
        self.height = 38
        self.animation = "subtle"
        self.motion = motion
        self.duration = 110
        self.shadow = "light"
        self.backdrop = "none"
        self.records: dict[int, Decoration] = {}
        self.busy: set[int] = set()
        self.surface_owners: dict[int, set[int]] = {}
        self.pending_restore: set[int] = set()
        self.pending_effects: set[int] = set()
        self.native_adapter = create_adapter(self)

    def configure(self, enabled: bool, tokens: dict):
        """启用或调整全局标题栏，已有与后建窗口使用同一组参数。"""
        height = int(tokens.get("titlebar_height", 38))
        if height < 20 or height > 160:
            raise ValueError("titlebar_height must be between 20 and 160 logical pixels")
        self.height = height
        self.animation = str(tokens.get("animation", "subtle"))
        self.duration = int(tokens.get("duration_ms", 110))
        self.shadow = tokens.get("shadow", "light")
        self.backdrop = tokens.get("backdrop", "none")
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
        return record.bar if record and is_valid(record.bar) else None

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
        if key in self.busy or not is_valid(window):
            return
        self.busy.add(key)
        try:
            record = self.records.get(key)
            enabled = self.active and window.property(_OVERRIDE) is not False
            if not enabled:
                if record is not None:
                    record.bar.deactivate_window_effects()
                    if record.effects.frame_applied or record.effects.backdrop_applied is not None:
                        # 未能核对/还原的 DWM 事务，不能通过重建窗口掩盖；等实际 expose 重试。
                        if not self.active:
                            window.installEventFilter(self)
                        return
                    # 若在接管之后应用才创建 VTK/GL 表面，不能为了还原窗口旗标
                    # 销毁活跃上下文。保留可操作的标题栏直至该窗口安全关闭。
                    if has_native_surface(window) or (isinstance(window, QDialog) and window.isVisible()):
                        # 已运行的模态对话框也不能通过更改 flags 意外结束 exec()。
                        if not self.active:
                            window.installEventFilter(self)
                        self.watch_protected_surfaces(record)
                        return
                    self.clear_surface_watch(record)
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
                    record = Decoration(window, self.native_adapter, self.motion)
                except Exception:
                    set_frame_flag(window, False)
                    raise
                self.records[key] = record
                # 以整数索引而非 QWidget 闭包做析构清理。
                record.destruction = window.destroyed.connect(lambda _=None, k=key: self.on_window_destroyed(k))
                record.effects.surface_ready.connect(lambda k=key: self.retry_after_surface_event(k))
                # 仅当真实系统拒绝这次移动/缩放才回退；不在正在处理鼠标事件时重建窗口。
                for control in (record.bar, *record.grips):
                    control.unsupported_interaction.connect(
                        lambda k=key: defer(self, lambda: self.fallback_window(k))
                    )
            self.clear_surface_watch(record)
            record.configure(self.height, self.animation, self.duration)
            self.apply_effects(record)
        finally:
            self.busy.discard(key)

    def watch_protected_surfaces(self, record: Decoration):
        """只监听需要延迟恢复的真实原生表面及其父级，不做全局定时扫描。"""
        key = id(record.window)
        for surface in native_surface_widgets(record.window):
            widget = surface
            while widget is not None and widget is not record.window:
                surface_key = id(widget)
                if surface_key not in record.surface_watch:
                    self.surface_owners.setdefault(surface_key, set()).add(key)
                    widget.installEventFilter(self)
                    connection = widget.destroyed.connect(lambda _=None, k=key: self.queue_restore(k))
                    record.surface_watch[surface_key] = (ref(widget), connection)
                widget = widget.parentWidget()

    def clear_surface_watch(self, record: Decoration):
        key = id(record.window)
        for surface_key, (weak, connection) in record.surface_watch.items():
            owners = self.surface_owners.get(surface_key)
            if owners is not None:
                owners.discard(key)
                if not owners:
                    self.surface_owners.pop(surface_key, None)
            widget = weak()
            if widget is not None and is_valid(widget):
                QObject.disconnect(connection)
                if not owners:
                    widget.removeEventFilter(self)
        record.surface_watch.clear()

    def on_window_destroyed(self, key: int):
        record = self.records.pop(key, None)
        self.pending_restore.discard(key)
        self.pending_effects.discard(key)
        if record is not None:
            self.clear_surface_watch(record)

    def queue_restore(self, key: int):
        """合并本轮销毁/重父级事件；下一轮重新核验原生表面是否真的离开宿主。"""
        if key in self.pending_restore:
            return
        self.pending_restore.add(key)
        defer(self, lambda: self.retry_restore(key))

    def retry_restore(self, key: int):
        self.pending_restore.discard(key)
        record = self.records.get(key)
        if record is not None and is_valid(record.window):
            if not self.active or record.window.property(_OVERRIDE) is False:
                self.apply_window(record.window)

    def retry_after_surface_event(self, key: int):
        record = self.records.get(key)
        if record is not None:
            if not self.active or record.window.property(_OVERRIDE) is False:
                self.queue_restore(key)
            elif self.backdrop != "none" or record.bar.system_shadow_handle:
                self.queue_effects(key)

    def apply_effects(self, record: Decoration):
        """按需应用已明确请求的材质；本库没有 Win32 原 frame margin 的独占所有权。"""
        if self.active and record.window.property(_OVERRIDE) is not False:
            record.bar.apply_window_effects(self.shadow, self.backdrop)

    def queue_effects(self, key: int):
        if key in self.pending_effects:
            return
        self.pending_effects.add(key)
        defer(self, lambda: self.refresh_effects(key))

    def refresh_effects(self, key: int):
        self.pending_effects.discard(key)
        record = self.records.get(key)
        if record is not None and is_valid(record.window):
            self.apply_effects(record)

    def restore_hidden_dialog(self, key: int):
        """等对话框正常结束之后再还原标题栏，不改变其返回值或发出额外 finished 信号。"""
        record = self.records.get(key)
        if record is not None and is_valid(record.window) and not record.window.isVisible():
            self.apply_window(record.window)

    def fallback_window(self, key: int):
        """合成器不提供请求的手势时恢复系统装饰；绝不通过坐标模拟 Wayland 拖移。"""
        record = self.records.get(key)
        if record is not None and is_valid(record.window):
            self.set_window(record.window, False)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == T.Expose and isinstance(obj, QWindow) and obj.isExposed():
            for key, record in tuple(self.records.items()):
                if (self.backdrop != "none" or record.bar.system_shadow_handle) and record.window.windowHandle() is obj:
                    self.queue_effects(key)
            return False
        if kind in SURFACE_EVENTS:
            for key in tuple(self.surface_owners.get(id(obj), ())):
                self.queue_restore(key)
        if kind not in (T.Polish, T.Show, T.Resize, T.WindowStateChange, T.WindowTitleChange,
                        T.WindowIconChange, T.ModifiedChange, T.ContentsRectChange, T.LayoutRequest, T.Hide, T.WinIdChange):
            return False
        if not isinstance(obj, QWidget):
            return False
        if not obj.isWindow():
            # QOpenGLWidget 可以是没有 WinIdChange 的 alien child。仅对明确请求
            # DWM 材质/独占阴影的宿主，在新原生子表面创建时撤回系统效果。
            if kind in (T.WinIdChange, T.Polish, T.Show):
                key = id(obj.window())
                record = self.records.get(key)
                if record is not None and (self.backdrop != "none" or record.bar.system_shadow_handle):
                    if kind == T.WinIdChange or has_native_surface(obj):
                        self.queue_effects(key)
            return False
        key = id(obj)
        if key in self.busy:
            return False
        record = self.records.get(key)
        if record is None:
            if self.active and kind in (T.Polish, T.Show):
                self.apply_window(obj)
            return False
        if kind == T.Show and (not self.active or obj.property(_OVERRIDE) is False):
            defer(self, lambda: self.retry_restore(key))
            return False
        if kind == T.Hide:
            if isinstance(obj, QDialog) and (not self.active or obj.property(_OVERRIDE) is False):
                defer(self, lambda: self.restore_hidden_dialog(key))
            return False
        self.busy.add(key)
        try:
            if kind in (T.Resize, T.Show, T.LayoutRequest, T.WindowStateChange, T.ContentsRectChange):
                record.layout()
            if kind in (T.WindowStateChange, T.WindowTitleChange, T.WindowIconChange, T.ModifiedChange, T.LayoutRequest):
                record.bar.sync()
            if kind == T.WinIdChange:
                record.bar.reset_effect_authority()
                record.effects.forget()
            if kind in (T.Show, T.WindowStateChange, T.WinIdChange):
                self.apply_effects(record)
        finally:
            self.busy.discard(key)
        return False
