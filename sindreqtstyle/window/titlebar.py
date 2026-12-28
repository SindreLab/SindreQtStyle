"""Qt 原生窗口装饰：控件负责反馈，移动和缩放由窗口管理器执行。"""
from __future__ import annotations

from sindreqtstyle._qt import (
    QAbstractButton,
    QApplication,
    QColor,
    QEvent,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMenuBar,
    QMessageBox,
    QObject,
    QPainter,
    QPalette,
    QPen,
    QPointF,
    QRectF,
    QSize,
    QSizePolicy,
    Qt,
    QVariantAnimation,
    QWidget,
    Signal,
    Slot,
    icon_pixmap,
    is_valid,
)

W = Qt.WindowType


class CaptionButton(QAbstractButton):
    """使用逻辑像素绘制标题栏符号；仅在交互期间推进局部动画。"""

    def __init__(self, kind: str, parent: QWidget, motion=None):
        super().__init__(parent)
        self.kind = kind
        self.level = 0.0
        self.hover_target = 0.0
        self.motion = motion
        self.local_motion = ("subtle", 110)
        self.setObjectName("sindreCaption" + kind.capitalize())
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.transition = QVariantAnimation(self)
        if self.motion is not None:
            self.motion.policyChanged.connect(self.settle_hover)
        self.transition.valueChanged.connect(self.set_level)
        self.pressed.connect(self.update)
        self.released.connect(self.update)

    def set_level(self, value):
        """更新当前悬停强度，不触发全局样式重算。"""
        # 弹簧曲线只可改变时序，不得给 QColor 传入越界透明度。
        self.level = max(0.0, min(1.0, float(value)))
        if not QApplication.closingDown() and is_valid(self):
            self.update()

    def configure_motion(self, animation, duration):
        """独立 WindowManager 只更新自己的标题栏，不初始化或修改全局主题。"""
        config = animation, duration
        if self.motion is None and self.local_motion != config:
            self.local_motion = config
            self.settle_hover()

    def motion_policy(self):
        if self.motion is not None:
            if is_valid(self.motion):
                return self.motion.get_policy()
            return {"enabled": False, "duration_ms": 0, "easing": None}
        from sindreqtstyle.animation import motion_curve
        duration, easing = motion_curve(*self.local_motion)
        return {"enabled": duration > 0, "duration_ms": duration, "easing": easing}

    @Slot()
    def settle_hover(self):
        """立即落到真实悬停目标；系统减少动效及主题切换不等待旧动画。"""
        transition = getattr(self, "transition", None)
        if (transition is not None and not QApplication.closingDown()
                and is_valid(self) and is_valid(transition)):
            transition.stop()
            self.set_level(self.hover_target)

    def event(self, event):
        et = event.type()
        transition = getattr(self, "transition", None)
        if transition is not None and not QApplication.closingDown() and is_valid(transition):
            if et in (QEvent.Type.Enter, QEvent.Type.Leave):
                self.hover_target = float(et == QEvent.Type.Enter)
                policy = self.motion_policy()
                self.transition.stop()
                if (policy["enabled"] and self.isEnabled() and self.isVisible()
                        and self.property("sindreMotion") is not False and self.level != self.hover_target):
                    self.transition.setDuration(policy["duration_ms"])
                    self.transition.setEasingCurve(policy["easing"])
                    self.transition.setStartValue(self.level)
                    self.transition.setEndValue(self.hover_target)
                    self.transition.start()
                else:
                    self.set_level(self.hover_target)
            elif (et == QEvent.Type.Hide or (et == QEvent.Type.EnabledChange and not self.isEnabled())):
                self.hover_target = 0.0
                self.settle_hover()
            elif (et == QEvent.Type.DynamicPropertyChange and bytes(event.propertyName()) == b"sindreMotion"
                  and self.property("sindreMotion") is False):
                self.settle_hover()
        return super().event(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        fg = palette.color(QPalette.ColorRole.WindowText)
        bg = QColor("#bc363c") if self.kind == "close" else QColor(fg)
        strength = 1.0 if self.isDown() else self.level
        bg.setAlphaF(strength * (0.88 if self.kind == "close" else 0.15))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 3, -2, -3), 4, 4)
        if self.kind == "close" and strength > 0.6:
            fg = QColor("white")
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(palette.color(QPalette.ColorRole.Highlight), 1.4))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 3, -2, -3), 4, 4)
        p.translate(self.width() / 2.0, self.height() / 2.0 + (1 if self.isDown() else 0))
        p.setPen(QPen(fg, 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.kind == "close":
            p.drawLine(QPointF(-4, -4), QPointF(4, 4))
            p.drawLine(QPointF(-4, 4), QPointF(4, -4))
        elif self.kind == "minimize":
            p.drawLine(QPointF(-4, 2), QPointF(4, 2))
        elif self.window().isMaximized():
            p.drawRect(QRectF(-4.5, -2.5, 7, 7))
            p.drawLine(QPointF(-2.5, -4.5), QPointF(4.5, -4.5))
            p.drawLine(QPointF(4.5, -4.5), QPointF(4.5, 2.5))
        else:
            p.drawRoundedRect(QRectF(-4, -4, 8, 8), 1, 1)
        p.end()


class TitleBar(QWidget):
    """覆盖在为标题预留的上边距内；不拆业务布局，也不替换菜单。"""

    unsupported_interaction = Signal()

    def __init__(self, window: QWidget, motion=None):
        super().__init__(window)
        self.setObjectName("sindreWindowTitleBar")
        self.native_adapter = None
        self.window_effects = None
        self.effect_active = False
        self.theme_shadow = "light"
        self.theme_backdrop = "none"
        self.system_shadow_handle = 0
        self.system_shadow_requested = False
        self.source_menu = None
        self.menu_mirror = None
        self.source_was_hidden = False
        self.source_destruction = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAutoFillBackground(True)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(10, 0, 3, 0)
        self.row.setSpacing(2)
        self.icon_label = QLabel(self)
        self.title_label = QLabel(self)
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        for label in (self.icon_label, self.title_label):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.title_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.row.addWidget(self.icon_label)
        self.row.addWidget(self.title_label, 1)
        self.controls = {}
        for kind, title, action in (
            ("minimize", self.tr("Minimize"), window.showMinimized),
            ("maximize", self.tr("Maximize"), self.toggle_maximized),
            ("close", self.tr("Close"), window.close),
        ):
            button = CaptionButton(kind, self, motion)
            if isinstance(window, QMessageBox):
                # 不将窗框操作加入确认/取消按钮的业务 Tab 焦点顺序。
                button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setAccessibleName(title)
            button.setToolTip(title)
            button.clicked.connect(action)
            self.row.addWidget(button)
            self.controls[kind] = button
        self.sync()

    def configure(self, height: int, animation: str, duration: int = 110):
        """同步标题栏密度及局部反馈，遵循 None 动效配置。"""
        self.setFixedHeight(height)
        for button in self.controls.values():
            button.setFixedSize(max(30, round(height * 1.1)), height)
            button.configure_motion(animation, duration)
            if str(animation).lower() == "none":
                button.settle_hover()
        self.sync()

    def sync(self):
        """读取原窗口标题、图标、提示位及可缩放状态。"""
        window = self.window()
        title = window.windowTitle().replace("[*]", "*" if window.isWindowModified() else "")
        self.title_label.setText(title)
        self.setAccessibleName(title)
        icon = window.windowIcon()
        self.icon_label.setVisible(not icon.isNull())
        if not icon.isNull():
            self.icon_label.setPixmap(icon_pixmap(icon, QSize(16, 16), self.devicePixelRatioF()))
        flags = window.windowFlags()
        self.controls["close"].setVisible(bool(flags & W.WindowCloseButtonHint))
        self.controls["minimize"].setVisible(bool(flags & W.WindowMinimizeButtonHint))
        button = self.controls["maximize"]
        button.setVisible(bool(flags & W.WindowMaximizeButtonHint) and (
            window.minimumWidth() < window.maximumWidth() and window.minimumHeight() < window.maximumHeight()
        ))
        caption = self.tr("Restore") if window.isMaximized() else self.tr("Maximize")
        button.setAccessibleName(caption)
        button.setToolTip(caption)
        if isinstance(window, QMessageBox):
            self.controls["maximize"].hide()
            self.controls["minimize"].hide()
        button.update()

    def get_window_effects(self) -> dict:
        """读取平台实际返回的材质/阴影状态及原因，不触发新系统调用。"""
        status = self.window_effects.get_status() if self.window_effects is not None else {}
        status["explicit_system_shadow"] = self.system_shadow_requested
        status["owns_frame"] = bool(self.system_shadow_handle)
        if self.system_shadow_requested and not self.system_shadow_handle:
            status.setdefault("reason", []).append("没有当前已显示且明确独占的 Windows HWND；不修改系统边框")
        return status

    def set_system_shadow(self, enabled: bool, *, owns_frame: bool = False) -> dict:
        """可选的系统阴影请求，只适用于调用者明确独占的当前 Windows HWND。

        Args:
            enabled: True 请求 DWM 系统边框扩展；False 撤销本库设置的扩展。
            owns_frame: True 表示调用者能保证当前 HWND 初始 DWM 扩展边距为零，
                且期间没有其他写入者。不能确认时不得启用；系统无读取旧边距的 API。

        Returns:
            实际平台结果及降级原因，非阴影视觉保证。窗口句柄改变时自动撤销授权。
        """
        if type(enabled) is not bool or type(owns_frame) is not bool:
            raise TypeError("enabled and owns_frame must be bool")
        if enabled and not owns_frame:
            raise ValueError("set_system_shadow(True) requires owns_frame=True for the current exclusive HWND")
        if not self.effect_active or self.window_effects is None:
            if enabled:
                raise RuntimeError("title bar is no longer active")
            return self.get_window_effects()
        from .platform.material import current_handle
        host = self.get_effect_host()
        if host is None:
            self.deactivate_window_effects()
            return self.get_window_effects()
        self.system_shadow_requested = enabled
        self.system_shadow_handle = current_handle(host) if enabled and host.isVisible() else 0
        return self.apply_window_effects(self.theme_shadow, self.theme_backdrop)

    def get_effect_host(self):
        """使用 Decoration 记录的真实顶层宿主，而不是根据标题栏当前窗口关系猜测 HWND。"""
        host = self.window_effects.window if self.window_effects is not None else None
        return host if (host is not None and is_valid(host) and self.parentWidget() is host
                        and host.isWindow()) else None

    def apply_window_effects(self, shadow: str, backdrop: str) -> dict:
        """主题热切换只复用本窗口仍有效的显式所有权，默认不修改未知边框。"""
        host = self.get_effect_host()
        if host is None:
            self.deactivate_window_effects()
            return self.get_window_effects()
        if self.system_shadow_handle and self.system_shadow_handle != self.window_effects.known_handle():
            self.reset_effect_authority()
        self.effect_active = True
        self.theme_shadow, self.theme_backdrop = shadow, backdrop
        self.window_effects.apply(shadow="light" if self.system_shadow_requested else shadow,
                                  backdrop=backdrop, frame_owned=bool(self.system_shadow_handle))
        return self.get_window_effects()

    def reset_effect_authority(self):
        """新原生句柄不继承旧 HWND 的独占边距承诺。"""
        self.system_shadow_requested = False
        self.system_shadow_handle = 0

    def deactivate_window_effects(self):
        """主题或单窗禁用时先归还自己拥有的系统属性，再调整窗口框架。"""
        self.reset_effect_authority()
        self.effect_active = False
        if self.window_effects is not None:
            self.window_effects.restore()

    def add_menu_bar(self, menu: QMenuBar) -> QMenuBar:
        """把当前窗口的非系统菜单融合进标题栏，复用 QAction，原所有权不变。

        Args:
            menu: 宿主已经创建的 Qt 客户区菜单栏；macOS 系统菜单保留原样。

        Returns:
            标题栏内部新建的菜单栏。恢复原生标题栏时自动还原原菜单的显隐性。
        """
        if not isinstance(menu, QMenuBar) or menu.window() is not self.window():
            raise ValueError("expected a menu bar belonging to this window")
        if menu.isNativeMenuBar() or menu.cornerWidget(Qt.Corner.TopLeftCorner) is not None or menu.cornerWidget(Qt.Corner.TopRightCorner) is not None:
            raise ValueError("native menu or menu with independent corner controls cannot be merged")
        if menu is self.menu_mirror:
            raise ValueError("cannot merge the title-bar menu into itself")
        if menu is self.source_menu and self.menu_mirror is not None:
            return self.menu_mirror
        self.clear_menu_bar()
        self.source_menu = menu
        self.source_was_hidden = menu.isHidden()
        mirror = QMenuBar(self)
        mirror.setNativeMenuBar(False)
        mirror.setObjectName("sindreMergedMenuBar")
        mirror.setAccessibleName(menu.accessibleName() or self.tr("Application menu"))
        mirror.setDefaultUp(menu.isDefaultUp())
        self.row.insertWidget(self.row.indexOf(self.title_label), mirror)
        self.menu_mirror = mirror
        self.sync_menu_actions()
        menu.installEventFilter(self)
        self.source_destruction = menu.destroyed.connect(self.on_menu_destroyed)
        menu.hide()
        return mirror

    def sync_menu_actions(self):
        """只转接既有动作对象；不会克隆菜单、快捷键或业务回调。"""
        if self.source_menu is None or self.menu_mirror is None:
            return
        actions = self.source_menu.actions()
        if actions == self.menu_mirror.actions():
            return
        for action in self.menu_mirror.actions():
            self.menu_mirror.removeAction(action)
        for action in actions:
            self.menu_mirror.addAction(action)

    def eventFilter(self, obj, event):
        if obj is self.source_menu and event.type() in (QEvent.Type.ActionAdded, QEvent.Type.ActionRemoved):
            self.sync_menu_actions()
        return False

    def on_menu_destroyed(self):
        self.source_menu = None
        self.source_destruction = None
        self.clear_menu_bar()

    def clear_menu_bar(self):
        """归还菜单显隐，删除仅由标题栏创建的镜像 Widget。"""
        if self.source_menu is not None and is_valid(self.source_menu):
            self.source_menu.removeEventFilter(self)
            if self.source_destruction:
                QObject.disconnect(self.source_destruction)
            self.source_menu.setHidden(self.source_was_hidden)
        self.source_menu = None
        self.source_destruction = None
        mirror, self.menu_mirror = self.menu_mirror, None
        if mirror is not None and is_valid(mirror):
            self.row.removeWidget(mirror)
            for action in mirror.actions():
                mirror.removeAction(action)
            mirror.hide()
            mirror.deleteLater()

    def add_widget(self, widget: QWidget):
        """在标题与窗口按钮之间插入可选操作，例如应用自建的菜单栏。"""
        if widget.parentWidget() not in (None, self):
            raise ValueError("Use a dedicated title-bar widget, not an existing business widget.")
        self.row.insertWidget(self.row.indexOf(self.controls["minimize"]), widget)

    def toggle_maximized(self):
        """使用 Qt 原生最大化状态，禁止以可用几何手动伪造最大化。"""
        window = self.window()
        if self.controls["maximize"].isHidden() or window.isFullScreen():
            return
        if window.isMaximized():
            window.showNormal()
        else:
            window.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.window().isFullScreen():
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            if QApplication.platformName().lower().startswith(("wayland", "xcb", "cocoa", "windows")):
                self.unsupported_interaction.emit()
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        """优先弹出本机系统菜单；其他平台提供不改变窗口语义的窗口命令。"""
        window = self.window()
        if not window.windowFlags() & W.WindowSystemMenuHint:
            return super().contextMenuEvent(event)
        if self.native_adapter is not None and self.native_adapter.show_menu(window):
            event.accept()
            return
        menu = QMenu(self)
        for kind in ("minimize", "maximize", "close"):
            button = self.controls[kind]
            if not button.isHidden():
                action = menu.addAction(button.accessibleName())
                action.triggered.connect(button.click)
        if menu.actions():
            menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            menu.popup(event.globalPos())
        else:
            menu.deleteLater()
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
