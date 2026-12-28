"""一个进程选择一种 Qt 绑定。只做库内适配，不修改 Qt 类或宿主环境。"""

from __future__ import annotations

import os
import sys
from importlib.util import find_spec


def _select_binding():
    # QtCore 已载入时以宿主为准，不能再为一个进程加载另一套 Qt 运行库。
    loaded = [name for name in ("PySide6", "PyQt5") if name + ".QtCore" in sys.modules]
    if len(loaded) > 1:
        raise ImportError("PySide6 and PyQt5 are both loaded. Use one Qt binding per process.")
    if any(name + ".QtCore" in sys.modules for name in ("PyQt6", "PySide2")):
        raise ImportError("SindreQtStyle supports PySide6 or PyQt5. Start a separate process for a different Qt binding.")
    if loaded:
        return loaded[0]
    requested = os.environ.get("QT_API", "").strip().lower()
    for name in ("PySide6", "PyQt5"):
        if requested and requested != name.lower():
            continue
        if find_spec(name) is not None:
            return name
    hint = f"QT_API={requested!r} is unavailable. " if requested else "No supported Qt binding found. "
    raise ImportError(hint + "Install sindreqtstyle[pyside6] or sindreqtstyle[pyqt5].")


BINDING = _select_binding()
PYQT5 = BINDING == "PyQt5"

if PYQT5:
    from PyQt5 import QtCore, QtGui, QtSvg, QtWidgets, sip

    Signal = QtCore.pyqtSignal
    Slot = QtCore.pyqtSlot
    Property = QtCore.pyqtProperty
    QShortcut = QtWidgets.QShortcut
    BINDING_VERSION = QtCore.PYQT_VERSION_STR

    def is_valid(obj):
        return obj is not None and not sip.isdeleted(obj)

    def object_key(obj):
        return sip.unwrapinstance(obj)
else:
    import PySide6
    from PySide6 import QtCore, QtGui, QtSvg, QtWidgets
    from shiboken6 import getCppPointer
    from shiboken6 import isValid as is_valid

    Signal = QtCore.Signal
    Slot = QtCore.Slot
    Property = QtCore.Property
    QShortcut = QtGui.QShortcut
    BINDING_VERSION = PySide6.__version__

    def object_key(obj):
        return getCppPointer(obj)[0]


def can_call_protected(widget):
    """SIP 只允许在 Python 创建的控件上调用受保护的方法，Qt 内建子控件沿用原生行为。"""
    return not PYQT5 or sip.ispycreated(widget)


def defer(context, callback):
    """在下一轮事件循环执行。Qt 5 缺少接收上下文的 singleShot 重载。"""
    if PYQT5:
        QtCore.QTimer.singleShot(0, lambda: callback() if is_valid(context) else None)
    else:
        QtCore.QTimer.singleShot(0, context, callback)


def font_families():
    database = QtGui.QFontDatabase
    return database().families() if PYQT5 else database.families()


def icon_pixmap(icon, size, scale):
    """按逻辑尺寸请求图标，避免 Qt 5 将浮点倍率当作 QIcon.Mode。"""
    if not PYQT5:
        return icon.pixmap(size, scale)
    pixmap = icon.pixmap(size * scale)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def check_signal(box):
    return box.stateChanged if PYQT5 else box.checkStateChanged


def restore_palette(app, palette):
    """恢复颜色及宿主原本指定的调色板角色。"""
    if PYQT5 and app.platformName() == "windows":
        # Qt 5 Windows 会沿用当前的链接色，除非把这两个角色显式写回。
        # 再应用原调色板，归还未指定角色对系统颜色的继承关系。
        colors = QtGui.QPalette(palette)
        roles = QtGui.QPalette.ColorRole
        mask = palette.resolve() | (1 << roles.Link) | (1 << roles.LinkVisited)
        if mask != palette.resolve():
            colors.resolve(mask)
            app.setPalette(colors)
    app.setPalette(palette)


def color_scheme(hints):
    """返回已知的系统明暗偏好。Qt 5 由调用方按原始调色板判断。"""
    if not hasattr(hints, "colorScheme"):
        return None
    scheme = hints.colorScheme()
    if scheme == QtCore.Qt.ColorScheme.Dark:
        return "dark"
    if scheme == QtCore.Qt.ColorScheme.Light:
        return "light"
    return None


def watch_scheme(hints, callback):
    changed = getattr(hints, "colorSchemeChanged", None)
    if changed is not None:
        changed.connect(callback)


QAbstractNativeEventFilter = QtCore.QAbstractNativeEventFilter
QByteArray = QtCore.QByteArray
QCoreApplication = QtCore.QCoreApplication
QEasingCurve = QtCore.QEasingCurve
QEvent = QtCore.QEvent
QLineF = QtCore.QLineF
QLocale = QtCore.QLocale
QMargins = QtCore.QMargins
QObject = QtCore.QObject
QPoint = QtCore.QPoint
QPointF = QtCore.QPointF
QPropertyAnimation = QtCore.QPropertyAnimation
QRect = QtCore.QRect
QRectF = QtCore.QRectF
QSignalBlocker = QtCore.QSignalBlocker
QSize = QtCore.QSize
QThread = QtCore.QThread
QTimer = QtCore.QTimer
QVariantAnimation = QtCore.QVariantAnimation
Qt = QtCore.Qt

QColor = QtGui.QColor
QCursor = QtGui.QCursor
QFont = QtGui.QFont
QFontDatabase = QtGui.QFontDatabase
QGuiApplication = QtGui.QGuiApplication
QIcon = QtGui.QIcon
QIconEngine = QtGui.QIconEngine
QPainter = QtGui.QPainter
QPalette = QtGui.QPalette
QPen = QtGui.QPen
QPixmap = QtGui.QPixmap
QPixmapCache = QtGui.QPixmapCache
QPlatformSurfaceEvent = QtGui.QPlatformSurfaceEvent
QRawFont = QtGui.QRawFont
QRegion = QtGui.QRegion
QWindow = QtGui.QWindow

QSvgRenderer = QtSvg.QSvgRenderer

QAbstractButton = QtWidgets.QAbstractButton
QAbstractItemView = QtWidgets.QAbstractItemView
QAbstractSpinBox = QtWidgets.QAbstractSpinBox
QApplication = QtWidgets.QApplication
QButtonGroup = QtWidgets.QButtonGroup
QCheckBox = QtWidgets.QCheckBox
QComboBox = QtWidgets.QComboBox
QDialog = QtWidgets.QDialog
QDockWidget = QtWidgets.QDockWidget
QDoubleSpinBox = QtWidgets.QDoubleSpinBox
QFileDialog = QtWidgets.QFileDialog
QFormLayout = QtWidgets.QFormLayout
QFrame = QtWidgets.QFrame
QHBoxLayout = QtWidgets.QHBoxLayout
QHeaderView = QtWidgets.QHeaderView
QLabel = QtWidgets.QLabel
QLineEdit = QtWidgets.QLineEdit
QListView = QtWidgets.QListView
QListWidget = QtWidgets.QListWidget
QMainWindow = QtWidgets.QMainWindow
QMenu = QtWidgets.QMenu
QMenuBar = QtWidgets.QMenuBar
QMessageBox = QtWidgets.QMessageBox
QPlainTextEdit = QtWidgets.QPlainTextEdit
QProgressBar = QtWidgets.QProgressBar
QPushButton = QtWidgets.QPushButton
QRadioButton = QtWidgets.QRadioButton
QSizePolicy = QtWidgets.QSizePolicy
QSlider = QtWidgets.QSlider
QSpinBox = QtWidgets.QSpinBox
QStackedWidget = QtWidgets.QStackedWidget
QStyle = QtWidgets.QStyle
QStyleOptionButton = QtWidgets.QStyleOptionButton
QStyleOptionProgressBar = QtWidgets.QStyleOptionProgressBar
QStyleOptionSlider = QtWidgets.QStyleOptionSlider
QTabBar = QtWidgets.QTabBar
QTableWidget = QtWidgets.QTableWidget
QTableWidgetItem = QtWidgets.QTableWidgetItem
QTextEdit = QtWidgets.QTextEdit
QToolButton = QtWidgets.QToolButton
QTreeView = QtWidgets.QTreeView
QVBoxLayout = QtWidgets.QVBoxLayout
QWidget = QtWidgets.QWidget
