"""补齐 Qt Widgets 缺少的通用组件。尽量组合原生控件，保留键盘操作与系统辅助功能。"""

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPalette, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QSizePolicy,
    QSlider, QStyle, QToolButton, QVBoxLayout, QWidget,
)


def _animate():
    """不创建主题管理器；原生模式与禁用动效均采用即时反馈。"""
    from sindreqtstyle import get_theme
    settings = get_theme()
    return settings["theme"] != "native" and settings.get("animation") != "none"


class Switch(QCheckBox):
    """语义和键盘行为与 QCheckBox 相同的开关；只在状态切换时播放动效。"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._position = 0.0
        self._slide = QPropertyAnimation(self, b"position", self)
        self._slide.setDuration(160)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._move_thumb)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(43 + self.fontMetrics().horizontalAdvance(self.text()), max(28, self.fontMetrics().height() + 6))

    def _move_thumb(self, checked):
        self._slide.stop()
        end = 1.0 if checked else 0.0
        if self.isVisible() and _animate():
            self._slide.setStartValue(self._position)
            self._slide.setEndValue(end)
            self._slide.start()
        else:
            self._set_position(end)

    def _set_position(self, value):
        self._position = float(value)
        self.update()

    position = Property(float, lambda self: self._position, _set_position)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x = self.width() - 36 if rtl else 2
        y = (self.height() - 18) / 2
        track = pal.color(QPalette.ColorRole.Highlight if self.isChecked() else QPalette.ColorRole.Mid)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(x, y, 32, 18), 9, 9)
        value = 1.0 - self._position if rtl else self._position
        thumb = QColor("#ffffff") if track.lightnessF() < .72 else QColor("#30343a")
        painter.setBrush(thumb)
        painter.drawEllipse(QRectF(x + 3 + 14 * value, y + 3, 12, 12))
        area = self.rect().adjusted(0, 0, -41, 0) if rtl else self.rect().adjusted(41, 0, 0, 0)
        painter.setPen(pal.color(QPalette.ColorRole.WindowText))
        align = Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft
        painter.drawText(area, align | Qt.AlignmentFlag.AlignVCenter, self.text())
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 1, Qt.PenStyle.DotLine))
            painter.drawRoundedRect(self.rect().adjusted(1, 1, -2, -2), 3, 3)


class Card(QFrame):
    """包含标题、可选说明和用户布局槽的面板。"""

    def __init__(self, title, description="", parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        outer = QVBoxLayout(self)
        self.title_label = QLabel(title)
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        outer.addWidget(self.title_label)
        if description:
            info = QLabel(description)
            info.setWordWrap(True)
            outer.addWidget(info)
        self.body = QVBoxLayout()
        outer.addLayout(self.body)


class Toast(QFrame):
    """附着在父窗口内的一次性提示；不创建应用级定时器。"""

    def __init__(self, text, parent, timeout=2400):
        if parent is None:
            raise ValueError("Toast 需要指定所属窗口。")
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setAutoFillBackground(True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 9, 14, 9)
        row.addWidget(QLabel(text))
        self.adjustSize()
        self.move(max(0, parent.width() - self.width() - 16), max(0, parent.height() - self.height() - 16))
        self.show()
        self.raise_()
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(self.close)
        timer.start(max(1, int(timeout)))


class Loading(QWidget):
    """有文字说明的加载指示；隐藏后不运行不定进度动画。"""

    def __init__(self, text="载入中", parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QProgressBar
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(text)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(text)
        row.addWidget(self.label)
        row.addWidget(self.bar, 1)

    def showEvent(self, event):
        self.bar.setRange(0, 0 if _animate() else 1)
        self.bar.setValue(0)
        super().showEvent(event)

    def hideEvent(self, event):
        self.bar.setRange(0, 1)
        super().hideEvent(event)


class Badge(QLabel):
    """紧凑的文本状态标记，不以颜色作唯一状态提示。"""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMargin(3)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)


class SearchInput(QLineEdit):
    """含标准清除按钮的键盘可访问搜索框。"""

    def __init__(self, placeholder="搜索", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setAccessibleName(placeholder)
        self.setClearButtonEnabled(True)
        self.addAction(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView),
                       QLineEdit.ActionPosition.LeadingPosition)


class SegmentedControl(QWidget):
    """互斥选项组，indexChanged 传出所选索引。"""

    indexChanged = Signal(int)

    def __init__(self, labels, parent=None):
        super().__init__(parent)
        self._group = QButtonGroup(self)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        for idx, label in enumerate(labels):
            button = QToolButton()
            button.setText(str(label))
            button.setAccessibleName(str(label))
            button.setCheckable(True)
            self._group.addButton(button, idx)
            row.addWidget(button)
        self.set_index(0)
        self._group.idToggled.connect(lambda i, checked: self.indexChanged.emit(i) if checked else None)

    def get_index(self):
        return self._group.checkedId()

    def set_index(self, index):
        button = self._group.button(index)
        if button is not None:
            button.setChecked(True)


class RangeSlider(QWidget):
    """以两个独立可聚焦的原生滑块调整闭区间，始终保持下界 ≤ 上界。"""

    rangeChanged = Signal(int, int)

    def __init__(self, minimum=0, maximum=100, parent=None):
        super().__init__(parent)
        if minimum > maximum:
            raise ValueError("minimum 不能大于 maximum。")
        self.lower = QSlider(Qt.Orientation.Horizontal)
        self.upper = QSlider(Qt.Orientation.Horizontal)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        for label, slider in (("下界", self.lower), ("上界", self.upper)):
            slider.setRange(minimum, maximum)
            slider.setAccessibleName(label)
            row.addWidget(QLabel(label))
            row.addWidget(slider)
        self.upper.setValue(maximum)
        self.lower.valueChanged.connect(lambda v: self.set_values(v, max(v, self.upper.value())))
        self.upper.valueChanged.connect(lambda v: self.set_values(min(v, self.lower.value()), v))

    def set_values(self, low, high):
        from PySide6.QtCore import QSignalBlocker
        lo, hi = self.lower.minimum(), self.lower.maximum()
        low = max(lo, min(hi, int(low)))
        high = max(low, min(hi, int(high)))
        with QSignalBlocker(self.lower), QSignalBlocker(self.upper):
            self.lower.setValue(low)
            self.upper.setValue(high)
        self.rangeChanged.emit(low, high)

    def get_values(self):
        return self.lower.value(), self.upper.value()


class Stepper(SegmentedControl):
    """显示当前步骤，用相同的选项组接口切换工作流阶段。"""

    def __init__(self, labels, parent=None):
        super().__init__([f"{i + 1}  {label}" for i, label in enumerate(labels)], parent)


class Skeleton(QWidget):
    """静态占位骨架；不启动空闲动画，尺寸可由宿主布局控制。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("内容载入占位")
        self.setMinimumSize(96, 44)

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self.palette().color(QPalette.ColorRole.Mid)
        color.setAlpha(110)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        for i, fraction in enumerate((.86, .65, .75)):
            width = (self.width() - 10) * fraction
            painter.drawRoundedRect(QRectF(4, 5 + i * 13, width, 6), 3, 3)


class EmptyState(QWidget):
    """同时给出空状态的含义和下一步，而不是只显示插画。"""

    def __init__(self, title, description, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        label = QLabel(title)
        font = label.font()
        font.setBold(True)
        label.setFont(font)
        layout.addWidget(label)
        description_label = QLabel(description)
        description_label.setWordWrap(True)
        layout.addWidget(description_label)


class CommandPalette(QDialog):
    """按名称筛选并选择已有命令。只发出选择信号，不执行任意字符串。"""

    selected = Signal(str)

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self.setWindowTitle("命令面板")
        self.resize(440, 280)
        layout = QVBoxLayout(self)
        self.search = SearchInput("查找命令…")
        self.commands = QListWidget()
        self.commands.addItems([str(name) for name in names])
        self.commands.setAccessibleName("可执行命令")
        layout.addWidget(self.search)
        layout.addWidget(self.commands)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._choose)
        self.commands.itemActivated.connect(lambda *_: self._choose())
        self._filter("")

    def _filter(self, query):
        visible = []
        for i in range(self.commands.count()):
            item = self.commands.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())
            if not item.isHidden():
                visible.append(item)
        self.commands.setCurrentItem(visible[0] if visible else None)

    def _choose(self):
        item = self.commands.currentItem()
        if item is not None and not item.isHidden():
            self.selected.emit(item.text())
            self.accept()

