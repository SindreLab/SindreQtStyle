"""只根据模板实际用到的参数缓存 QSS，避免无界的主题组合缓存。"""

from functools import lru_cache
from pathlib import Path
from string import Template
from weakref import WeakKeyDictionary, WeakSet

from sindreqtstyle._qt import (
    QApplication,
    QEvent,
    QListView,
    QObject,
    QPainter,
    QPalette,
    QProgressBar,
    QRect,
    QRegion,
    QStyle,
    QStyleOptionProgressBar,
    Qt,
    QTreeView,
    can_call_protected,
)

# PyQt5 未公开 AcceptDropsChange 枚举，仍可通过视图原有的布局计时器更新。
_VIEW_MODE_EVENTS = {QEvent.Type.Timer}
if hasattr(QEvent.Type, "AcceptDropsChange"):
    _VIEW_MODE_EVENTS.add(QEvent.Type.AcceptDropsChange)


@lru_cache(maxsize=1)
def source():
    """按文件名排序拼接 QSS；模板缺失时明确报错，而不是默默回退。"""
    files = sorted(Path(__file__).with_name("templates").glob("*.qss"))
    if not files:
        raise RuntimeError("missing packaged QSS templates")
    template = Template("\n".join(f.read_text("utf-8") for f in files))
    if not template.is_valid():
        raise ValueError("invalid packaged QSS template")
    return template, sorted(template.get_identifiers())


@lru_cache(maxsize=32)
def render(items):
    return source()[0].substitute(dict(items))


def style_sheet(tokens):
    """渲染 QSS；校验所有必需参数后再触碰现有 QApplication。"""
    return render(tuple((k, str(tokens[k])) for k in source()[1]))


# 仅记录已安装主题、且宿主没有全局进度条专用 QSS 的应用；不延长业务对象的生命周期。
LABEL_APPS = WeakSet()


def native_progress_label(bar):
    """只增强普通原生进度条；隐藏文字、不定长、自绘或局部 QSS 均使用宿主画法。"""
    if (type(bar) is not QProgressBar or not can_call_protected(bar)
            or not bar.isTextVisible() or not bar.text()
            or bar.maximum() <= bar.minimum() or bar.testAttribute(Qt.WA_SetStyle)
            or QApplication.instance() not in LABEL_APPS):
        return False
    widget = bar
    while widget is not None:
        if widget.styleSheet():
            return False
        widget = widget.parentWidget()
    return True


def draw_progress(painter, bar, option):
    """Qt 绘制真实轨道与填充；同一行标签按可见填充边界分色，窄竖条按阅读方向旋转。

    不改 value、format、辅助功能或控件本身。来自动画的 option 包含插值后的显示进度，
    其余属性仍是业务原值；不另算一份动效，也不读屏采样。
    """
    style = bar.style()
    background = QStyleOptionProgressBar(option)
    background.textVisible, background.text = False, ""
    style.drawControl(QStyle.ControlElement.CE_ProgressBar, background, painter, bar)
    body = style.subElementRect(QStyle.SubElement.SE_ProgressBarContents, option, bar)
    vertical = bar.orientation() == Qt.Orientation.Vertical
    length = body.height() if vertical else body.width()
    fraction = (option.progress - option.minimum) / (option.maximum - option.minimum)
    filled = int(length * min(1., max(0., fraction)))
    reverse = option.invertedAppearance ^ (vertical or option.direction == Qt.LayoutDirection.RightToLeft)
    if vertical:
        y = body.bottom() - filled + 1 if reverse else body.y()
        region = QRegion(body.x(), y, body.width(), filled)
    else:
        x = body.right() - filled + 1 if reverse else body.x()
        region = QRegion(x, body.y(), filled, body.height())
    rect = option.rect
    zones = ((QRegion(rect).subtracted(region), QPalette.ColorRole.Text),
             (region, QPalette.ColorRole.HighlightedText))
    for clip, role in zones:
        if clip.isEmpty():
            continue
        painter.save()
        try:
            painter.setClipRegion(clip, Qt.ClipOperation.IntersectClip)
            text_box = rect
            if vertical:
                painter.translate(rect.x() + rect.width()/2, rect.y() + rect.height()/2)
                painter.rotate(-90 if option.bottomToTop else 90)
                text_box = QRect(-(rect.height() // 2), -(rect.width() // 2), rect.height(), rect.width())
            flags = int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine)
            style.drawItemText(painter, text_box, flags, option.palette,
                               bool(option.state & QStyle.StateFlag.State_Enabled), option.text, role)
        finally:
            painter.restore()


# QStyledItemDelegate 的 sizeHint 采用当前 Style，但 QListView 的初始行位置可能仍缓存
# polish 前的裸字体高度。沿用 Qt 原生合并布局请求，而不是改写 delegate/model 或添加全局定时器。


class ItemLayoutRefresh(QObject):
    """主题期间同步原生视图行几何，并补齐原生进度文字；不轮询或替换控件。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.active = False
        self.view_modes = WeakKeyDictionary()

    def install(self):
        if not self.active:
            self.active = True
            # 业务自带全局进度条选择器时，保留其完整绘制（包括文本布局）。
            if "qprogressbar" not in self.app.styleSheet().casefold():
                LABEL_APPS.add(self.app)
            self.app.installEventFilter(self)

    def restore(self):
        if self.active:
            self.active = False
            self.app.removeEventFilter(self)
            self.view_modes.clear()
            LABEL_APPS.discard(self.app)
            for widget in self.app.allWidgets():
                if isinstance(widget, (QListView, QTreeView)) and can_call_protected(widget):
                    widget.scheduleDelayedItemsLayout()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Paint and type(obj) is QProgressBar:
            if native_progress_label(obj):
                option = QStyleOptionProgressBar()
                obj.initStyleOption(option)
                painter = QPainter(obj)
                try:
                    draw_progress(painter, obj, option)
                finally:
                    painter.end()
                return True
        elif kind in (QEvent.Type.Show, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            if isinstance(obj, (QListView, QTreeView)) and can_call_protected(obj):
                if isinstance(obj, QListView):
                    self.view_modes[obj] = obj.viewMode()
                obj.scheduleDelayedItemsLayout()
        elif kind in _VIEW_MODE_EVENTS:
            # Qt 的 ViewMode 不是带 notify 的属性。setViewMode 已会请求原生延迟布局；
            # 在此处理其已有事件，避免自己轮询，也不逐帧复查每个视图。
            if isinstance(obj, QListView) and can_call_protected(obj):
                old = self.view_modes.get(obj)
                mode = obj.viewMode()
                self.view_modes[obj] = mode
                if old is not None and old != mode:
                    # QSS 的属性匹配缓存需更新，否则小图标网格仍会采用列表模式行距。
                    style = obj.style()
                    style.unpolish(obj)
                    style.polish(obj)
                    obj.scheduleDelayedItemsLayout()
        return False
