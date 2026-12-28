"""用内置主题构建示例窗口。额外的材质、图标及布局规则仅限本例。"""

import sindreqtstyle as ss
from PySide6 import QtGui as G
from sindreqtstyle.theme.tokens import builtins

NAMES = ("modern", "premium", "studio")


# 只读取当前安装包的内置预设，避免与主题引擎维护两份基础颜色。
def preset(name):
    return builtins()[name]


# 以下附加色只用于示例内部的导航、分割线和状态标签。
EXTRA = [
    "rail",
    "rail2",
    "panel",
    "edge",
    "line",
    "navtext",
    "navsel",
    "navink",
    "subhead",
    "faint",
    "ok",
    "warning",
]
DETAILS = {
    "modern": (
        "F2F6FD F2F6FD FFFFFF DCE4F1 E8EDF5 465975 DFEAFF 1456D5 566A87 F2F5FA 087857 995104",
        "131822 131822 181C25 333E50 2C3545 B3C0D6 22395D ADCBFF A1B2CD 202733 6DD8AE EFC27B",
    ),
    "premium": (
        "E6F0FF D0E0FC F7FAFF C8D9F0 DCE5F4 3E5578 F6FAFF 144BCF 506786 E9F0FB 057756 935212",
        "182540 233659 161F33 364866 2B3B57 C0CEE8 344F7D D4E6FF B0C1DF 222E48 78DFC3 F3CA8B",
    ),
    "studio": (
        "E8EFF4 E8EFF4 F9FBFD C9D5DF DCE4EB 475C6D CFE8EF 045E74 506579 E8EFF4 006948 8E5200",
        "10161D 10161D 151B23 2B3845 293542 B3C2D1 193B4B 84E0FC 99AEC1 202A35 6ED9B0 F4C276",
    ),
}


def palette(names, values):
    return dict(zip(names, ("#" + v for v in values.split()), strict=True))


def apply(name="modern", mode="light", *, accent=None, density=None, animate=True):
    """只应用可复用的预设，业务窗口和控件保持原样。"""
    if name == "native":
        ss.set_theme("native")
        return
    ss.set_theme(
        name,
        mode=mode,
        accent=accent,
        density=density,
        animation=None if animate else "none",
    )


def mix(a, b, t):
    c, d = G.QColor(a), G.QColor(b)
    return G.QColor(
        *(round(x + (y - x) * t) for x, y in zip(c.getRgb()[:3], d.getRgb()[:3]))
    ).name()


def gradient(a, b):
    return f"qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {a},stop:1 {b})"


class Theme:
    def __init__(self, name, mode):
        self.name = name
        self.dark = mode == "dark"
        self.mode = mode
        self.glass = name == "premium"
        self.studio = name == "studio"
        self.i = NAMES.index(name)
        self.c = {k: ss.get_color(k) for k in preset(name)[mode]}
        self.c.update(palette(EXTRA, DETAILS[name][int(self.dark)]))
        a = self.c
        if a["accent"] != preset(name)[mode]["accent"]:
            a["navink"] = a["accent"]
            a["navsel"] = mix(a["rail"], a["accent"], 0.15)
        self.r = self.choose(8, 10, 4)
        self.rh = self.choose(44, 46, 36)
        self.hr = self.choose(36, 38, 30)
        self.side = self.choose(222, 222, 200)
        a["primary"] = (
            gradient(
                mix(a["accent"], "#FFFFFF", 0.075), mix(a["accent"], "#000000", 0.065)
            )
            if self.glass
            else a["accent"]
        )
        a["raised"] = (
            gradient(
                mix(a["button"], "#FFFFFF", 0.06 if self.dark else 0.75),
                mix(a["button"], a["border"], 0.24),
            )
            if self.glass
            else a["button"]
        )
        a["edge2"] = mix(a["border"], a["text"], 0.08 if self.glass else 0.01)
        a["highlight"] = mix(a["panel"], "#FFFFFF", 0.085 if self.dark else 1)
        a["option"] = (
            a["surface"] if not self.dark else mix(a["button"], "#FFFFFF", 0.055)
        )
        a["focusInk"] = mix(a["text"], a["accent"], 0.2)
        a["icon"] = mix(a["muted"], a["text"], 0.25)
        a["tag"] = mix(a["accent"], a["panel"], 0.90 if not self.dark else 0.82)
        a["dialog"] = mix(a["panel"], a["surface"], 0.58)

    def choose(self, *values):
        return values[self.i]

    def __getitem__(self, key):
        return self.c[key]


def stylesheet(t):
    """示例外壳的样式限制在样板窗口内。原生图标及控件行为来自已有主题。"""
    a = dict(
        t.c,
        r=t.r,
        small=t.r - 2,
        pad=t.choose(14, 16, 10),
        mark=2 if t.studio else 0,
        stroke=t["highlight"] if t.glass else "transparent",
    )
    return """
    QLabel#muted {{color:{muted};}}
    QLabel#dim {{color:{subhead};}}
    QLabel#ink {{color:{text};}}
    QLabel#blue {{color:{navink};}}
    QFrame#rule {{background:{line};border:0;}}
    QFrame#edge {{background:{edge};border:0;}}
    QFrame#body {{background:{panel};border:none;}}
    QFrame#footer {{background:transparent;border:0;border-top:1px solid {line};}}
    QFrame#dialog {{background:{dialog};border:none;}}
    QPushButton {{background:{raised};border:1px solid {border};border-bottom-color:{edge2};
        border-radius:{r}px;padding-left:{pad}px;padding-right:{pad}px;}}
    QPushButton:hover:enabled {{background:{hover};border-color:{muted};}}
    QPushButton:pressed:enabled {{background:{pressed};border-color:{border};}}
    QPushButton:default, QPushButton[sindreRole="primary"] {{background:{primary};border-color:{accent};color:{accent_text};}}
    QPushButton:default:hover:enabled,QPushButton[sindreRole="primary"]:hover:enabled {{background:{focus};border-color:{focusInk};}}
    QPushButton:default:pressed:enabled,QPushButton[sindreRole="primary"]:pressed:enabled {{background:{navink};}}
    QPushButton:focus, QPushButton:default:focus, QPushButton[sindreRole="primary"]:focus {{border:1px solid {focusInk};}}
    QPushButton:disabled {{background:{disabled};color:{disabled_text};border-color:{line};}}
    QLineEdit,QComboBox,QAbstractSpinBox {{background:{field};border:1px solid {border};border-bottom-color:{edge2};border-radius:{r}px;}}
    QLineEdit:hover,QComboBox:hover,QAbstractSpinBox:hover {{border-color:{muted};}}
    QLineEdit:focus,QComboBox:focus,QAbstractSpinBox:focus,QComboBox:on {{border-color:{focus};}}
    QLineEdit:disabled,QComboBox:disabled {{background:{disabled};color:{disabled_text};}}
    QAbstractSpinBox QLineEdit {{background:transparent;border:0;}}
    QLineEdit#search {{padding-left:9px;background:{surface};border-color:{edge};}}
    QLineEdit#search:focus {{border-color:{accent};}}
    QFrame#seg {{background:{faint};border-radius:{r}px;border:1px solid {line};}}
    QToolButton {{border-radius:{small}px;}}
    QToolButton#segbtn {{background:transparent;color:{muted};border:1px solid transparent;border-radius:{small}px;padding:0 0 0 11px;}}
    QToolButton#segbtn:hover {{background:{hover};color:{text};}}
    QToolButton#segbtn:checked {{background:{option};color:{navink};border-color:{border};}}
    QToolButton#segbtn:focus {{border-color:{focus};}}
    QToolButton#quiet {{background:transparent;color:{muted};border:1px solid transparent;padding:4px 7px;}}
    QToolButton#quiet:hover {{background:{hover};color:{text};}}
    QToolButton#quiet:pressed {{background:{pressed};}}
    QToolButton#quiet:focus {{border-color:{focus};}}
    QPushButton#nav {{background:transparent;border:1px solid transparent;color:{navtext};text-align:left;padding-left:11px;border-radius:{r}px;min-height:0;}}
    QPushButton#nav:hover:!checked {{background:{hover};}}
    QPushButton#nav:checked {{background:{navsel};border-color:{stroke};border-left:{mark}px solid {accent};color:{navink};}}
    QPushButton#nav:focus {{border-color:{accent};}}
    QScrollBar:vertical {{width:10px;margin:0;}}
    QScrollBar::handle:vertical {{background:{edge2};border-radius:2px;min-height:30px;margin:0 2px;}}
    QScrollBar::handle:vertical:hover {{background:{muted};}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QSlider::groove:horizontal {{height:4px;background:{border};border-radius:2px;}}
    QSlider::sub-page:horizontal {{height:4px;background:{accent};border-radius:2px;}}
    QSlider::handle:horizontal {{background:{option};border:2px solid {accent};width:12px;margin:-6px 0;border-radius:8px;}}
    QSlider::handle:horizontal:pressed {{background:{accent};}}
    QSlider::handle:horizontal:focus {{border-color:{focusInk};}}
    QCheckBox::indicator {{border-radius:4px;}}
    QTableWidget#files {{background:transparent;border:0;outline:none;}}
    QTableWidget#files::item {{background:transparent;border:0;border-bottom:1px solid {line};padding:0 10px;}}
    QTableWidget#files::item:hover {{background:{hover};}}
    QTableWidget#files::item:selected {{background:{selected};color:{selected_text};}}
    QTableWidget#files::item:focus {{border-bottom:1px solid {focus};}}
    QHeaderView {{background:transparent;}}
    QHeaderView::section {{color:{muted};background:{faint};border:0;padding:0 12px;}}
    QHeaderView::section:hover {{background:{hover};}}
    QFrame#note {{background:{tag};border-radius:{r}px;}}
    QMenu {{color:{text};background:{dialog};border-radius:{r}px;border:1px solid {border};padding:5px;}}
    QMenu::item {{padding:8px 32px 8px 12px;border:0;border-radius:{small}px;}}
    QMenu::item:selected {{background:{selected};color:{selected_text};}}
    QMenu::separator {{height:1px;background:{line};margin:5px;}}
    """.format_map(a)
