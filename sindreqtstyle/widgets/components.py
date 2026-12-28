"""补齐 Qt Widgets 缺少的通用组件。尽量组合原生控件，保留键盘操作与系统辅助功能。"""

from sindreqtstyle._qt import (
    Property,
    QButtonGroup,
    QCheckBox,
    QColor,
    QDialog,
    QEasingCurve,
    QEvent,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPainter,
    QPalette,
    QPen,
    QPropertyAnimation,
    QRectF,
    QSize,
    QSizePolicy,
    QSlider,
    QStyle,
    Qt,
    QTimer,
    QToolButton,
    QVBoxLayout,
    QWidget,
    Signal,
    Slot,
)


def _contrast_color(background, *colors):
    """选取调色板中对比度最高的色用于细小轮廓和拇指，不把浅色主题常量套到深色。"""
    def luminance(color):
        channels = color.getRgbF()[:3]
        linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
        return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))

    base = luminance(background)

    def contrast(color):
        other = luminance(color)
        return (max(base, other) + .05) / (min(base, other) + .05)

    # 优先遵循宿主/高对比调色板，只有极端低对比输入才使用黑白后备。
    best = max(colors, key=contrast)
    if contrast(best) >= 4.5:
        return best
    return max((best, QColor("black"), QColor("white")), key=contrast)


class Switch(QCheckBox):
    """语义和键盘行为与 QCheckBox 相同；切换时有局部动效，减少动效时立即显示终态。"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        # 拇指自行绘制，通用复选框不应叠加第二个原生指示器。
        self.setProperty("sindreOwnsIndicatorMotion", True)
        from sindreqtstyle.animation import get_motion_policy
        self._motion = get_motion_policy()
        self._position = float(self.isChecked())
        self._slide = QPropertyAnimation(self, b"position", self)
        self._slide.finished.connect(self._finish)
        self.toggled.connect(self._move_thumb)
        self._motion.policyChanged.connect(self._finish)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(49 + self.fontMetrics().horizontalAdvance(self.text()),
                     max(28, self.fontMetrics().height() + 8))

    def minimumSizeHint(self):
        return self.sizeHint()

    @Slot()
    def _finish(self):
        self._slide.stop()
        self._set_position(float(self.isChecked()))

    def _move_thumb(self, checked):
        self._slide.stop()
        start = self._position
        end = float(checked)
        settings = self._motion.get_policy()
        if (self.isVisible() and self.isEnabled() and settings["enabled"]
                and self.property("sindreMotion") is not False):
            curve = QEasingCurve(settings["easing"])
            if settings["mode"] == "spring":
                # 18px 行程上的有限回弹需要可见的位移，预留轨道内边距避免跑出轨道。
                curve.setOvershoot(1.65)
            self._slide.setEasingCurve(curve)
            self._slide.setDuration(settings["duration_ms"])
            self._slide.setStartValue(start)
            self._slide.setEndValue(end)
            self._slide.start()
        else:
            self._set_position(end)

    def _set_position(self, value):
        # 即使快速重复点击、从过冲的一帧反向运动，也不允许拇指越过轨道端点。
        self._position = max(-.12, min(1.12, float(value)))
        self.update()

    position = Property(float, lambda self: self._position, _set_position)

    def event(self, event):
        if (event.type() == QEvent.Type.DynamicPropertyChange and bytes(event.propertyName()) == b"sindreMotion"
                and self.property("sindreMotion") is False and hasattr(self, "_slide")):
            self._finish()
        return super().event(event)

    def hideEvent(self, event):
        self._finish()
        super().hideEvent(event)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.EnabledChange and not self.isEnabled() and hasattr(self, "_slide"):
            self._finish()
        super().changeEvent(event)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        group = pal.currentColorGroup() if self.isEnabled() else QPalette.ColorGroup.Disabled
        role = QPalette.ColorRole
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x = self.width() - 42 if rtl else 2
        y = (self.height() - 20) / 2
        bg = pal.color(group, role.Window)
        text_color = pal.color(group, role.WindowText)
        accent = getattr(role, "Accent", role.Highlight)
        if not self.isEnabled():
            track = pal.color(group, role.Button)
        else:
            track = pal.color(group, accent if self.isChecked() else role.Mid)
        outline = _contrast_color(bg, text_color, pal.color(group, role.Text))
        # 边框勾勒两种状态，拇指位置本身也表示状态，而非只靠颜色。
        painter.setPen(QPen(outline if self.isEnabled() else text_color, 1))
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(x, y, 40, 20), 10, 10)
        value = 1.0 - self._position if rtl else self._position
        thumb = _contrast_color(track, pal.color(group, role.ButtonText), pal.color(group, role.Base),
                                pal.color(group, role.WindowText))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(thumb)
        painter.drawEllipse(QRectF(x + 4 + 18 * value, y + 3, 14, 14))
        area = self.rect().adjusted(0, 0, -47, 0) if rtl else self.rect().adjusted(47, 0, 0, 0)
        painter.setPen(text_color)
        align = Qt.AlignmentFlag.AlignAbsolute | (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft)
        underline = self.style().styleHint(QStyle.StyleHint.SH_UnderlineShortcut, None, self)
        mnemonic = Qt.TextFlag.TextShowMnemonic if underline else Qt.TextFlag.TextHideMnemonic
        painter.drawText(area, int(align | Qt.AlignmentFlag.AlignVCenter) | int(mnemonic), self.text())
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(outline, 1.5, Qt.PenStyle.DotLine))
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
    """有文字说明的加载指示；隐藏或减少动效时只保留静态文字，不显示假定进度。"""

    def __init__(self, text="载入中", parent=None):
        super().__init__(parent)
        from sindreqtstyle._qt import QProgressBar
        from sindreqtstyle.animation import get_motion_policy
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(text)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(text)
        row.addWidget(self.label)
        row.addWidget(self.bar, 1)
        self._motion = get_motion_policy()
        self._motion.policyChanged.connect(self._refresh)
        self._refresh()

    @Slot()
    def _refresh(self):
        enabled = (self.isVisible() and self.isEnabled() and self._motion.get_policy()["enabled"]
                   and self.property("sindreMotion") is not False)
        self.bar.setRange(0, 0 if enabled else 1)
        self.bar.setValue(0)
        self.bar.setVisible(enabled)

    def event(self, event):
        if (event.type() == QEvent.Type.DynamicPropertyChange and bytes(event.propertyName()) == b"sindreMotion"
                and hasattr(self, "_motion")):
            self._refresh()
        return super().event(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh()

    def hideEvent(self, event):
        self.bar.setRange(0, 1)
        self.bar.hide()
        super().hideEvent(event)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.EnabledChange and hasattr(self, "_motion"):
            self._refresh()
        super().changeEvent(event)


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
        from sindreqtstyle import get_icon
        from sindreqtstyle.theme.manager import manager
        self._search_action = self.addAction(get_icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        manager().themeChanged.connect(self._refresh_icon)

    @Slot()
    def _refresh_icon(self):
        # 复用唯一 QAction；重新分配主题矢量，避免平台原生的行内图标缓存旧颜色。
        from sindreqtstyle import get_icon
        self._search_action.setIcon(get_icon("search"))


class SegmentedControl(QWidget):
    """互斥选项组，indexChanged 传出所选索引。"""

    indexChanged = Signal(int)

    def __init__(self, labels, parent=None):
        super().__init__(parent)
        self._group = QButtonGroup(self)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        row.setAlignment(Qt.AlignmentFlag.AlignLeading)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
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
        from sindreqtstyle._qt import QSignalBlocker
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
        from sindreqtstyle._qt import QRectF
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
        self.empty = QFrame()
        self.empty.setObjectName("commandEmpty")
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setContentsMargins(12, 18, 12, 16)
        empty_layout.setSpacing(8)
        self.empty_title = QLabel()
        font = self.empty_title.font()
        font.setBold(True)
        self.empty_title.setFont(font)
        empty_layout.addWidget(self.empty_title)
        self.empty_help = QLabel()
        self.empty_help.setWordWrap(True)
        self.empty_help.setProperty("sindreRole", "muted")
        empty_layout.addWidget(self.empty_help)
        self.clear_search = QToolButton()
        self.clear_search.setText("清除搜索")
        self.clear_search.clicked.connect(self._reset_search)
        empty_layout.addWidget(self.clear_search, 0, Qt.AlignmentFlag.AlignLeading)
        empty_layout.addStretch(1)
        layout.addWidget(self.empty, 1)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._choose)
        self.commands.itemActivated.connect(lambda *_: self._choose())
        self._filter("")
        # 窗口还未激活时也记录初始焦点，激活后直接输入命令。
        self.search.setFocus()

    def _filter(self, query):
        visible = []
        for i in range(self.commands.count()):
            item = self.commands.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())
            if not item.isHidden():
                visible.append(item)
        self.commands.setCurrentItem(visible[0] if visible else None)
        self.commands.setVisible(bool(visible))
        self.empty.setVisible(not visible)
        if not visible:
            self.empty_title.setText("没有匹配的命令" if query else "暂无可用命令")
            self.empty_help.setText("换个关键词，或清除搜索查看全部命令。" if query
                                    else "当前没有注册命令，可按 Esc 关闭。")
            self.clear_search.setVisible(bool(query))

    def _reset_search(self, *_):
        self.search.clear()
        self.search.setFocus()

    def _choose(self):
        item = self.commands.currentItem()
        if item is not None and not item.isHidden():
            self.selected.emit(item.text())
            self.accept()
