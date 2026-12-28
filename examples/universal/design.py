"""用内置主题构建示例窗口。额外的材质、图标及布局规则仅限本例。"""

import sindreqtstyle as ss
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle.theme.tokens import builtins

NAMES = ("modern", "premium", "studio")


def preset(name):
    """从安装包只读取得配色和默认选项，不在示例里另存基础预设。"""
    return builtins()[name]


# 示例专用色成对存放，顺序为浅色、深色。基础色仍由主题引擎解析。
PANEL_COLORS = {
    "modern": {
        "rail": ("#F2F6FD", "#131822"),
        "rail2": ("#F2F6FD", "#131822"),
        "panel": ("#FFFFFF", "#181C25"),
        "edge": ("#DCE4F1", "#333E50"),
        "line": ("#E8EDF5", "#2C3545"),
        "navtext": ("#465975", "#B3C0D6"),
        "navsel": ("#DFEAFF", "#22395D"),
        "navink": ("#1456D5", "#ADCBFF"),
        "subhead": ("#566A87", "#A1B2CD"),
        "faint": ("#F2F5FA", "#202733"),
    },
    "premium": {
        "rail": ("#E6F0FF", "#182540"),
        "rail2": ("#D0E0FC", "#233659"),
        "panel": ("#F7FAFF", "#161F33"),
        "edge": ("#C8D9F0", "#364866"),
        "line": ("#DCE5F4", "#2B3B57"),
        "navtext": ("#3E5578", "#C0CEE8"),
        "navsel": ("#F6FAFF", "#344F7D"),
        "navink": ("#144BCF", "#D4E6FF"),
        "subhead": ("#506786", "#B0C1DF"),
        "faint": ("#E9F0FB", "#222E48"),
    },
    "studio": {
        "rail": ("#E8EFF4", "#10161D"),
        "rail2": ("#E8EFF4", "#10161D"),
        "panel": ("#F9FBFD", "#151B23"),
        "edge": ("#C9D5DF", "#2B3845"),
        "line": ("#DCE4EB", "#293542"),
        "navtext": ("#475C6D", "#B3C2D1"),
        "navsel": ("#CFE8EF", "#193B4B"),
        "navink": ("#045E74", "#84E0FC"),
        "subhead": ("#506579", "#99AEC1"),
        "faint": ("#E8EFF4", "#202A35"),
    },
}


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
    """为当前示例窗口补充材质和布局参数，不改写应用的主题配置。"""

    def __init__(self, name, mode):
        self.name = name
        self.dark = mode == "dark"
        self.mode = mode
        self.glass = name == "premium"
        self.studio = name == "studio"
        self.index = NAMES.index(name)
        config = preset(name)
        self.colors = {role: ss.get_color(role) for role in config[mode]}
        for role, (light, dark) in PANEL_COLORS[name].items():
            self.colors[role] = dark if self.dark else light
        colors = self.colors
        if colors["accent"] != config[mode]["accent"]:
            colors["navink"] = colors["accent"]
            colors["navsel"] = mix(colors["rail"], colors["accent"], 0.15)
        self.radius = self.choose(8, 10, 4)
        self.nav_height = self.choose(44, 46, 36)
        density = config["defaults"]["density"]
        self.control_height = config["metrics"][density]["height"]
        self.sidebar_width = self.choose(222, 222, 200)
        colors["primary"] = (
            gradient(
                mix(colors["accent"], "#FFFFFF", 0.075),
                mix(colors["accent"], "#000000", 0.065),
            )
            if self.glass
            else colors["accent"]
        )
        colors["raised"] = (
            gradient(
                mix(colors["button"], "#FFFFFF", 0.06 if self.dark else 0.75),
                mix(colors["button"], colors["border"], 0.24),
            )
            if self.glass
            else colors["button"]
        )
        colors["edge2"] = mix(
            colors["border"], colors["text"], 0.08 if self.glass else 0.01
        )
        colors["highlight"] = mix(colors["panel"], "#FFFFFF", 0.085 if self.dark else 1)
        colors["option"] = (
            colors["surface"]
            if not self.dark
            else mix(colors["button"], "#FFFFFF", 0.055)
        )
        colors["focusInk"] = mix(colors["text"], colors["accent"], 0.2)
        colors["icon"] = mix(colors["muted"], colors["text"], 0.25)
        colors["tag"] = mix(
            colors["accent"], colors["panel"], 0.90 if not self.dark else 0.82
        )
        colors["dialog"] = mix(colors["panel"], colors["surface"], 0.58)

    def choose(self, modern, premium, studio):
        return (modern, premium, studio)[self.index]

    def __getitem__(self, key):
        return self.colors[key]


def stylesheet(t):
    """示例外壳的样式限制在样板窗口内。原生图标及控件行为来自已有主题。"""
    a = dict(
        t.colors,
        r=t.radius,
        small=t.radius - 2,
        pad=t.choose(14, 16, 10),
        mark=2 if t.studio else 0,
        stroke=t["highlight"] if t.glass else "transparent",
    )
    rules = """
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

    if t.glass:
        fill = "#202C43" if t.dark else "#FEFFFF"
        rules += (
            f"QFrame#surface {{background:{fill};border-radius:16px;"
            f"border:1px solid {t['line']};border-top-color:{t['highlight']};}}"
            " QFrame#footer {border:0;}"
        )
    return rules
