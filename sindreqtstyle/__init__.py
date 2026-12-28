"""给现有 PySide6 或 PyQt5 的 QApplication 安装可还原的原生 Widgets 主题。"""

from .theme.manager import (
    add_theme,
    get_color,
    get_theme,
    get_themes,
    get_titlebar,
    set_animation,
    set_theme,
    set_titlebar,
)

__all__ = [
    "set_theme", "get_theme", "get_themes", "add_theme", "set_titlebar", "get_titlebar",
    "set_animation", "get_icon", "get_color", "show_gallery", "show_theme_editor",
]


def get_icon(name, *, color=None, size=None):
    """按名称取得可随主题着色的原生 QIcon。"""
    from .icons import get_icon as render_icon
    return render_icon(name, color=color, size=size)


def show_gallery():
    """打开原生 Qt 控件验收工作台；有应用时复用其事件循环。"""
    from .widgets.gallery import show_gallery as run_gallery
    return run_gallery()


def show_theme_editor():
    """打开可实时更新全局主题参数的编辑器。"""
    from .widgets.gallery import show_theme_editor as run_editor
    return run_editor()
