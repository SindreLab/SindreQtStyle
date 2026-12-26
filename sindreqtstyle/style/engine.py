"""只根据模板实际用到的参数缓存 QSS，避免无界的主题组合缓存。"""

from functools import lru_cache
from pathlib import Path
from string import Template
from weakref import WeakKeyDictionary

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QListView, QTreeView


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


# QStyledItemDelegate 的 sizeHint 采用当前 Style，但 QListView 的初始行位置可能仍缓存
# polish 前的裸字体高度。沿用 Qt 原生合并布局请求，而不是改写 delegate/model 或添加全局定时器。


class ItemLayoutRefresh(QObject):
    """在视图显示、主题或字体改变时使原生行矩形与绘制尺寸同步。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.active = False
        self.view_modes = WeakKeyDictionary()

    def install(self):
        if not self.active:
            self.active = True
            self.app.installEventFilter(self)

    def restore(self):
        if self.active:
            self.active = False
            self.app.removeEventFilter(self)
            self.view_modes.clear()
            for widget in self.app.allWidgets():
                if isinstance(widget, (QListView, QTreeView)):
                    widget.scheduleDelayedItemsLayout()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            if isinstance(obj, (QListView, QTreeView)):
                if isinstance(obj, QListView):
                    self.view_modes[obj] = obj.viewMode()
                obj.scheduleDelayedItemsLayout()
        elif kind in (QEvent.Type.AcceptDropsChange, QEvent.Type.Timer):
            # Qt 的 ViewMode 不是带 notify 的属性。setViewMode 已会请求原生延迟布局；
            # 在此处理其已有事件，避免自己轮询，也不逐帧复查每个视图。
            if isinstance(obj, QListView):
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
