"""本地通用主题样板。业务数据为合成样本，文件操作只影响本次预览。"""

import argparse
import os
import sys
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import NamedTuple

import sindreqtstyle as ss
from art import AA, EMPTY, NO, A, P, Preview, Q, Qt, R, Rail, Swatch, file_icon, icon
from design import NAMES, Theme, apply, mix, preset, stylesheet
from sindreqtstyle._qt import QShortcut, font_families, icon_pixmap, watch_scheme
from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle._qt import QtWidgets as W
from sindreqtstyle.theme.manager import manager
from sindreqtstyle.widgets.components import Switch


class Page(IntEnum):
    """侧栏顺序也用于截屏定位。导出和快捷键只打开弹窗。"""

    FILES = 0
    RECENT = 1
    FAVORITES = 2
    TRASH = 3
    APPEARANCE = 4
    EXPORT = 5
    SHORTCUTS = 6


class Settings(NamedTuple):
    """“应用”保存当前快照，“取消”恢复上次保存的快照。"""

    name: str = "modern"
    mode: str = "light"
    accent_index: int = 0
    density_index: int = 0
    zoom: int = 100
    animate: bool = True


DENSITIES = ("normal", "compact", "comfortable")
FILE_TYPES = {
    "DIR": "文件夹",
    "DOC": "文档",
    "PDF": "文档",
    "TXT": "文档",
    "XLS": "表格",
    "CSV": "表格",
    "PNG": "图片",
    "ZIP": "压缩包",
}


@dataclass
class FileEntry:
    """仅在内存中操作。过滤或排序后仍通过同一条记录更新收藏和回收站。"""

    name: str
    extension: str
    size: str
    modified: str
    favorite: bool = False
    deleted: bool = False

    @property
    def category(self):
        return FILE_TYPES[self.extension]


def box(w=None, margin=(0, 0, 0, 0), gap=0, row=False):
    layout = W.QHBoxLayout(w) if row else W.QVBoxLayout(w)
    layout.setContentsMargins(*margin)
    layout.setSpacing(gap)
    return layout


def line(w=None, margin=(0, 0, 0, 0), gap=0):
    return box(w, margin, gap, True)


# Qt 5 和 Qt 6 的字重数值范围不同，示例按语义映射设计字重。
FONT_WEIGHTS = {
    400: G.QFont.Weight.Normal,
    500: G.QFont.Weight.Medium,
    600: G.QFont.Weight.DemiBold,
    700: G.QFont.Weight.Bold,
}


def font(o, size=14, weight=400, en=False):
    f = o.font()
    if en and "Segoe UI" in font_families():
        f.setFamily("Segoe UI")
    f.setPixelSize(size)
    f.setWeight(FONT_WEIGHTS[weight])
    o.setFont(f)
    return o


def text(s, size=14, weight=400, role="ink", en=False):
    o = font(W.QLabel(s), size, weight, en)
    o.setObjectName(role)
    return o


def panel(name):
    w = W.QFrame()
    w.setObjectName(name)
    return w


def rule():
    w = panel("rule")
    w.setFixedHeight(1)
    return w


def tool(s, hint=None):
    o = W.QToolButton()
    o.setText(s)
    o.setAutoRaise(True)
    o.setAccessibleName(hint or s.strip())
    if hint:
        o.setToolTip(hint)
    o.setToolButtonStyle(
        Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        if s
        else Qt.ToolButtonStyle.ToolButtonIconOnly
    )
    o.setObjectName("quiet")
    o.setCursor(Qt.CursorShape.PointingHandCursor)
    o.setIconSize(C.QSize(18, 18))
    return o


def button(s, main=False, minimum=92):
    b = font(W.QPushButton(s), 14, 500 if main else 400)
    b.setMinimumWidth(minimum)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if main:
        b.setProperty("sindreRole", "primary")
    return b


class Toggle(Switch):
    def paintEvent(self, e):
        p = G.QPainter(self)
        p.setRenderHint(AA)
        t = self.theme
        x = 3
        y = self.height() / 2 - 11
        track = t["accent"] if self.isChecked() else mix(t["muted"], t["panel"], 0.27)
        p.setBrush(Q(track))
        p.setPen(NO)
        p.drawRoundedRect(R(x, y, 40, 22), 11, 11)
        pos = P(x + 11 + 18 * self.position, y + 11)
        p.setBrush(Q(0, 15, 52, 38))
        p.drawEllipse(pos + P(0, 1), 8.6, 8.6)
        p.setBrush(Q("#FFFFFF" if not t.dark or not self.isChecked() else "#10213A"))
        p.drawEllipse(pos, 8.25, 8.25)
        if self.hasFocus():
            p.setPen(G.QPen(Q(t["focus"]), 1.2))
            p.setBrush(EMPTY)
            p.drawRoundedRect(R(x - 2, y - 2, 44, 26), 13, 13)
        p.end()


def configure_caption(win, t):
    """只在库已安装标题栏时调整示例图标，保留平台回退的原生装饰。"""
    bar = win.findChild(W.QWidget, "sindreWindowTitleBar")
    if not bar or not hasattr(bar, "title_label"):
        return
    if isinstance(win, W.QMainWindow):
        bar.row.setContentsMargins(24, 0, 6, 0)
        bar.row.setSpacing(6)
        font(bar.title_label, 17, 600, True)
        if not hasattr(bar, "exampleBrand"):
            bar.icon_label.setFixedSize(0, 0)
            bar.exampleBrand = W.QLabel(bar)
            bar.exampleBrand.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents
            )
            bar.exampleBrand.setFixedSize(26, 26)
            bar.row.insertWidget(0, bar.exampleBrand)
            bar.row.setSpacing(3)
        bar.exampleBrand.setPixmap(
            icon_pixmap(icon("brand", t["accent"], 26), C.QSize(26, 26), win.devicePixelRatioF())
        )
        bg = G.QLinearGradient(0, 0, t.sidebar_width, 0)
        bg.setColorAt(0, Q(t["rail"]))
        bg.setColorAt(0.995, Q(t["rail"]))
        bg.setColorAt(0.999, Q(t["edge"]))
        bg.setColorAt(1, Q(t["panel"]))
    else:
        bg = Q(t["dialog"])
        bar.row.setContentsMargins(19, 0, 3, 0)
        font(bar.title_label, 14, 500)
    pal = bar.palette()
    pal.setBrush(G.QPalette.ColorRole.Window, G.QBrush(bg))
    bar.setPalette(pal)
    bar.setAutoFillBackground(True)
    bar.update()


def init(app):
    """仅示例进程选择可用中文字体，Windows 离屏后端需要手动注册系统字体。"""
    if (
        app.platformName() == "offscreen"
        and sys.platform == "win32"
        and "WINDIR" in os.environ
    ):
        for name in (
            "Noto Sans SC (TrueType).otf",
            "Noto Sans SC Medium (TrueType).otf",
            "Noto Sans SC Bold (TrueType).otf",
            "msyh.ttc",
            "msyhbd.ttc",
            "segoeui.ttf",
            "seguisb.ttf",
            "segoeuib.ttf",
        ):
            file = Path(os.environ["WINDIR"]) / "Fonts" / name
            if file.is_file():
                G.QFontDatabase.addApplicationFont(str(file))
    for fam in [
        "Noto Sans SC",
        "Microsoft YaHei UI",
        "PingFang SC",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
    ]:
        if fam in font_families():
            f = G.QFont(fam)
            f.setPixelSize(14)
            f.setHintingPreference(G.QFont.HintingPreference.PreferNoHinting)
            app.setFont(f)
            break


class ShowcaseWindow(W.QMainWindow):
    """一个主窗口演示设置和文件列表。设置基线只在本次会话内更新。"""

    def __init__(self, name, mode):
        super().__init__()
        self.setWindowTitle("SindreQtStyle")
        self.setWindowIcon(icon("brand", "#235FFF", 26))
        self.name = name
        self.mode = mode
        self.accent_index = 0
        self._busy = True
        self.page = Page.APPEARANCE
        self.setMinimumSize(1020, 740)
        self.resize(1120, 764)
        self.root = W.QWidget()
        self.setCentralWidget(self.root)
        layout = line(self.root)
        self.rail = Rail()
        layout.addWidget(self.rail)
        self.body = panel("body")
        layout.addWidget(self.body, 1)
        self.bodybox = box(self.body)
        self.pages = W.QStackedWidget()
        self.bodybox.addWidget(self.pages)
        self.create_nav()
        self.appearance()
        self.library()
        self._busy = False
        self.retheme()
        self.baseline = self.settings()
        watch_scheme(W.QApplication.styleHints(), self.system_changed)
        self.go(Page.APPEARANCE)
        QShortcut(G.QKeySequence("Ctrl+E"), self, activated=self.export)
        QShortcut(G.QKeySequence("Ctrl+F"), self, activated=self.find)
        QShortcut(
            G.QKeySequence("Ctrl+,"), self, activated=lambda: self.go(Page.APPEARANCE)
        )

    def create_nav(self):
        layout = box(self.rail, (14, 20, 14, 16), 3)
        self.nav_buttons = []
        self.spec = [
            ("folder", "全部文件"),
            ("time", "最近使用"),
            ("star", "我的收藏"),
            ("trash", "回收站"),
            ("palette", "外观与交互"),
            ("export", "导出设置"),
            ("keyboard", "快捷键"),
        ]
        for i, (sym, title) in enumerate(self.spec):
            if i in (Page.FILES, Page.APPEARANCE):
                if i == Page.APPEARANCE:
                    layout.addSpacing(18)
                    layout.addWidget(rule())
                    layout.addSpacing(18)
                layout.addWidget(
                    text(
                        "    " + ("工作空间" if i == Page.FILES else "偏好设置"),
                        12,
                        500,
                        "dim",
                    )
                )
                layout.addSpacing(5)
            b = font(W.QPushButton("  " + title), 14)
            b.setIconSize(C.QSize(19, 19))
            b.setObjectName("nav")
            b.setCheckable(i <= Page.APPEARANCE)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked=False, k=i: self.go(k))
            self.nav_buttons.append(b)
            layout.addWidget(b)
        layout.addStretch(1)
        self.about = tool("  帮助与关于")
        self.about.clicked.connect(lambda: self.info(False))
        layout.addWidget(self.about, 0, A.AlignLeft)

    def appearance(self):
        self.prefs = W.QWidget()
        self.pages.addWidget(self.prefs)
        self.outer = v = box(self.prefs, (38, 4, 38, 23))
        heading = line()
        self.title = text("外观与交互", 26, 700)
        heading.addWidget(self.title)
        heading.addStretch()
        self.reset = tool(" 恢复默认")
        self.reset.clicked.connect(lambda: self.restore(Settings()))
        heading.addWidget(self.reset)
        v.addLayout(heading)
        v.addSpacing(21)
        v.addWidget(text("界面主题", 15, 500))
        v.addSpacing(10)
        self.themes = line(gap=18)
        self.covers = []
        self.theme_buttons = W.QButtonGroup(self)
        for i, name in enumerate(NAMES):
            pane = box(gap=6)
            cover = Preview(i)
            cover.clicked.connect(lambda checked=False, k=i: self.select_theme(k))
            self.theme_buttons.addButton(cover, i)
            caption = text(name.title(), 15, 600, "ink", True)
            caption.setAlignment(A.AlignCenter)
            self.covers.append((cover, caption))
            pane.addWidget(cover)
            pane.addWidget(caption)
            self.themes.addLayout(pane, 1)
        v.addLayout(self.themes)
        v.addSpacing(13)
        self.segments = panel("seg")
        sl = line(self.segments, (3, 3, 3, 3), 2)
        self.modes = W.QButtonGroup(self)
        for i, (name, value) in enumerate(
            zip(["浅色", "深色", "跟随系统"], ["light", "dark", "system"])
        ):
            b = tool(" " + name)
            b.setObjectName("segbtn")
            b.setIconSize(C.QSize(16, 16))
            b.setCheckable(True)
            self.modes.addButton(b, i)
            b.clicked.connect(lambda checked=False, key=value: self.set_mode(key))
            sl.addWidget(b)
        swatches = W.QWidget()
        self.accent_buttons = W.QButtonGroup(self)
        sw = line(swatches, gap=10)
        for i, name in enumerate(("主题色", "靛紫", "青绿", "松绿", "琥珀", "珊瑚")):
            b = Swatch()
            self.accent_buttons.addButton(b, i)
            b.setAccessibleName(name)
            b.setToolTip(name)
            b.clicked.connect(lambda checked=False, k=i: self.set_accent(k))
            sw.addWidget(b)
        self.density = W.QComboBox()
        self.density.addItems(["标准", "紧凑", "宽松"])
        self.density.setCurrentIndex(self.default_density_index())
        self.density.setFixedWidth(177)
        self.density.currentIndexChanged.connect(self.retheme)
        zoom = W.QWidget()
        z = line(zoom, gap=16)
        self.slider = W.QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(75, 150)
        self.slider.setSingleStep(5)
        self.slider.setPageStep(10)
        self.slider.setValue(100)
        self.slider.setFixedWidth(220)
        self.slider.setAccessibleName("文件列表缩放")
        self.percent = font(W.QSpinBox(), 14, 400, True)
        self.percent.setRange(75, 150)
        self.percent.setSuffix(" %")
        self.percent.setSingleStep(5)
        self.percent.setValue(100)
        self.percent.setFixedWidth(85)
        self.slider.valueChanged.connect(self.percent.setValue)
        self.percent.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(
            lambda *_: self.populate() if self.page != Page.APPEARANCE else None
        )
        z.addWidget(self.slider)
        z.addWidget(self.percent)
        self.toggle = Toggle()
        self.toggle.setChecked(True)
        self.toggle.setFixedSize(46, 28)
        self.toggle.toggled.connect(self.motion)
        self.surface = panel("surface")
        self.fields = box(self.surface)
        v.addWidget(self.surface, 1)
        for name, ctrl in (
            ("颜色模式", self.segments),
            ("强调色", swatches),
            ("界面密度", self.density),
            ("列表缩放", zoom),
            ("交互动效", self.toggle),
        ):
            ctrl.setAccessibleName(name)
            holder = W.QWidget()
            h = line(holder)
            desc = box(gap=3)
            desc.setAlignment(A.AlignVCenter)
            lb = text(name, 15, 500)
            lb.setBuddy(ctrl)
            desc.addWidget(lb)
            if ctrl is self.toggle:
                self.motion_row = holder
                desc.addWidget(text("为悬停、按压和切换添加过渡效果", 13, 400, "muted"))
            h.addLayout(desc)
            h.addStretch(1)
            h.addWidget(ctrl)
            sep = rule()
            if ctrl is self.segments:
                self.first_rule = sep
            self.fields.addWidget(sep)
            self.fields.addWidget(holder, 0 if ctrl is self.toggle else 1)
        self.footer = panel("footer")
        self.footerline = h = line(self.footer, (0, 18, 0, 0), 12)
        self.tip = text("", 13, 400, "muted")
        h.addWidget(self.tip)
        h.addStretch()
        self.undo = button("取消")
        self.undo.clicked.connect(lambda: self.restore(self.baseline))
        self.save = button("应用更改", True, 112)
        self.save.clicked.connect(self.commit)
        h.addWidget(self.undo)
        h.addWidget(self.save)
        v.addWidget(self.footer)

    def motion(self, state):
        if not self._busy:
            ss.set_animation(
                preset(self.name)["defaults"]["animation"] if state else "none"
            )
            self.tip.setText("")

    def commit(self):
        self.baseline = self.settings()
        self.tip.setText("当前会话已应用")

    def settings(self) -> Settings:
        return Settings(
            self.name,
            self.mode,
            self.accent_index,
            self.density.currentIndex(),
            self.slider.value(),
            self.toggle.isChecked(),
        )

    def restore(self, settings: Settings):
        self._busy = True
        try:
            self.name = settings.name
            self.mode = settings.mode
            self.accent_index = settings.accent_index
            self.density.setCurrentIndex(settings.density_index)
            self.slider.setValue(settings.zoom)
            self.toggle.setChecked(settings.animate)
        finally:
            self._busy = False
        self.retheme()

    def select_theme(self, index):
        self.name = NAMES[index]
        # 切换预设时只在所有字段就绪后换肤一次。
        with C.QSignalBlocker(self.density):
            self.density.setCurrentIndex(self.default_density_index())
        self.retheme()

    def default_density_index(self):
        return DENSITIES.index(preset(self.name)["defaults"]["density"])

    def set_mode(self, value):
        self.mode = value
        self.retheme()

    def set_accent(self, k):
        self.accent_index = k
        self.retheme()

    def retheme(self, *_):
        """先让应用主题引擎处理原生控件，再刷新示例独有的图标和面板。"""
        if self._busy:
            return
        self._busy = True
        try:
            self.refresh_theme()
        finally:
            self._busy = False

    def refresh_theme(self):
        mode = self.mode
        dark = mode == "dark" or (
            mode == "system"
            and manager().system_mode() == "dark"
        )
        accent = preset(self.name)["dark" if dark else "light"]["accent"]
        wells = [accent] + (
            ["#BAA2FF", "#48D5CA", "#61D99F", "#F4BD70", "#FF969F"]
            if dark
            else ["#704DE0", "#008584", "#118058", "#AE6009", "#D23956"]
        )
        apply(
            self.name,
            mode,
            accent=wells[self.accent_index] if self.accent_index else None,
            density=DENSITIES[self.density.currentIndex()],
            animate=self.toggle.isChecked(),
        )
        t = self.theme = Theme(self.name, ss.get_theme()["resolved_mode"])
        self.refresh_controls(t, wells)
        self.setStyleSheet(stylesheet(t))
        self.sync_navigation()
        self.populate()
        self.sync_header()
        # 布局事件可能重新计算标题栏尺寸，等 Qt 完成当前一轮布局后再同步。
        C.QTimer.singleShot(0, self.sync_header)

    def refresh_controls(self, t, wells):
        self.rail.theme = t
        self.rail.setFixedWidth(t.sidebar_width)
        self.rail.update()
        self.toggle.theme = t
        self.toggle.update()
        self.reset.setIcon(icon("reset", t["muted"], 17))
        self.about.setIcon(icon("help", t["muted"], 18))
        for i, (cover, caption) in enumerate(self.covers):
            cover.setFixedHeight(t.choose(130, 130, 110))
            cover.theme = t
            cover.setChecked(i == t.index)
            cover.update()
            caption.setObjectName("blue" if t.index == i else "ink")
        self.segments.setFixedHeight(t.control_height + 3)
        k = ["light", "dark", "system"].index(self.mode)
        self.modes.button(k).setChecked(True)
        for i, sym in enumerate(("sun", "moon", "system")):
            b = self.modes.button(i)
            b.setIcon(icon(sym, t["navink"] if i == k else t["muted"], 16))
            b.setFixedWidth((81, 81, 110)[i])
            b.setFixedHeight(t.control_height - 5)
            font(b, 13 if t.studio else 14)
        for i, b in enumerate(self.accent_buttons.buttons()):
            b.theme = t
            b.color = wells[i]
            b.setChecked(self.accent_index == i)
            b.update()
        self.motion_row.setFixedHeight(t.choose(84, 84, 70))
        self.outer.setContentsMargins(
            30 if t.studio else 38, 6, 30 if t.studio else 38, 22
        )
        self.tip.clear()
        self.first_rule.setVisible(not t.glass)
        pad = 20 if t.glass else 0
        self.fields.setContentsMargins(pad, 0, pad, 0)
        self.footerline.setContentsMargins(0, 20 if t.glass else 18, 0, 0)

    def system_changed(self, *_):
        if self.mode == "system":
            self.retheme()

    def sync_header(self):
        configure_caption(self, self.theme)
        if any(b.minimumHeight() != self.theme.nav_height for b in self.nav_buttons):
            self.sync_navigation()

    def showEvent(self, e):
        super().showEvent(e)
        C.QTimer.singleShot(0, self.sync_header)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "theme"):
            C.QTimer.singleShot(0, self.sync_header)

    def sync_navigation(self):
        t = self.theme
        for i, b in enumerate(self.nav_buttons):
            on = i == self.page
            b.setFixedHeight(t.nav_height)
            b.setChecked(on)
            b.setIcon(icon(self.spec[i][0], t["navink"] if on else t["navtext"], 19))
            font(b, 14 if t.studio else 15, 500 if on else 400)

    def go(self, i):
        if i == Page.EXPORT:
            self.export()
            return
        if i == Page.SHORTCUTS:
            self.info(True)
            return
        self.page = Page(i)
        self.pages.setCurrentWidget(
            self.prefs if self.page == Page.APPEARANCE else self.listing
        )
        self.sync_navigation()
        if self.page != Page.APPEARANCE:
            self.file_title.setText(self.spec[i][1])
            self.search.clear()
            self.populate()

    def info(self, keys):
        W.QMessageBox.information(
            self,
            "快捷键" if keys else "SindreQtStyle",
            "搜索文件    Ctrl+F\n导出设置    Ctrl+E\n外观设置    Ctrl+,"
            if keys
            else "SindreQtStyle · 通用主题样板\n\n更改仅在本次预览中生效。\n文件名和数据均为示例，不会访问磁盘。",
        )

    def find(self):
        if self.page == Page.APPEARANCE:
            self.go(Page.FILES)
        self.search.setFocus()

    def library(self):
        self.listing = W.QWidget()
        self.pages.addWidget(self.listing)
        layout = box(self.listing, (36, 6, 36, 22))
        heading = line(gap=12)
        self.file_title = text("全部文件", 26, 700)
        heading.addWidget(self.file_title)
        heading.addStretch(1)
        self.transfer = button(" 导出", False, 92)
        self.create = button(" 新建文件夹", True, 128)
        self.transfer.clicked.connect(self.export)
        self.create.clicked.connect(self.new_folder)
        heading.addWidget(self.transfer)
        heading.addWidget(self.create)
        layout.addLayout(heading)
        layout.addSpacing(24)
        filters = line(gap=12)
        self.search = W.QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("搜索文件或文件夹")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(285)
        self.lens = self.search.addAction(
            G.QIcon(), W.QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.textChanged.connect(self.populate)
        filters.addWidget(self.search)
        filters.addStretch()
        self.file_type = W.QComboBox()
        self.file_type.setAccessibleName("筛选类型")
        self.file_type.addItems(["全部类型", *dict.fromkeys(FILE_TYPES.values())])
        self.file_type.setFixedWidth(136)
        self.file_type.currentIndexChanged.connect(self.populate)
        filters.addWidget(self.file_type)
        self.sort = tool(" 修改时间", "切换时间排序")
        self.sort.setCheckable(True)
        self.sort.clicked.connect(self.populate)
        filters.addWidget(self.sort)
        layout.addLayout(filters)
        layout.addSpacing(17)
        self.table = w = W.QTableWidget(0, 5)
        w.setObjectName("files")
        w.setAccessibleName("示例文件列表")
        w.setHorizontalHeaderLabels(["名称", "类型", "大小", "修改时间", ""])
        w.setShowGrid(False)
        w.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        w.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
        w.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        w.setFrameShape(W.QFrame.Shape.NoFrame)
        w.verticalHeader().hide()
        w.setIconSize(C.QSize(29, 29))
        head = w.horizontalHeader()
        head.setSectionResizeMode(0, W.QHeaderView.ResizeMode.Stretch)
        head.setDefaultAlignment(A.AlignLeft | A.AlignVCenter)
        head.setHighlightSections(False)
        head.setMinimumSectionSize(36)
        for i, width in [(1, 115), (2, 110), (3, 170), (4, 55)]:
            w.setColumnWidth(i, width)
        w.cellDoubleClicked.connect(lambda r, c: self.details(r))
        w.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        w.customContextMenuRequested.connect(
            lambda pos: self.show_file_menu(
                w.rowAt(pos.y()), w.viewport().mapToGlobal(pos)
            )
        )
        layout.addWidget(w, 1)
        bottom = line(None, (0, 11, 0, 0))
        self.count = text("", 13, 400, "muted")
        bottom.addWidget(self.count)
        bottom.addStretch()
        self.hint = text("仅用于预览", 13, 400, "muted")
        bottom.addWidget(self.hint)
        layout.addWidget(rule())
        layout.addLayout(bottom)
        self.files = [
            FileEntry("项目资料", "DIR", "—", "今天  14:32", favorite=True),
            FileEntry("设计资源", "DIR", "—", "今天  11:08"),
            FileEntry(
                "产品使用指南.pdf", "PDF", "4.8 MB", "昨天  17:24", favorite=True
            ),
            FileEntry("季度工作计划.docx", "DOC", "862 KB", "昨天  16:40"),
            FileEntry("项目进度跟踪.xlsx", "XLS", "236 KB", "12 月 18 日  15:20"),
            FileEntry(
                "界面预览.png", "PNG", "2.6 MB", "12 月 16 日  10:12", favorite=True
            ),
            FileEntry("协作规范.pdf", "PDF", "1.5 MB", "12 月 12 日  09:18"),
            FileEntry("归档素材.zip", "ZIP", "28.4 MB", "12 月 10 日  19:35"),
            FileEntry("版本记录.txt", "TXT", "16 KB", "12 月 6 日  16:11"),
            FileEntry("反馈清单.csv", "CSV", "86 KB", "12 月 3 日  12:22"),
            FileEntry(
                "草稿备份.zip", "ZIP", "1.2 MB", "12 月 2 日  10:15", deleted=True
            ),
        ]
        self.visible_files = []

    def filtered_files(self):
        rows = [
            entry
            for entry in self.files
            if entry.deleted == (self.page == Page.TRASH)
            and (self.page != Page.FAVORITES or entry.favorite)
        ]
        if self.page == Page.RECENT:
            rows = rows[:5]
        query = self.search.text().strip().casefold()
        category = (
            self.file_type.currentText() if self.file_type.currentIndex() else None
        )
        rows = [
            entry
            for entry in rows
            if (category is None or entry.category == category)
            and query in entry.name.casefold()
        ]
        if self.sort.isChecked():
            rows.reverse()
        return rows

    def populate(self, *_):
        if not hasattr(self, "theme"):
            return

        t = self.theme
        w = self.table
        self.transfer.setIcon(icon("export", t["text"], 17))
        self.create.setIcon(icon("plus", t["accent_text"], 18))
        self.lens.setIcon(icon("search", t["muted"], 18))
        self.sort.setIcon(icon("sort", t["muted"], 17))
        self.sort.setText(" 时间正序" if self.sort.isChecked() else " 修改时间")
        rows = self.filtered_files()
        self.visible_files = rows
        w.setRowCount(0)
        w.setRowCount(len(rows))
        factor = self.slider.value() / 100
        h = round([57, 43, 66][self.density.currentIndex()] * factor)
        w.verticalHeader().setDefaultSectionSize(max(37, h))
        w.horizontalHeader().setFixedHeight(t.choose(38, 40, 32))
        font(w.horizontalHeader(), 13, 500)
        side = max(22, round(29 * factor))
        w.setIconSize(C.QSize(side, side))
        for i, entry in enumerate(rows):
            for j, val in enumerate(
                ["  " + entry.name, entry.category, entry.size, entry.modified, ""]
            ):
                item = W.QTableWidgetItem(val)
                if j == 0:
                    item.setIcon(file_icon(entry.extension, t))
                f = G.QFont(self.font())
                f.setPixelSize(round((15 if j == 0 else 14) * factor))
                if j == 2 and "Segoe UI" in font_families():
                    f.setFamily("Segoe UI")
                item.setFont(f)
                if j:
                    item.setForeground(Q(t["muted"]))
                w.setItem(i, j, item)
            dots = tool("", "更多操作 · " + entry.name)
            dots.setIcon(icon("more", t["muted"], 20))
            dots.setObjectName("quiet")
            dots.setFixedSize(34, 30)
            dots.clicked.connect(
                lambda checked=False, k=i, b=dots: self.show_file_menu(
                    k, b.mapToGlobal(C.QPoint(29, 28))
                )
            )
            cell = W.QWidget()
            lo = box(cell)
            lo.addWidget(dots, 0, A.AlignCenter)
            w.setCellWidget(i, 4, cell)
        self.count.setText(f"共 {len(rows)} 项")

    def new_folder(self):
        name, ok = W.QInputDialog.getText(self, "新建文件夹", "文件夹名称")
        if ok and name.strip():
            self.files.insert(0, FileEntry(name.strip(), "DIR", "—", "刚刚"))
            self.file_type.setCurrentIndex(0)
            self.sort.setChecked(False)
            self.go(Page.FILES)

    def details(self, r):
        if 0 <= r < len(self.visible_files):
            entry = self.visible_files[r]
            W.QMessageBox.information(
                self,
                "详细信息",
                f"{entry.name}\n\n大小    {entry.size}\n修改时间    {entry.modified}\n"
                + ("已收藏" if entry.favorite else "未收藏"),
            )

    def show_file_menu(self, r, pos):
        if not 0 <= r < len(self.visible_files):
            return
        self.table.selectRow(r)
        entry = self.visible_files[r]
        m = W.QMenu(self)
        self.popup = m

        def toggle_favorite():
            entry.favorite = not entry.favorite
            self.populate()

        def toggle_deleted():
            entry.deleted = not entry.deleted
            self.populate()

        def rename():
            name, ok = W.QInputDialog.getText(self, "重命名", "名称", text=entry.name)
            if ok and name.strip():
                entry.name = name.strip()
                self.populate()

        def add(sym, name, fn):
            act = m.addAction(icon(sym, self.theme["icon"], 16), name)
            act.triggered.connect(lambda checked=False: fn())

        add("info", "详细信息", lambda: self.details(r))
        add("star", "取消收藏" if entry.favorite else "添加到收藏", toggle_favorite)
        add("pencil", "重命名…", rename)
        add("export", "导出…", self.export)
        m.addSeparator()
        add(
            "reset" if entry.deleted else "trash",
            "还原" if entry.deleted else "移到回收站",
            toggle_deleted,
        )
        m.setMinimumWidth(176)
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        m.popup(pos - C.QPoint(m.sizeHint().width(), 0))

    def export(self):
        d = Export(self)
        self.export_dialog = d
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        d.open()
        C.QTimer.singleShot(0, d.sync)
        d.accepted.connect(lambda: self.hint.setText("已确认示例设置，没有写入磁盘"))


class Export(W.QDialog):
    """预览表单、键盘默认按钮和校验逻辑，不写入文件。"""

    def __init__(self, host):
        super().__init__(host)
        self.theme = t = host.theme
        self.setWindowTitle("导出设置")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setStyleSheet(stylesheet(t))
        self.resize(530, 492)
        content = panel("dialog")
        box(self).addWidget(content)
        layout = box(content, (28, 16, 28, 24), 0)
        title = line(gap=13)
        tile = panel("note")
        tile.setFixedSize(46, 46)
        ico = W.QLabel()
        ico.setPixmap(
            icon_pixmap(icon("export", t["navink"], 24), C.QSize(24, 24), self.devicePixelRatioF())
        )
        box(tile).addWidget(ico, 0, A.AlignCenter)
        title.addWidget(tile)
        labels = box(gap=2)
        labels.addWidget(text("导出文件清单", 20, 700))
        labels.addWidget(text("选择清单格式和需要包含的信息。", 13, 400, "muted"))
        title.addLayout(labels)
        title.addStretch()
        layout.addLayout(title)
        layout.addSpacing(21)
        layout.addWidget(rule())
        layout.addSpacing(15)
        self.filename = W.QLineEdit("工作空间文件清单")
        self.ext = W.QComboBox()
        self.ext.addItems(
            ["Excel 工作簿 (.xlsx)", "CSV 表格 (.csv)", "PDF 文档 (.pdf)"]
        )
        for name, control in [("文件名称", self.filename), ("导出格式", self.ext)]:
            row = line()
            lab = text(name, 14, 500)
            lab.setFixedWidth(100)
            lab.setBuddy(control)
            row.addWidget(lab)
            row.addWidget(control, 1)
            layout.addLayout(row)
            layout.addSpacing(15)
        scope = line()
        title = text("导出范围", 14, 500)
        title.setFixedWidth(100)
        scope.addWidget(title)
        all_ = W.QRadioButton("所有文件")
        selected = W.QRadioButton("仅当前列表")
        selected.setChecked(True)
        scope.addWidget(all_)
        scope.addSpacing(27)
        scope.addWidget(selected)
        scope.addStretch()
        layout.addLayout(scope)
        layout.addSpacing(20)
        layout.addWidget(rule())
        layout.addSpacing(17)
        opts = box(gap=12)
        a = W.QCheckBox("包含文件大小与修改时间")
        a.setChecked(True)
        b = W.QCheckBox("包含隐藏文件")
        opts.addWidget(a)
        opts.addWidget(b)
        layout.addLayout(opts)
        layout.addStretch(1)
        layout.addSpacing(18)
        actions = line(gap=10)
        actions.addWidget(text("预览模式，不写入磁盘", 12, 400, "muted"))
        actions.addStretch()
        cancel = button("取消", False, 83)
        cancel.clicked.connect(self.reject)
        submit = button("确认导出", True, 102)
        submit.clicked.connect(self.accept)
        submit.setDefault(True)
        self.filename.textChanged.connect(lambda v: submit.setEnabled(bool(v.strip())))
        actions.addWidget(cancel)
        actions.addWidget(submit)
        layout.addLayout(actions)

    def sync(self):
        configure_caption(self, self.theme)
        self.filename.setFocus()
        self.filename.deselect()
        self.filename.setCursorPosition(len(self.filename.text()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--theme", choices=NAMES, default="modern")
    p.add_argument("--mode", choices=["dark", "light"], default="light")
    p.add_argument(
        "--page", choices=["appearance", "files", "export"], default="appearance"
    )
    args = p.parse_args()
    C.QLocale.setDefault(C.QLocale("zh_CN"))
    app = W.QApplication([])
    init(app)
    apply(args.theme, args.mode)
    w = ShowcaseWindow(args.theme, args.mode)
    w.show()
    if args.page != "appearance":
        w.go(Page.FILES)
    if args.page == "export":
        w.export()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
