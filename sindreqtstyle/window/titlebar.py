"""Qt 原生窗口装饰：控件负责反馈，移动和缩放由窗口管理器执行。"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QEasingCurve, QPointF, QRectF, QSize, Qt, Signal, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QAbstractButton, QHBoxLayout, QLabel, QMenu, QSizePolicy, QWidget

W = Qt.WindowType


class CaptionButton(QAbstractButton):
    """使用逻辑像素绘制标题栏符号；仅在交互期间推进局部动画。"""

    def __init__(self, kind: str, parent: QWidget):
        super().__init__(parent)
        self.kind = kind
        self.level = 0.0
        self.duration = 110
        self.setObjectName("sindreCaption" + kind.capitalize())
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.transition = QVariantAnimation(self)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.valueChanged.connect(self.set_level)
        self.pressed.connect(self.update)
        self.released.connect(self.update)

    def set_level(self, value):
        """更新当前悬停强度，不触发全局样式重算。"""
        self.level = float(value)
        self.update()

    def event(self, event):
        if event.type() in (QEvent.Type.Enter, QEvent.Type.Leave) and hasattr(self, "transition"):
            target = float(event.type() == QEvent.Type.Enter)
            self.transition.stop()
            if self.duration:
                self.transition.setDuration(self.duration)
                self.transition.setStartValue(self.level)
                self.transition.setEndValue(target)
                self.transition.start()
            else:
                self.set_level(target)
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

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.setObjectName("sindreWindowTitleBar")
        self.native_adapter = None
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
            button = CaptionButton(kind, self)
            button.setAccessibleName(title)
            button.setToolTip(title)
            button.clicked.connect(action)
            self.row.addWidget(button)
            self.controls[kind] = button
        self.sync()

    def configure(self, height: int, animation: str):
        """同步标题栏密度及局部反馈，遵循 None 动效配置。"""
        self.setFixedHeight(height)
        for button in self.controls.values():
            button.setFixedSize(max(30, round(height * 1.1)), height)
            button.duration = 0 if str(animation).lower() == "none" else 110
            if not button.duration:
                button.transition.stop()
                button.set_level(float(button.underMouse()))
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
            self.icon_label.setPixmap(icon.pixmap(QSize(16, 16), self.devicePixelRatioF()))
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
        button.update()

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
