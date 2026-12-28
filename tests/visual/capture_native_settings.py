"""Fixed native Qt Widgets app; only the imported SindreQtStyle build changes."""
import argparse
import json
import sys
from pathlib import Path

import PySide6
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QDialog, QWidget, QLabel, QGroupBox,
                              QFormLayout, QVBoxLayout, QHBoxLayout, QListWidget, QTabWidget,
                              QPushButton, QLineEdit, QComboBox, QCheckBox, QSlider, QSpinBox,
                              QProgressBar, QRadioButton, QSizePolicy)
import sindreqtstyle

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode")
parser.add_argument("prefix")
# 保留历史截图尺寸。不同系统字体和缩放的对照组可统一指定更高的窗口。
parser.add_argument("--height", type=int, default=650)
parser.add_argument("--example-font", action="store_true", help="与通用示例使用相同的中文字体环境")
args = parser.parse_args()
mode, prefix, height = args.mode, args.prefix, args.height
if args.example_font:
    from PySide6.QtCore import QLocale
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples" / "universal"))
    from showcase import init
    QLocale.setDefault(QLocale("zh_CN"))
app = QApplication([])
if args.example_font:
    init(app)
# 同一个未设置对象名、QSS 或调色板的业务窗口。保留历史三种命令，再支持六种组合。
legacy = {"light": ("premium", "light"), "dark": ("premium", "dark"), "modern": ("modern", "light")}
preset, scheme = legacy[mode] if mode in legacy else mode.split("-", 1)
sindreqtstyle.set_theme(preset, mode=scheme)
win = QDialog()
win.setWindowTitle("工作环境设置")
win.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
win.resize(960, height)
outer = QHBoxLayout(win)
outer.setContentsMargins(18, 18, 18, 18)
outer.setSpacing(20)
nav = QListWidget()
nav.addItems(["常规", "外观", "文件管理", "高级选项"])
nav.setCurrentRow(1)
nav.setFixedWidth(148)
nav.setAccessibleName("设置分类")
outer.addWidget(nav)
pane = QVBoxLayout()
pane.setSpacing(12)
heading = QLabel("外观与交互")
title = heading.font()
title.setPointSizeF(17)
title.setBold(True)
heading.setFont(title)
pane.addWidget(heading)
pane.addWidget(QLabel("控制编辑界面的显示方式、布局及默认交互。"))

def form(name):
    box = QGroupBox(name)
    layout = QFormLayout(box)
    layout.setContentsMargins(12, 9, 12, 12)
    layout.setHorizontalSpacing(16)
    layout.setVerticalSpacing(9)
    layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)
    pane.addWidget(box)
    return layout

appearance = form("外观")
picker = QComboBox()
picker.addItems(["跟随系统", "浅色", "深色"])
appearance.addRow("色彩模式", picker)
density = QComboBox()
density.addItems(["常规", "紧凑", "宽松"])
appearance.addRow("界面密度", density)
profile = QLineEdit("默认工作区")
appearance.addRow("配置名称", profile)
zoom = QSlider(Qt.Orientation.Horizontal)
zoom.setRange(80, 175)
zoom.setValue(100)
appearance.addRow("界面缩放", zoom)
options = form("交互")
marks = QCheckBox("显示工具提示")
marks.setChecked(True)
options.addRow("提示", marks)
motion = QComboBox()
motion.addItems(["轻量", "弹簧", "关闭"])
motion.setCurrentIndex(1)
options.addRow("交互动效", motion)
cache = QSpinBox()
cache.setRange(64, 2048)
cache.setValue(256)
cache.setSuffix(" MB")
options.addRow("预览缓存", cache)
export = QPushButton("导出配置")
export.setEnabled(False)
options.addRow("同步", export)
pane.addStretch(1)
footer = QHBoxLayout()
footer.addStretch()
cancel = QPushButton("恢复默认")
apply = QPushButton("应用")
# Qt native default button; no sindreRole, custom stylesheet or palette in this app.
apply.setDefault(True)
cancel.setMinimumWidth(114)
apply.setMinimumWidth(114)
footer.addWidget(cancel)
footer.addWidget(apply)
pane.addLayout(footer)
outer.addLayout(pane, 1)
# Leave the initial focus on the name input. Native keyboard and pressed-state evidence.
win.show()
app.processEvents()
profile.setFocus()
profile.setCursorPosition(0)
# Prevent a cursor blink difference in identical screenshots while retaining the focus ring.
app.setCursorFlashTime(0)
app.processEvents()
QTest.mouseMove(win, win.rect().topLeft() + __import__("PySide6.QtCore",fromlist=["QPoint"]).QPoint(2, 3))
QTest.qWait(120)
img = win.grab().toImage()
assert img.width() == round(960*win.devicePixelRatioF()) and img.height() == round(height*win.devicePixelRatioF()), img.size()
assert img.save(prefix + ".png")
rects = {key: [obj.mapTo(win, obj.rect().topLeft()).x(),obj.mapTo(win,obj.rect().topLeft()).y(), obj.width(), obj.height()]
         for key,obj in {"apply": apply,"cancel":cancel,"name":profile, "navigation":nav}.items()}
evidence = {"qt":PySide6.__version__,"qpa":app.platformName(),"dpr":win.devicePixelRatioF(),
            "image_size":[img.width(),img.height()],"mode": mode,"positions":rects}
print(json.dumps(evidence))
