"""绑定选择在独立进程验证，避免在同一进程引入两套 Qt 运行库。"""

import os
import subprocess
import sys

import pytest

import sindreqtstyle as style
from sindreqtstyle._qt import BINDING, PYQT5, QtCore, QtGui, QtWidgets, icon_pixmap


@pytest.mark.parametrize("host_first", [True, False])
def test_binding_selection(host_first):
    other = "PySide6" if PYQT5 else "PyQt5"
    source = f"""
import sys
if {host_first}:
    from {BINDING} import QtWidgets
import sindreqtstyle
from sindreqtstyle import _qt
from {BINDING} import QtWidgets
assert _qt.QtWidgets is QtWidgets
assert "{other}.QtCore" not in sys.modules
"""
    # 既有宿主优先于环境变量。无宿主时由 QT_API 决定。
    env = dict(os.environ, QT_API=(other if host_first else BINDING).lower())
    subprocess.run([sys.executable, "-c", source], check=True, env=env, timeout=30)


def test_unavailable_binding_does_not_silently_fall_back():
    source = """
try:
    import sindreqtstyle
except ImportError as exc:
    assert "QT_API" in str(exc) and "pyqt5" in str(exc)
else:
    raise AssertionError("unsupported binding was ignored")
"""
    env = dict(os.environ, QT_API="unsupported")
    subprocess.run([sys.executable, "-c", source], check=True, env=env, timeout=30)


def test_system_without_color_scheme_uses_original_palette(monkeypatch):
    from sindreqtstyle.theme import manager

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    style.set_theme("native")
    original = app.palette()
    dark = QtGui.QPalette(original)
    dark.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor("#121821"))
    monkeypatch.setattr(manager, "color_scheme", lambda hints: None)
    try:
        app.setPalette(dark)
        style.set_theme("modern", mode="light")
        style.set_theme("premium", mode="system")
        assert style.get_theme()["resolved_mode"] == "dark"
    finally:
        style.set_theme("native")
        app.setPalette(original)


def test_qt_created_children_keep_native_layout_and_paint():
    """主题更新时，组合框的内建视图和进度对话框的内建进度条也会收到事件。"""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    combo = QtWidgets.QComboBox()
    combo.addItems(["One", "Two"])
    view = combo.view()
    dialog = QtWidgets.QProgressDialog("Testing", "Cancel", 0, 100)
    try:
        style.set_theme("modern", titlebar=False)
        combo.setEditable(True)
        combo.show()
        dialog.show()
        dialog.setValue(30)
        app.processEvents()
        style.set_theme("studio", mode="dark", titlebar=False)
        dialog.setValue(60)
        app.processEvents()
        assert not dialog.grab().isNull()
        assert dialog.value() == 60
        assert combo.view() is view
        assert view.model().rowCount() == 2
    finally:
        style.set_theme("native")
        combo.close()
        dialog.close()


def test_host_controls_titlebar_and_restore():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    style.set_theme("native")
    window = QtWidgets.QMainWindow()
    box = QtWidgets.QCheckBox("Status")
    box.setTristate(True)
    window.setCentralWidget(box)
    flags = window.windowFlags()
    changes = []
    box.stateChanged.connect(changes.append)
    try:
        style.set_theme("premium", mode="light", titlebar=True)
        window.show()
        app.processEvents()
        assert isinstance(style.get_titlebar(window), QtWidgets.QWidget)
        assert window.windowFlags() & QtCore.Qt.WindowType.FramelessWindowHint
        box.setCheckState(QtCore.Qt.CheckState.PartiallyChecked)
        style.set_titlebar(window, False)
        assert style.get_titlebar(window) is None
        assert window.windowFlags() == flags
        style.set_titlebar(window, True)
        style.set_theme("studio", mode="dark")
        app.processEvents()
        assert style.get_titlebar(window) is not None
        icon = style.get_icon("settings")
        assert isinstance(icon, QtGui.QIcon)
        pixmap = icon_pixmap(icon, QtCore.QSize(20, 20), 1.5)
        assert not pixmap.isNull()
        assert pixmap.width() == 30 and pixmap.devicePixelRatio() == 1.5
        box.setCheckState(QtCore.Qt.CheckState.Checked)
        style.set_theme("native")
        assert window.windowFlags() == flags
        assert style.get_titlebar(window) is None
        assert window.centralWidget() is box
        box.setCheckState(QtCore.Qt.CheckState.Unchecked)
        assert changes == [1, 2, 0]
    finally:
        style.set_theme("native")
        window.close()
        window.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
