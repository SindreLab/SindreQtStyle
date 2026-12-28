"""Sindre 原创 20 单位线性图标；按需栅格化，不修改 Qt 的系统图标主题。"""

from __future__ import annotations

import math
from functools import lru_cache
from importlib.resources import files

from sindreqtstyle._qt import (
    QByteArray,
    QColor,
    QGuiApplication,
    QIcon,
    QIconEngine,
    QPainter,
    QPalette,
    QPixmap,
    QPixmapCache,
    QRectF,
    QSize,
    QSvgRenderer,
    Qt,
)

NAMES = frozenset("check minus dot chevron-down chevron-up chevron-right chevron-left close minimize maximize restore search folder panel layers grid settings save open copy plus info sun moon monitor play menu reset".split())


@lru_cache(maxsize=64)
def svg_source(name: str) -> bytes:
    """只加载随包交付的静态矢量；不接受外部 SVG 或用户路径。"""
    return files(__package__).joinpath("dark-ink", name + ".svg").read_bytes()


@lru_cache(maxsize=96)
def tinted_renderer(name: str, rgb: str) -> QSvgRenderer:
    """缓存已解析的静态 SVG，既可复用栅格也允许矢量绘制设备无损输出。"""
    data = svg_source(name).replace(b"#20242C", rgb.encode("ascii"))
    return QSvgRenderer(QByteArray(data))


class SymbolEngine(QIconEngine):
    """保留矢量源；每次绘制按当前调色板取色，已分配的图标也能跟随主题。"""

    def __init__(self, name, tint, nominal):
        super().__init__()
        self.name, self.tint, self.nominal = name, tint, nominal

    def clone(self):
        return SymbolEngine(self.name, self.tint, self.nominal)

    def key(self):
        return "SindreQtStyle.SymbolEngine"

    def availableSizes(self, mode, state):
        return [QSize(self.nominal, self.nominal)]

    def actualSize(self, size, mode, state):
        side = min(size.width(), size.height())
        return QSize(side, side)

    def color(self, mode):
        palette = QGuiApplication.palette()
        if mode == QIcon.Mode.Disabled:
            if self.tint is not None:
                result = QColor(self.tint)
                result.setAlphaF(result.alphaF() * 0.45)
                return result
            return palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText)
        if self.tint is not None:
            return QColor(self.tint)
        role = QPalette.ColorRole.HighlightedText if mode == QIcon.Mode.Selected else QPalette.ColorRole.WindowText
        return palette.color(QPalette.ColorGroup.Active, role)

    def paint(self, painter, rect, mode, state):
        color = self.color(mode)
        renderer = tinted_renderer(self.name, color.name())
        side = min(rect.width(), rect.height())
        box = QRectF(rect.x() + (rect.width() - side) / 2, rect.y() + (rect.height() - side) / 2, side, side)
        painter.save()
        try:
            painter.setOpacity(painter.opacity() * color.alphaF())
            renderer.render(painter, box)
        finally:
            painter.restore()

    def scaledPixmap(self, size, mode, state, scale):
        # Qt 6.8 以后 size 以逻辑像素传入，使用设备倍率不产生二次缩放。
        side = min(size.width(), size.height())
        if side <= 0 or scale <= 0:
            return QPixmap()
        px = max(1, math.ceil(side * scale))
        tint = self.color(mode)
        key = f"sindreqtstyle:v1:{self.name}:{tint.rgba()}:{px}:{scale}"
        pix = QPixmapCache.find(key)
        if pix is not None:
            return pix
        pix = QPixmap(px, px)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        try:
            self.paint(painter, pix.rect(), mode, state)
        finally:
            painter.end()
        pix.setDevicePixelRatio(scale)
        QPixmapCache.insert(key, pix)
        return pix

    def pixmap(self, size, mode, state):
        return self.scaledPixmap(size, mode, state, 1.0)


def get_icon(name: str, *, color: str | QColor | None = None, size: int | None = None) -> QIcon:
    """取得可缩放的矢量图标；默认颜色实时跟随全局调色板。

    Args:
        name: 图标短名，如 `search`、`settings`、`folder`、`maximize`。
        color: 显式颜色；省略时自动适配普通、选中及禁用状态。
        size: 首选逻辑像素边长；控件可用 setIconSize 决定实际绘制尺寸。

    Returns:
        可用于原生 Qt Action、Button、Window 的 QIcon。

    Raises:
        ValueError: 名称、颜色或首选尺寸无效。
    """
    if name not in NAMES:
        raise ValueError(f"未知图标 {name!r}；可用名称：{', '.join(sorted(NAMES))}")
    tint = None if color is None else QColor(color)
    if tint is not None and not tint.isValid():
        raise ValueError(f"无效图标颜色：{color!r}")
    nominal = 20 if size is None else size
    if not isinstance(nominal, int) or isinstance(nominal, bool) or not 1 <= nominal <= 512:
        raise ValueError("size 必须是 1 至 512 的逻辑像素整数")
    return QIcon(SymbolEngine(name, tint, nominal))
