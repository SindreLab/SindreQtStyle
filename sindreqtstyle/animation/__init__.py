"""原生控件的按需反馈；不改变业务状态、窗口标志、布局或渲染视口。"""

from __future__ import annotations

import weakref

from PySide6.QtCore import (QEvent, QEasingCurve, QObject, QPoint, Property, QPropertyAnimation, QRect,
                            QRectF, Qt, Slot)
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog,
    QFileDialog, QLineEdit, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QSlider, QStyle,
    QStyleOptionButton, QStyleOptionProgressBar, QStyleOptionSlider, QTabBar, QTextEdit,
    QToolButton, QWidget,
)
from shiboken6 import getCppPointer, isValid


def motion_sensitive(container: QWidget) -> bool:
    """仅在启闭对话框时检查原生子窗口；不遍历每一帧。"""
    return any(
        w.inherits("QOpenGLWidget") or w.inherits("QQuickWidget")
        or "vtk" in w.metaObject().className().lower()
        or w.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        for w in container.findChildren(QWidget)
    )


def tab_edge(tab: QTabBar, index: int) -> QRectF:
    """根据真实标签位置及页签方向取得活动标记，不对左右书写方向作假设。"""
    r = QRectF(tab.tabRect(index))
    name = tab.shape().name
    if name.endswith("West"):
        return QRectF(r.right() - 2, r.y() + 4, 2, max(1, r.height() - 8))
    if name.endswith("East"):
        return QRectF(r.x(), r.y() + 4, 2, max(1, r.height() - 8))
    return QRectF(r.x() + 4, r.y() if name.endswith("South") else r.bottom() - 2, max(1, r.width() - 8), 2)


def pulse_color(value, strength) -> QColor:
    """预乘源颜色自身透明度，避免覆盖业务设置的透明值。"""
    c = QColor(value)
    c.setAlphaF(max(0., min(1., c.alphaF() * strength)))
    return c


class Feedback(QWidget):
    """短暂的局部绘制层。鼠标穿透、不接焦点；最后一帧销毁，不截图、不做全窗口特效。"""

    def __init__(self, widget, kind, tokens, start=None, end=None, geometry=None):
        super().__init__(widget)
        self.kind, self.tokens = kind, tokens
        self.begin, self.end = start, end
        self.phase = 0.
        self.done = False
        self.setObjectName("SindreTransientFeedback")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(geometry if geometry is not None else widget.rect())
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.animation = QPropertyAnimation(self, b"phaseValue", self)
        self.animation.finished.connect(self.dispose)

    def get_phase(self):
        return self.phase

    def set_phase(self, value):
        self.phase = value
        self.update()

    phaseValue = Property(float, get_phase, set_phase)

    @Slot()
    def dispose(self):
        if not self.done:
            self.done = True
            self.animation.stop()
            self.hide()
            self.deleteLater()

    def play(self):
        style = self.tokens.get("animation", "subtle")
        duration = self.tokens.get("duration_ms", 150)
        if style == "mechanical":
            length, easing = .70, QEasingCurve.Type.OutQuad
        elif style == "spring":
            length, easing = 1.20, QEasingCurve.Type.OutBack
        else:
            length, easing = 1., QEasingCurve.Type.OutCubic
        curve = QEasingCurve(easing)
        if style == "spring":
            curve.setOvershoot(.48)
        self.animation.setDuration(max(55, min(280, round(duration * length))))
        self.animation.setEasingCurve(curve)
        self.animation.setStartValue(0.)
        self.animation.setEndValue(1.)
        self.show()
        self.raise_()
        self.animation.start()

    def fraction(self):
        return self.begin + (self.end - self.begin) * max(0., min(1., self.phase))

    def paintEvent(self, event):
        w = self.parentWidget()
        if self.done or w is None:
            return
        ink = self.tokens["accent"]
        focus = self.tokens.get("focus", ink)
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            t = max(0., min(1., self.phase))
            r = QRectF(self.rect()).adjusted(1., 1., -1., -1.)
            radius = max(0., min(float(self.tokens.get("radius", 5)), r.height() / 2))
            if self.kind == "tab":
                a, b = self.begin, self.end
                box = QRectF(*(x + (y - x) * self.phase for x,y in zip(
                    (a.x(), a.y(), a.width(), a.height()), (b.x(), b.y(), b.width(), b.height()))))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(pulse_color(ink, .95 * (1 - t * .55)))
                p.drawRoundedRect(box, 1., 1.)
            elif self.kind == "progress":
                self.paint_progress(p, w, ink)
            elif self.kind == "mark":
                opt = QStyleOptionButton()
                w.initStyleOption(opt)
                element = QStyle.SubElement.SE_RadioButtonIndicator if isinstance(w, QRadioButton) else QStyle.SubElement.SE_CheckBoxIndicator
                ir = QRectF(w.style().subElementRect(element, opt, w))
                spread = 1 + t * 2
                ir.adjust(-spread,-spread,spread,spread)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(pulse_color(ink, .55 * (1 - t)), 1.25))
                if isinstance(w, QRadioButton):
                    p.drawEllipse(ir)
                else:
                    p.drawRoundedRect(ir, 3, 3)
            elif self.kind == "handle":
                opt = QStyleOptionSlider()
                w.initStyleOption(opt)
                ir = QRectF(w.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, w))
                spread = 1 + 2.0 * t
                p.setPen(QPen(pulse_color(ink, .48 * (1 - t)), 1.25))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(ir.adjusted(-spread,-spread,spread,spread), ir.height()/2, ir.height()/2)
            elif self.kind in ("focus", "entry", "exit"):
                # 对话框只画极轻的细边；不设 windowOpacity，不重新创建窗口句柄。
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(pulse_color(focus, (.58 if self.kind == "focus" else .30) * (1 - t)), 1.35))
                p.drawRoundedRect(r, radius, radius)
            else:
                # 短促内缘与压暗叠加。CSS/QSS 决定持续的 :pressed / :hover 状态。
                strength = {"press": .17, "release": .095, "hover": .06, "open": .09}.get(self.kind, .08)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(pulse_color(ink, 1.9 * strength * (1 - t)), 1.))
                p.drawRoundedRect(r, radius, radius)
                # 仅亮/暗内侧一条边，不给文字和图标加色罩，始终保持原生前景对比。
                is_press = self.kind in ("press", "open")
                tone, y = ("#10141C", r.top() + .8) if is_press else ("#FFFFFF", r.bottom() - .8)
                p.setPen(QPen(pulse_color(tone, strength * 1.55 * (1 - t)), 1.1))
                left, right = r.left() + radius + 1., r.right() - radius - 1.
                if right > left:
                    from PySide6.QtCore import QLineF
                    p.drawLine(QLineF(left, y, right, y))
        finally:
            p.end()

    def paint_progress(self, painter, bar, ink):
        # 不改写 value，不通过信号回调重复设置业务数据。只补绘两个进度间的窄带。
        if bar.maximum() <= bar.minimum():
            return
        opt = QStyleOptionProgressBar()
        bar.initStyleOption(opt)
        box = QRectF(bar.style().subElementRect(QStyle.SubElement.SE_ProgressBarContents, opt, bar)).adjusted(1, 1, -1, -1)
        a, b = self.fraction(), self.end
        if abs(a - b) < 0.0001:
            return
        horizontal = bar.orientation() == Qt.Orientation.Horizontal
        if horizontal:
            flip = bar.invertedAppearance() != (bar.layoutDirection() == Qt.LayoutDirection.RightToLeft)
        else:
            flip = not bar.invertedAppearance()
        x, y = (1 - a, 1 - b) if flip else (a, b)
        lo, hi = sorted((x,y))
        span = (QRectF(box.x() + box.width()*lo, box.y(), box.width()*(hi-lo), box.height()) if horizontal
                else QRectF(box.x(), box.y() + box.height()*lo, box.width(), box.height()*(hi-lo)))
        # 文本交给原生控件独立绘制；不在文字区加一层色块。
        if bar.isTextVisible() and bar.text():
            fm = bar.fontMetrics()
            text = fm.boundingRect(bar.rect(), int(bar.alignment()), bar.text()).adjusted(-2,-1,2,1)
            from PySide6.QtGui import QRegion
            painter.setClipRegion(QRegion(bar.rect()).subtracted(QRegion(text)))
        painter.fillRect(span, QColor(self.tokens.get("surface_alt") if b > a else ink))


class MotionManager(QObject):
    """每个 QApplication 一个协调器。空闲时只有事件过滤，没有运行中的动画或定时器。"""

    INPUTS = (QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit, QComboBox)
    WATCH = frozenset((QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Resize, QEvent.Type.Enter, QEvent.Type.Leave,
                       QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.FocusIn,
                       QEvent.Type.KeyPress, QEvent.Type.KeyRelease))

    def __init__(self, app: QApplication):
        super().__init__(app)
        self.app = app
        # PySide 的所有权包装随父 Python 包装销毁；持有父项，不留悬空的 accessibility 指针。
        self.platform_hints = app.styleHints()
        self.accessibility = getattr(self.platform_hints, "accessibility", lambda: None)()
        self.tokens = {}
        self.listening = False
        # C++ 创建的原生子控件（例如 QTabWidget.tabBar）不保证 Python 包装常驻。
        # 用原生身份和 Qt 连接句柄保存状态，不强留宿主 QWidget 的生命周期。
        self.connected = {}
        self.active = weakref.WeakValueDictionary()
        # 同一真实悬停只绘制一次。部分窗口插件在子绘制层显示/隐藏时可能
        # 再发 Enter/Leave；不能让 Feedback 的清理重新启动 Feedback。
        self.hovered = None
        changed = getattr(self.accessibility, "motionPreferenceChanged", None)
        if changed is not None:
            changed.connect(self.preference_changed)

    def configure(self, tokens):
        """更新模式，先移除旧动效，确保 none 和 native 均能立即停用。"""
        values = dict(tokens)
        mode = values.get("animation", "subtle")
        if mode == "none":
            self.restore()
            self.tokens = values
            return
        if mode not in ("subtle", "spring", "mechanical"):
            raise ValueError(f"未知动效模式：{mode}")
        self.tokens = values
        if self.listening:
            # 非 none 的主题切换沿用每个 Qt 控件的唯一连接；只终止旧视觉反馈。
            self.stop_feedback()
            return
        self.app.installEventFilter(self)
        self.listening = True
        for widget in self.app.allWidgets():
            self.watch_value(widget)

    def restore(self):
        """取消所有临时层，断开信号，不改变任何宿主控件的值与可见性。"""
        if self.listening:
            self.app.removeEventFilter(self)
        self.listening = False
        for previous, signal_link, destroy_link in list(self.connected.values()):
            QObject.disconnect(signal_link)
            QObject.disconnect(destroy_link)
        self.connected.clear()
        self.hovered = None
        self.stop_feedback()

    def stop_feedback(self):
        """仅结束临时的绘制层，不重新连接所有宿主控件。"""
        for overlay in list(self.active.values()):
            if isValid(overlay):
                overlay.dispose()
        self.active.clear()

    @Slot()
    def preference_changed(self):
        """系统切到减少动效时立即停止当前反馈，不等待用户下一次操作。"""
        if self.listening and self.reduced_motion():
            self.stop_feedback()

    def reduced_motion(self):
        # Qt 6.12 起可读取操作系统动效偏好；老版本可由调用方指定 animation="none"。
        hints = self.accessibility
        if QApplication.closingDown():
            return True
        if hints is None or not isValid(hints):
            return False
        try:
            preference = getattr(hints, "motionPreference", lambda: None)()
        except RuntimeError:
            # 平台插件已退出时不启动动效。
            return True
        return getattr(preference, "name", "") == "ReducedMotion"

    def watch_value(self, widget):
        if not isinstance(widget, (QTabBar, QProgressBar)):
            return
        key = getCppPointer(widget)[0]
        if key in self.connected:
            return
        if isinstance(widget, QTabBar):
            value, signal = widget.currentIndex(), widget.currentChanged
        else:
            value, signal = widget.value(), widget.valueChanged
        signal_link = signal.connect(self.value_changed)
        destroy_link = widget.destroyed.connect(lambda _=None, identity=key: self.connected.pop(identity, None))
        self.connected[key] = [value, signal_link, destroy_link]

    @Slot(int)
    def value_changed(self, value):
        widget = self.sender()
        if not self.listening or widget is None or not isValid(widget):
            return
        record = self.connected.get(getCppPointer(widget)[0])
        if record is None:
            return
        previous, record[0] = record[0], value
        if not widget.isVisible() or previous == value:
            return
        if isinstance(widget, QTabBar):
            if 0 <= previous < widget.count() and 0 <= value < widget.count():
                self.start(widget, "tab", tab_edge(widget, previous), tab_edge(widget, value))
        elif isinstance(widget, QProgressBar):
            low, high = widget.minimum(), widget.maximum()
            if high <= low or previous < low or value < low:
                return
            a = max(0., min(1., (previous - low)/(high - low)))
            old = self.existing(widget)
            if old is not None and old.kind == "progress":
                a = old.fraction()
            self.start(widget, "progress", a, max(0., min(1., (value - low)/(high-low))))

    def existing(self, widget):
        instance = self.active.get(getCppPointer(widget)[0]) if isValid(widget) else None
        return instance if instance is not None and isValid(instance) and not instance.done else None

    def start(self, widget, kind, a=None, b=None, geometry=None):
        if (not self.listening or self.reduced_motion() or not widget.isVisible() or not widget.isEnabled()
                or widget.property("sindreMotion") is False):
            return
        old = self.existing(widget)
        if old is not None and old.kind == kind == "progress":
            # 高频进度信号只重定一次已有动画，不在事件循环阻塞期间堆积待删子控件。
            old.begin, old.end, old.phase = a, b, 0.
            old.animation.stop()
            old.animation.start()
            return
        if old is not None:
            old.dispose()
        overlay = Feedback(widget, kind, self.tokens, a, b, geometry)
        self.active[getCppPointer(widget)[0]] = overlay
        overlay.play()

    def eventFilter(self, widget, event):
        if not self.listening or QApplication.closingDown():
            return False
        et = event.type()
        if et not in self.WATCH or not isinstance(widget, QWidget) or isinstance(widget, Feedback):
            return False
        if et == QEvent.Type.Show:
            self.watch_value(widget)
            if isinstance(widget, QDialog) and not isinstance(widget, QFileDialog) and not motion_sensitive(widget):
                self.start(widget, "entry")
            return False
        if et == QEvent.Type.Hide:
            if self.hovered == getCppPointer(widget)[0]:
                self.hovered = None
            prev = self.existing(widget)
            if prev is not None:
                prev.dispose()
            # 让 Qt 当即发送 finished()/恢复模态焦点；仅在可见父窗安全区域提示退场。
            if isinstance(widget, QDialog) and not isinstance(widget, QFileDialog):
                parent = widget.parentWidget()
                if (parent is not None and parent.isVisible() and not motion_sensitive(widget)
                        and not motion_sensitive(parent) and widget.property("sindreMotion") is not False):
                    pos = parent.mapFromGlobal(widget.mapToGlobal(QPoint(0, 0)))
                    local = parent.rect().intersected(QRect(pos, widget.size()))
                    if not local.isEmpty():
                        self.start(parent, "exit", geometry=local)
            return False
        if et == QEvent.Type.Resize:
            previous = self.existing(widget)
            if previous is not None and previous.kind != "exit":
                previous.setGeometry(widget.rect())
            return False
        if et == QEvent.Type.FocusIn and isinstance(widget, self.INPUTS):
            if not (isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), (QComboBox, QAbstractSpinBox))):
                self.start(widget, "focus")
        elif et == QEvent.Type.Enter and isinstance(widget, (QToolButton, QPushButton)):
            key = getCppPointer(widget)[0]
            if self.hovered != key:
                # 在 start 之前记录；显示局部子层时可能同步触发同一 Enter。
                self.hovered = key
                if self.existing(widget) is None:
                    self.start(widget, "hover")
        elif et == QEvent.Type.Leave and isinstance(widget, (QToolButton, QPushButton)):
            if self.hovered == getCppPointer(widget)[0]:
                # 静止鼠标且仍在宿主矩形内时忽略子层/平台引发的合成 Leave。
                # 真正移出控件后才允许再次入场；遮挡仍交给原生 QSS 的 :hover。
                if not widget.rect().contains(widget.mapFromGlobal(QCursor.pos())):
                    self.hovered = None
        elif isinstance(widget, (QAbstractButton, QSlider, QComboBox)):
            if et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
                if event.button() != Qt.MouseButton.LeftButton:
                    return False
                pressed = et == QEvent.Type.MouseButtonPress
            elif et in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                if event.isAutoRepeat() or event.key() not in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    return False
                pressed = et == QEvent.Type.KeyPress
            else:
                return False
            if isinstance(widget, (QCheckBox, QRadioButton)):
                self.start(widget, "mark")
            elif isinstance(widget, QSlider):
                self.start(widget, "handle")
            elif isinstance(widget, QComboBox):
                self.start(widget, "open")
            else:
                self.start(widget, "press" if pressed else "release")
        return False


__all__ = ["MotionManager"]
