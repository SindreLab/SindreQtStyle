"""从用户公开入口测真实控件；没有 QApplication 的契约在独立子进程验证。"""

import os
from pathlib import Path
import subprocess
import sys

import pytest
from sindreqtstyle._qt import PYQT5, QtCore, QtGui, QtWidgets
if PYQT5:
    from PyQt5 import QtTest
else:
    from PySide6 import QtTest

import sindreqtstyle as style


@pytest.fixture()
def app():
    """每例保留自己的原生环境，避免上一个主题成为下一个用例的基准。"""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    style.set_theme("native")
    yield app
    style.set_theme("native")
    app.processEvents()


def test_public_api_and_installed_wheel():
    names = ("set_theme", "get_theme", "get_themes", "add_theme", "set_titlebar",
             "get_titlebar", "set_animation", "get_icon", "get_color",
             "show_gallery", "show_theme_editor")
    assert all(callable(getattr(style, name, None)) for name in names)
    if os.environ.get("VERIFY_QTSTYLE_WHEEL"):
        import importlib.metadata

        dist = importlib.metadata.distribution("sindreqtstyle")
        assert Path(style.__file__).resolve() == Path(dist.locate_file("sindreqtstyle/__init__.py")).resolve()
        names = [str(p).replace("\\", "/") for p in dist.files]
        for preset in ("modern", "premium", "studio"):
            assert any(n.endswith(f"/presets/{preset}.json") for n in names)
        assert any(n.startswith("sindreqtstyle/") and n.endswith(".qss") for n in names)
        assert not any(n.lower().endswith((".dll", ".pyd", ".so")) for n in names)


@pytest.mark.parametrize("expression", ["set_theme('modern')", "get_theme()"])
def test_no_qapplication_error_is_actionable(expression):
    # 不在当前进程销毁 QApplication；该失败与屏幕或显示服务无关。
    source = "from sindreqtstyle import set_theme, get_theme\n" + (
        "try:\n    " + expression + "\nexcept RuntimeError as error:\n"
        "    assert 'QApplication' in str(error), str(error)\n"
        "else:\n    raise AssertionError('expected RuntimeError')\n"
    )
    # 普通源码开发可从工作目录 import；独立 wheel 验收从 CI 的空目录启动。
    subprocess.run([sys.executable, "-c", source], check=True, capture_output=True, text=True)


def test_real_qpa_if_requested(app):
    expect = os.environ.get("EXPECT_QPA")
    if expect:
        assert app.platformName() == expect


def test_mode_and_overrides_are_independent(app):
    assert {"modern", "premium", "studio"}.issubset(style.get_themes())
    style.set_theme("premium", mode="dark", density="compact", material="flat",
                    radius="sharp", accent="#135798", animation="none", titlebar=False)
    cfg = style.get_theme()
    assert cfg["theme"] == "premium"
    for k, v in {"mode": "dark", "resolved_mode": "dark", "density": "compact",
                 "material": "flat", "radius": "sharp", "animation": "none",
                 "titlebar": False}.items():
        assert cfg[k] == v
    assert cfg["accent"].upper() == "#135798"
    assert style.get_color("accent").upper() == "#135798"
    cfg["theme"] = "irrelevant"
    assert style.get_theme()["theme"] == "premium"


def test_preserves_existing_business_widgets_signals_and_native_appearance(app):
    previous_qss = app.styleSheet()
    previous_palette = QtGui.QPalette(app.palette())
    window = QtWidgets.QMainWindow()
    panel = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(panel)
    button = QtWidgets.QPushButton("开始校验")
    local_qss = "QPushButton { font-weight: bold; }"
    button.setStyleSheet(local_qss)
    layout.addWidget(button)
    window.setCentralWidget(panel)
    action = window.menuBar().addMenu("文件").addAction("核对")
    dock = QtWidgets.QDockWidget("阶层", window)
    dock.setWidget(QtWidgets.QTreeWidget())
    window.addDockWidget(QtCore.Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    window.statusBar().showMessage("ready")
    events = []
    button.clicked.connect(lambda: events.append("button"))
    action.triggered.connect(lambda: events.append("action"))
    window.show()
    app.processEvents()
    try:
        # 宿主已有公共样式/局部 QSS，不能在 native 时误清空。
        host_qss = "QPushButton[hostNotice=\"true\"] { color: #394345; }"
        host_palette = QtGui.QPalette(app.palette())
        role = QtGui.QPalette.ColorRole.Link
        host_palette.setColor(role, QtGui.QColor("#498125"))
        app.setPalette(host_palette)
        app.setStyleSheet(host_qss)
        expected_color = app.palette().color(role)
        original_flags = window.windowFlags()
        for theme in ("modern", "premium", "studio"):
            style.set_theme(theme, mode="light", animation="none")
            app.processEvents()
            assert window.centralWidget() is panel
            assert panel.layout().itemAt(0).widget() is button
            assert dock.widget().parentWidget() is dock
            assert window.statusBar().currentMessage() == "ready"
            assert button.styleSheet() == local_qss
            QtTest.QTest.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)
            QtTest.QTest.keyClick(button, QtCore.Qt.Key.Key_Space)
            action.trigger()
        assert events == ["button", "button", "action"] * 3
        style.set_theme("native")
        app.processEvents()
        assert app.styleSheet() == host_qss
        assert app.palette().color(role) == expected_color
        assert window.windowFlags() == original_flags
        assert window.centralWidget() is panel
    finally:
        style.set_theme("native")
        app.setStyleSheet(previous_qss)
        app.setPalette(previous_palette)
        window.close()
        window.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
