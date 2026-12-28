"""原生偏好设置示例的导航、字段尺寸及会话设置均可实际操作。"""
from pathlib import Path
from runpy import run_path

from sindreqtstyle._qt import PYQT5, Qt, QApplication, QListWidget, QPushButton
if PYQT5:
    from PyQt5.QtTest import QTest
else:
    from PySide6.QtTest import QTest

from sindreqtstyle import get_theme, set_theme


def test_native_preferences_apply_restore_and_navigation():
    app = QApplication.instance() or QApplication([])
    set_theme("premium", mode="light", titlebar=False)
    cls = run_path(str(Path(__file__).resolve().parents[2] / "examples/preferences_app.py"))["Preferences"]
    win = cls()
    try:
        win.show()
        app.processEvents()
        assert win.pages.currentIndex() == 1
        nav = win.findChild(QListWidget)
        nav.setCurrentRow(0)
        app.processEvents()
        win.fields["name"].setText("设计工作区")
        nav.setCurrentRow(1)
        app.processEvents()
        assert win.fields["appearance"].width() <= 190
        assert win.fields["density"].width() <= 160
        win.fields["appearance"].setCurrentIndex(2)
        apply = next(button for button in win.findChildren(QPushButton) if button.text() == "应用")
        QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
        assert get_theme()["resolved_mode"] == "dark"
        assert win.values["name"] == "设计工作区"
        restore = next(button for button in win.findChildren(QPushButton) if button.text() == "恢复默认")
        QTest.mouseClick(restore, Qt.MouseButton.LeftButton)
        QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
        assert win.values == win.defaults and get_theme()["resolved_mode"] == "light"
    finally:
        win.close()
        set_theme("native")
