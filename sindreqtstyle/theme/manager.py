"""管理一个 QApplication 的主题事务、系统颜色监听和原生状态回退。"""

from __future__ import annotations

import sys
from functools import lru_cache

from sindreqtstyle._qt import (
    QApplication,
    QFont,
    QFontDatabase,
    QLocale,
    QObject,
    QPalette,
    QRawFont,
    QStyle,
    QThread,
    Signal,
    color_scheme,
    defer,
    font_families,
    is_valid,
    restore_palette,
    watch_scheme,
)

from ..style.engine import ItemLayoutRefresh, style_sheet
from .palette import make_palette
from .tokens import CUSTOM, choice, presets, resolve, validate

# 各平台常见的简中 UI 无衬线；只查询本机已经安装的字体，不注册或下载字体。
SC_WINDOWS = ("Microsoft YaHei UI", "微软雅黑 UI", "Microsoft YaHei", "微软雅黑", "DengXian", "等线")
SC_MAC = ("PingFang SC", "苹方-简", "Hiragino Sans GB")
SC_OTHER = ("Noto Sans CJK SC", "Source Han Sans SC", "Source Han Sans CN", "思源黑体 CN",
            "Noto Sans SC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei")
SC_PROBE = "界面设置文本编辑输出检查质量颜色图层设备数据齿轮标注视窗记录"


@lru_cache(maxsize=1)
def installed_simplified_sans():
    """从 Qt 字体数据库挑选能覆盖常用简中界面文字的本机字体，而不是猜字体已安装。"""
    groups = ((SC_WINDOWS, SC_MAC, SC_OTHER) if sys.platform == "win32" else
              (SC_MAC, SC_OTHER, SC_WINDOWS) if sys.platform == "darwin" else
              (SC_OTHER, SC_WINDOWS, SC_MAC))
    installed = {name.casefold(): name for name in font_families()}
    for group in groups:
        for candidate in group:
            family = installed.get(candidate.casefold())
            if family:
                raw = QRawFont.fromFont(QFont(family))
                glyphs = list(raw.glyphIndexesForString(SC_PROBE)) if raw.isValid() else []
                if len(glyphs) == len(SC_PROBE) and all(glyphs):
                    return family
    return None


def default_ui_font(baseline):
    """从宿主字体派生简中界面字体；其他文字区域、宿主自定字体栈和固定宽度字体不接管。"""
    font = QFont(baseline)
    if QLocale().script() != QLocale.Script.SimplifiedHanScript:
        return font
    if QApplication.platformName() == "cocoa":
        # CoreText 的系统 UI 字体可使用私有家族名；原生回退已统一简中排版。
        # 不去匹配私有名称，也不因为字体列表存在苹方而替换原生西文/中文搭配。
        return font
    families = font.families()
    system_families = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).families()
    if (families != system_families or font.fixedPitch() or
            font.styleStrategy() & QFont.StyleStrategy.NoFontMerging):
        return font
    family = installed_simplified_sans()
    if family:
        # 简中 UI 的汉字和西文沿用同一族的度量；罕见字、符号仍可回退到原系统栈。
        # ContextFontMerging 按上下文选择覆盖更多字的回退字体，而非逐字拼凑字面。
        font.setFamilies([family, *(f for f in families if f.casefold() != family.casefold())])
        if hasattr(QFont.StyleStrategy, "ContextFontMerging"):
            font.setStyleStrategy(font.styleStrategy() | QFont.StyleStrategy.ContextFontMerging)
    return font


def current_app():
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError("Create a QApplication with PySide6 or PyQt5 before using SindreQtStyle.")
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
        self.narrow_dock_separators = False
        self.pending_mode_refresh = False
        self.restoring_transaction = False
        installed_simplified_sans.cache_clear()
        app.fontDatabaseChanged.connect(installed_simplified_sans.cache_clear)
        watch_scheme(app.styleHints(), self.system_changed)

    def system_changed(self, *_):
        # 等平台处理完同一个事件的调色板更新；合并同步多次信号。
        if self.saved is not None and self.config.get("mode") == "system" and not self.pending_mode_refresh:
            self.pending_mode_refresh = True
            defer(self, self.refresh_system)

    def refresh_system(self):
        self.pending_mode_refresh = False
        if self.saved is not None and self.config.get("mode") == "system":
            self.apply(**self.request)

    def system_mode(self):
        scheme = color_scheme(self.app.styleHints())
        if scheme:
            return scheme
        # Qt 5 没有 colorScheme 接口。换肤后继续读接管前的调色板，避免明暗反复切换。
        palette = self.app.palette() if self.saved is None else self.saved[0]
        return "dark" if palette.color(QPalette.ColorRole.Window).lightness() < 128 else "light"

    def window_manager(self):
        if self.windows is None:
            from ..window.manager import WindowManager
            self.windows = WindowManager(self.app, motion=self.motion_manager())
        return self.windows

    def motion_manager(self):
        if self.motion is None:
            from ..animation import MotionManager
            self.motion = MotionManager(self.app)
        return self.motion

    def _compose_stylesheet(self, tokens, host_stylesheet):
        """保留宿主的停靠拖动区，并让同等优先级的宿主样式最后生效。"""
        # 在首次接管前测量，避免切换主题时误用主题自己的分隔条宽度。
        if self.saved is None:
            extent = self.app.style().pixelMetric(QStyle.PixelMetric.PM_DockWidgetSeparatorExtent)
            self.narrow_dock_separators = 0 < extent < 3
        parts = [style_sheet(tokens)]
        if self.narrow_dock_separators:
            parts.append("QMainWindow::separator { width: 4px; height: 4px; }")
        if host_stylesheet:
            parts.append(host_stylesheet)
        return "\n".join(parts)

    def apply(self, theme, **options):
        if theme == "native":
            self.restore()
            return
        baseline = self.saved or (QPalette(self.app.palette()), QFont(self.app.font()), self.app.styleSheet())
        explicit_font = options.get("font") is not None
        font = QFont(baseline[1]) if explicit_font else default_ui_font(baseline[1])
        cfg, tokens = resolve(theme, system_mode=self.system_mode(), system_font=font.family(), **options)
        if explicit_font:
            font.setFamily(cfg["font"])
        if self.saved is not None and cfg == self.config and self.tokens == tokens and self.app.font() == font:
            # 当前显示相同不等于下次切换意图相同，例如从显式密度恢复预设默认。
            next_request = {"theme": theme, **options}
            changed = self.request != next_request
            self.request = next_request
            if changed and not self.restoring_transaction:
                self.themeChanged.emit()
            return
        stylesheet = self._compose_stylesheet(tokens, baseline[2])
        palette = make_palette(baseline[0], tokens)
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
        restore_palette(self.app, palette)
        self.item_layout.restore()
        if not self.restoring_transaction:
            self.themeChanged.emit()


def manager():
    """按 QApplication 隔离状态，无后台轮询或全局窗口对象列表。"""
    app = current_app()
    result = getattr(app, "_sindreQtStyleManager", None)
    if result is None or not is_valid(result):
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
    显式 font 优先。默认系统字体在简中界面优先采用已安装的简中 UI 字体；
    Cocoa 保留原生字体栈，缺少候选字体时沿用宿主。
    titlebar=True 时用主题标题栏替换兼容窗口的系统装饰。False 保留系统装饰。
    需要完全无边框的窗口应由宿主设置 FramelessWindowHint 并提供窗口操作。
    backdrop 仅显式请求系统级材质，默认不请求。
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
    """控制单个窗口是否接受主题标题栏。False 恢复系统装饰，特殊窗口可保留原状。"""
    if type(enabled) is not bool:
        raise TypeError("enabled must be True or False")
    manager().window_manager().set_window(window, enabled)


def get_titlebar(window):
    """返回已安装的标题栏 QWidget；保留系统装饰或未安装时返回 None。"""
    return manager().window_manager().get_window(window)
