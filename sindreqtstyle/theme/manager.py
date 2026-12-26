"""管理一个 QApplication 的主题事务、系统颜色监听和原生状态回退。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from ..style.engine import ItemLayoutRefresh, style_sheet
from .palette import make_palette
from .tokens import CUSTOM, choice, presets, resolve, validate


def current_app():
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError("Create a PySide6.QtWidgets.QApplication before using SindreQtStyle.")
    if QThread.currentThread() != app.thread():
        raise RuntimeError("Theme and window operations must run on the Qt GUI thread.")
    return app


class ThemeManager(QObject):
    """在 QApplication 生命周期内复用一套事件管理器；不替换业务控件或 QStyle。"""

    themeChanged = Signal()

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.saved = None
        self.request = {}
        self.config = {"theme": "native", "mode": "system", "titlebar": False}
        self.tokens = {}
        self.windows = None
        self.motion = None
        self.item_layout = ItemLayoutRefresh(app)
        self.applied_qss = None
        self.pending_mode_refresh = False
        self.restoring_transaction = False
        app.styleHints().colorSchemeChanged.connect(self.system_changed)

    def system_changed(self, *_):
        # 等平台处理完同一个事件的调色板更新；合并同步多次信号。
        if self.saved is not None and self.config.get("mode") == "system" and not self.pending_mode_refresh:
            self.pending_mode_refresh = True
            QTimer.singleShot(0, self, self.refresh_system)

    def refresh_system(self):
        self.pending_mode_refresh = False
        if self.saved is not None and self.config.get("mode") == "system":
            self.apply(**self.request)

    def system_mode(self):
        scheme = self.app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
        palette = self.app.palette() if self.saved is None else self.saved[0]
        return "dark" if palette.color(QPalette.ColorRole.Window).lightness() < 128 else "light"

    def window_manager(self):
        if self.windows is None:
            from ..window.manager import WindowManager
            self.windows = WindowManager(self.app)
        return self.windows

    def motion_manager(self):
        if self.motion is None:
            from ..animation import MotionManager
            self.motion = MotionManager(self.app)
        return self.motion

    def apply(self, theme, **options):
        if theme == "native":
            self.restore()
            return
        baseline = self.saved or (QPalette(self.app.palette()), QFont(self.app.font()), self.app.styleSheet())
        cfg, tokens = resolve(theme, system_mode=self.system_mode(), system_font=baseline[1].family(),
                              **options)
        if self.saved is not None and cfg == self.config and self.tokens == tokens:
            # 当前显示相同不等于下次切换意图相同，例如从显式密度恢复预设默认。
            next_request = {"theme": theme, **options}
            changed = self.request != next_request
            self.request = next_request
            if changed and not self.restoring_transaction:
                self.themeChanged.emit()
            return
        stylesheet = style_sheet(tokens)
        # 旧业务样式放在末尾，避免全局主题夺走应用的特定规则。
        if baseline[2]:
            stylesheet += "\n" + baseline[2]
        palette = make_palette(baseline[0], tokens)
        font = QFont(baseline[1])
        font.setFamily(cfg["font"])
        window_manager, motion = self.window_manager(), self.motion_manager()
        previous = dict(self.request)
        self.saved = baseline
        self.config, self.tokens, self.request = cfg, tokens, {"theme": theme, **options}
        try:
            self.item_layout.install()
            if self.app.font() != font:
                self.app.setFont(font)
            if self.app.palette() != palette:
                self.app.setPalette(palette)
            if self.applied_qss != stylesheet:
                self.app.setStyleSheet(stylesheet)
                self.applied_qss = stylesheet
            window_manager.configure(cfg["titlebar"], tokens)
            motion.configure(tokens)
        except Exception:
            # 观察者只看见此前最后一次成功设置；回滚中间态不是新的公开状态。
            was_restoring = self.restoring_transaction
            self.restoring_transaction = True
            try:
                self.restore()
                if previous:
                    self.apply(**previous)
            finally:
                self.restoring_transaction = was_restoring
            raise
        if not self.restoring_transaction:
            self.themeChanged.emit()

    def restore(self):
        if self.saved is None:
            return
        palette, font, stylesheet = self.saved
        self.saved, self.request, self.tokens = None, {}, {}
        self.config = {"theme": "native", "mode": "system", "titlebar": False}
        self.applied_qss = None
        self.motion.restore()
        self.windows.restore()
        self.app.setStyleSheet(stylesheet)
        self.app.setFont(font)
        self.app.setPalette(palette)
        self.item_layout.restore()
        if not self.restoring_transaction:
            self.themeChanged.emit()


def manager():
    """按 QApplication 隔离状态，无后台轮询或全局窗口对象列表。"""
    app = current_app()
    result = getattr(app, "_sindreQtStyleManager", None)
    if result is None or not isValid(result):
        result = ThemeManager(app)
        setattr(app, "_sindreQtStyleManager", result)
    return result


def current_tokens():
    """供包内图标与其他适配器读取，返回副本而不是可变的共享状态。"""
    return dict(manager().tokens)


def current_request():
    """取得上次成功提交的主题选项，不将预设默认值误当作显式覆盖。

    包内用于工作台复现和还原。返回独立字典，绝不读取未提交的表单。
    原生状态只返回恢复指令。
    """
    return dict(manager().request) or {"theme": "native"}


def set_theme(theme="modern", *, mode="system", density=None, radius=None, material=None,
              animation=None, accent=None, font=None, shadow=None, titlebar=True,
              backdrop="none"):
    """全局应用或切换主题；传 `native` 恢复首次接管前的应用设置。

    先创建 QApplication，再调用本函数；不改变窗口继承关系。
    mode 可选 light、dark、system；accent 为 #RRGGBB，font 为字体家族名。
    单独关闭自绘标题栏时传 titlebar=False。backdrop 仅显式请求系统级材质，默认不请求。
    """
    manager().apply(theme, mode=mode, density=density, radius=radius, material=material,
                    animation=animation, accent=accent, font=font, shadow=shadow, titlebar=titlebar,
                    backdrop=backdrop)


def get_theme():
    """返回当前生效配置的副本；mode 是用户选择，resolved_mode 是显示结果。"""
    return dict(manager().config)


def get_themes():
    """列出已注册的主题名称；native 为恢复命令，不是预设。"""
    return list(presets())


def add_theme(name, config, *, replace=False):
    """注册符合预设 JSON 结构的主题；除非 replace=True，不覆盖同名主题。"""
    parsed = validate(name, config)
    if not replace and name in presets():
        raise ValueError(f"theme already exists: {name}")
    CUSTOM[name] = parsed


def get_color(name):
    """获取语义色（如 accent）的 #RRGGBB，在原生模式中没有主题色。"""
    tokens = current_tokens()
    value = tokens.get(name)
    if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
        raise KeyError(f"no active theme color {name!r}")
    return value


def set_animation(animation):
    """只更新动效档位，不丢失当前主题、系统跟随模式或其他设置。"""
    choice("animation", animation)
    current = manager()
    if not current.request:
        raise RuntimeError("Select a theme before adjusting its animation.")
    current.apply(**{**current.request, "animation": animation})


def set_titlebar(window, enabled=True):
    """设置单个窗口的标题栏偏好；特殊窗口始终允许平台安全降级。"""
    if type(enabled) is not bool:
        raise TypeError("enabled must be True or False")
    manager().window_manager().set_window(window, enabled)


def get_titlebar(window):
    """返回已安装的标题栏 QWidget；保留系统装饰或未安装时返回 None。"""
    return manager().window_manager().get_window(window)
