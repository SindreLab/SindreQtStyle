"""原生 Qt 偏好设置布局示例：一行 set_theme，业务自己管理内容尺寸与选项。

用法：
    python examples/preferences_app.py --preset premium --mode light
    python examples/preferences_app.py --preset premium --mode dark --capture /tmp/preferences.png

不设置业务 QSS、不替换基础控件；配置仅属于演示会话。
"""
from argparse import ArgumentParser
from pathlib import Path

from sindreqtstyle._qt import PYQT5, QFont, QPalette, QSize, Qt

if PYQT5:
    from PyQt5.QtTest import QTest
else:
    from PySide6.QtTest import QTest
from sindreqtstyle import get_icon, get_theme, set_theme
from sindreqtstyle._qt import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


def label(text, *, points=None, heading=False, muted=False):
    widget = QLabel(text)
    font = widget.font()
    if points is not None:
        font.setPointSizeF(points)
    if heading:
        font.setWeight(QFont.Weight.DemiBold)
    widget.setFont(font)
    if muted:
        widget.setForegroundRole(QPalette.ColorRole.PlaceholderText)
    return widget


class Preferences(QDialog):
    """设置面板中的文字宽度、行高与字段的可编辑范围由宿主控制，而非主题引擎。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("工作区设置")
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self.resize(960, 650)
        self.fields = {}
        self.defaults = {}
        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 14, 26, 18)
        outer.setSpacing(24)

        side = QVBoxLayout()
        side.setSpacing(12)
        side.addWidget(label("工作区", points=13, heading=True))
        side.addWidget(label("本地设置", muted=True))
        nav = QListWidget()
        nav.setFixedWidth(188)
        for name, icon in (("常规", "settings"), ("外观与交互", "sun"),
                           ("文件管理", "folder"), ("高级选项", "panel")):
            nav.addItem(name)
            nav.item(nav.count()-1).setIcon(get_icon(icon))
        nav.setIconSize(QSize(17, 17))
        nav.setAccessibleName("设置分类")
        nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side.addWidget(nav, 1)
        side.addWidget(label("Sindre · 桌面应用", muted=True))
        outer.addLayout(side)

        body = QVBoxLayout()
        body.setSpacing(12)
        self.pages = QStackedWidget()
        body.addWidget(self.pages, 1)
        self.create_pages()
        self.values = dict(self.defaults)
        nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        nav.setCurrentRow(1)
        foot = QHBoxLayout()
        self.status = label("配置只在本次会话中生效", muted=True)
        foot.addWidget(self.status, 1)
        restore = QPushButton("恢复默认")
        apply = QPushButton("应用")
        restore.setMinimumWidth(108)
        apply.setMinimumWidth(108)
        apply.setDefault(True)
        restore.clicked.connect(self.restore)
        apply.clicked.connect(self.apply)
        foot.addWidget(restore)
        foot.addWidget(apply)
        body.addLayout(foot)
        outer.addLayout(body, 1)

    def page(self, title, description):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 2, 0, 4)
        layout.setSpacing(8)
        layout.addWidget(label(title, points=20, heading=True))
        layout.addWidget(label(description, muted=True))
        layout.addSpacing(9)
        self.pages.addWidget(panel)
        return layout

    def group(self, parent, title):
        parent.addWidget(label(title, points=11.5, heading=True))
        box = QFrame()
        # 这里仅演示已有可选语义角色；没有业务 QSS，原生应用不需要使用该角色。
        box.setProperty("sindreRole", "panel")
        box.setAccessibleName(title)
        form = QVBoxLayout(box)
        form.setContentsMargins(16, 11, 16, 16)
        form.setSpacing(14)
        parent.addWidget(box)
        return form

    def row(self, form, key, title, description, control, width, value):
        if width is not None:
            control.setMinimumWidth(max(round(width * .86), control.minimumSizeHint().width()))
            control.setMaximumWidth(max(width, control.sizeHint().width()))
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(label(title))
        detail = label(description, muted=True)
        detail.setWordWrap(True)
        text.addWidget(detail)
        group = QHBoxLayout()
        group.setSpacing(24)
        group.addLayout(text, 1)
        group.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.addLayout(group)
        control.setAccessibleName(title)
        self.fields[key] = control
        self.defaults[key] = value
        self.set_value(control, value)

    def create_pages(self):
        def choice(*entries):
            control = QComboBox()
            control.addItems(entries)
            return control

        def count(minimum, maximum, suffix):
            control = QSpinBox()
            control.setRange(minimum, maximum)
            control.setSuffix(suffix)
            return control

        current = get_theme()
        general = self.page("常规", "设置工作区的名称、启动行为和语言。")
        common = self.group(general, "工作区")
        self.row(common, "name", "配置名称", "用于识别当前工作区的本地配置。",
                 QLineEdit(), 224, "默认工作区")
        self.row(common, "startup", "启动时", "选择工作区的启动偏好（示例参数）。",
                 choice("最近项目", "空白窗口"), 188, 0)
        self.row(common, "language", "界面语言", "记录界面的语言偏好（示例参数）。",
                 choice("简体中文", "English"), 148, 0)
        general.addStretch(1)

        appearance = self.page("外观与交互", "调整窗口外观、信息密度和操作反馈。")
        form = self.group(appearance, "界面外观")
        color_mode = ("system", "light", "dark").index(current["mode"])
        self.row(form, "appearance", "色彩模式", "使用浅色、深色，或跟随操作系统。",
                 choice("跟随系统", "浅色", "深色"), 176, color_mode)
        density = ("compact", "normal", "comfortable").index(current["density"])
        self.row(form, "density", "界面密度", "调整控件尺寸与工作区信息量。",
                 choice("紧凑", "常规", "宽松"), 144, density)
        self.row(form, "titlebar", "标题栏", "在支持的窗口使用主题标题栏。",
                 QCheckBox("使用"), None, bool(current["titlebar"]))
        form = self.group(appearance, "操作反馈")
        self.row(form, "motion", "交互动效", "按钮与选择控件的反馈，随应用生效。",
                 choice("轻量", "弹簧", "机械", "关闭"), 148,
                 ("subtle", "spring", "mechanical", "none").index(current["animation"]))
        self.row(form, "tooltips", "工具提示", "记录在鼠标悬停时显示说明的偏好。",
                 QCheckBox("启用"), None, True)
        appearance.addStretch(1)

        files = self.page("文件管理", "设置默认保存格式与临时文件管理。")
        storage = self.group(files, "输出")
        self.row(storage, "format", "默认格式", "选择模拟项目的首选导出格式。",
                 choice("PLY", "STL", "OBJ"), 104, 0)
        self.row(storage, "cache", "预览缓存", "配置示例应用记录的缓存容量。",
                 count(64, 2048, " MB"), 138, 256)
        files.addStretch(1)

        advanced = self.page("高级选项", "选择界面的辅助功能与会话参数。")
        prefs = self.group(advanced, "辅助功能")
        scale = QSlider(Qt.Orientation.Horizontal)
        scale.setRange(80, 160)
        scale.setTickInterval(20)
        self.row(prefs, "zoom", "界面缩放", "示例应用接收的逻辑缩放值（百分比）。",
                 scale, 232, 100)
        self.row(prefs, "quality", "预览质量", "记录模拟工作区的预览质量偏好。",
                 choice("标准", "高质量"), 148, 0)
        advanced.addStretch(1)

    @staticmethod
    def set_value(widget, value):
        if isinstance(widget, QComboBox):
            widget.setCurrentIndex(value)
        elif isinstance(widget, QLineEdit):
            widget.setText(value)
        elif isinstance(widget, QCheckBox):
            widget.setChecked(value)
        else:
            widget.setValue(value)

    @staticmethod
    def get_value(widget):
        if isinstance(widget, QComboBox):
            return widget.currentIndex()
        if isinstance(widget, QLineEdit):
            return widget.text()
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        return widget.value()

    def restore(self):
        for key, control in self.fields.items():
            self.set_value(control, self.defaults[key])
        self.status.setText("已恢复起始选项，可应用")

    def apply(self):
        current = get_theme()
        set_theme(current["theme"], mode=("system", "light", "dark")[self.fields["appearance"].currentIndex()],
                  density=("compact", "normal", "comfortable")[self.fields["density"].currentIndex()],
                  animation=("subtle", "spring", "mechanical", "none")[self.fields["motion"].currentIndex()],
                  titlebar=self.fields["titlebar"].isChecked())
        self.values = {key: self.get_value(control) for key, control in self.fields.items()}
        self.status.setText("已应用本次会话配置")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=("modern", "premium", "studio"), default="premium")
    parser.add_argument("--mode", choices=("light", "dark", "system"), default="system")
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    app = QApplication([])
    set_theme(args.preset, mode=args.mode)
    win = Preferences()
    win.show()
    if args.capture:
        app.processEvents()
        win.fields["appearance"].setFocus()
        app.setCursorFlashTime(0)
        QTest.qWait(150)
        if not win.grab().save(str(args.capture)):
            raise RuntimeError("无法保存实际窗口截图")
    else:
        app.exec()


if __name__ == "__main__":
    main()
