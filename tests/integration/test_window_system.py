"""使用真实 QApplication/QWidget 验证窗口接管，不把无窗口后端当作桌面验收。"""
import importlib.util
import sys
from time import monotonic
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QMargins, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QDialog, QDockWidget, QFileDialog, QLabel, QMainWindow, QMenu,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)
from sindreqtstyle.window.manager import WindowManager


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.manager = WindowManager(self.app)
        self.windows = []

    def wait_state(self, window, predicate, description, timeout=3000):
        """等待真实窗口系统回执；超时仍然判失败，不用手动伪造状态。"""
        deadline = monotonic() + timeout / 1000
        while not predicate() and monotonic() < deadline:
            QTest.qWait(20)
        self.assertTrue(predicate(), f"{self.app.platformName()}: {description}; "
                        f"actual={window.windowState()!s}, visible={window.isVisible()}, "
                        f"geometry={window.geometry()!r}")

    def host(self, klass=QMainWindow, flags=None):
        w = klass()
        if flags:
            w.setWindowFlags(flags)
        self.windows.append(w)
        return w

    def tearDown(self):
        self.manager.restore()
        for w in self.windows:
            w.close()
            w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def test_existing_future_margins_geometry_restore(self):
        win = self.host()
        content = QLabel("business")
        win.setCentralWidget(content)
        menu = win.menuBar()
        menu.addMenu("File")
        win.setContentsMargins(1, 3, 5, 7)
        win.resize(440, 310)
        win.show()
        self.app.processEvents()
        margins = QMargins(win.contentsMargins())
        size = win.size()
        self.manager.configure(True, {"titlebar_height": 38})
        self.app.processEvents()
        bar = self.manager.get_window(win)
        self.assertIsNotNone(bar)
        self.assertIs(win.centralWidget(), content)
        self.assertIs(win.menuBar(), menu)
        self.assertGreaterEqual(menu.geometry().top(), 38)
        self.assertEqual(win.contentsMargins().top(), 41)
        self.manager.configure(True, {"titlebar_height": 44})
        self.assertIs(self.manager.get_window(win), bar)
        self.assertEqual(win.contentsMargins().top(), 47)
        later = self.host(QWidget)
        layout = QVBoxLayout(later)
        button = QPushButton("Business")
        layout.addWidget(button)
        later.show()
        self.app.processEvents()
        self.assertIsNotNone(self.manager.get_window(later))
        self.assertIs(layout.itemAt(0).widget(), button)
        self.manager.restore()
        self.app.processEvents()
        self.assertEqual(win.contentsMargins(), margins)
        self.assertEqual(win.size(), size)
        self.assertIs(win.menuBar(), menu)
        self.assertIsNone(self.manager.get_window(win))
        self.assertFalse(win.windowFlags() & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(win.isVisible())

    def test_sync_controls_maximize_fullscreen_and_close(self):
        win = self.host()
        win.resize(480, 320)
        self.manager.configure(True, {})
        win.show()
        win.setWindowTitle("Hello")
        pixmap = QPixmap(16, 16)
        pixmap.fill(QColor("red"))
        win.setWindowIcon(QIcon(pixmap))
        self.app.processEvents()
        bar = self.manager.get_window(win)
        self.assertEqual(bar.title_label.text(), "Hello")
        self.assertFalse(bar.icon_label.pixmap().isNull())
        # Wayland xdg-shell 的 configure/ack 是异步进行的。先等待真实 surface
        # expose，再分别等待公开 Qt 状态与本库标题栏同步，而非固定 sleep。
        self.wait_state(win, lambda: win.windowHandle() is not None
                        and win.windowHandle().isExposed(), "window not exposed")
        maximize = bar.controls["maximize"]
        self.assertTrue(maximize.isVisible() and maximize.isEnabled())
        QTest.mouseClick(maximize, Qt.MouseButton.LeftButton)
        self.wait_state(win, lambda: win.isMaximized() and win.windowHandle().isExposed(),
                        "maximize request not acknowledged")
        QTest.mouseClick(maximize, Qt.MouseButton.LeftButton)
        self.wait_state(win, lambda: not win.isMaximized() and win.windowHandle().isExposed(),
                        "restore request not acknowledged")
        win.showFullScreen()
        self.wait_state(win, lambda: win.isFullScreen() and bar.isHidden()
                        and win.contentsMargins().top() == 0, "fullscreen presentation not synchronized")
        win.showNormal()
        self.wait_state(win, lambda: not win.isFullScreen() and not bar.isHidden()
                        and win.contentsMargins().top() == 38, "normal presentation not synchronized")
        QTest.mouseClick(bar.controls["close"], Qt.MouseButton.LeftButton)
        self.wait_state(win, lambda: not win.isVisible(), "close request not acknowledged")

    def test_exclusions_and_manual_override(self):
        menu = self.host(QMenu)
        files = self.host(QFileDialog)
        msg = self.host(QMessageBox)
        frameless = self.host(QWidget, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        absolute = self.host(QWidget)
        self.absolute_label = QLabel("absolute child", absolute)
        gl = self.host()
        from PySide6.QtOpenGLWidgets import QOpenGLWidget
        gl.setCentralWidget(QOpenGLWidget())
        self.manager.configure(True, {})
        for w in (menu, files, msg, frameless, absolute, gl):
            self.assertIsNone(self.manager.get_window(w))
        regular = self.host()
        self.manager.set_window(regular, False)
        regular.show()
        self.app.processEvents()
        self.assertIsNone(self.manager.get_window(regular))
        self.manager.set_window(regular, True)
        self.assertIsNotNone(self.manager.get_window(regular))

    def test_fixed_modal_and_dock(self):
        win = self.host(QDialog)
        layout = QVBoxLayout(win)
        layout.addWidget(QLabel("confirm"))
        win.setWindowModality(Qt.WindowModality.ApplicationModal)
        win.setFixedSize(300, 160)
        dock = self.host(QDockWidget)
        self.manager.configure(True, {})
        win.show()
        self.app.processEvents()
        bar = self.manager.get_window(win)
        self.assertIsNotNone(bar)
        self.assertTrue(bar.controls["maximize"].isHidden())
        self.assertTrue(all(e.isHidden() for e in self.manager.records[id(win)].grips))
        self.assertEqual(win.windowModality(), Qt.WindowModality.ApplicationModal)
        self.assertIsNone(self.manager.get_window(dock))
        self.manager.restore()
        self.assertEqual(win.windowModality(), Qt.WindowModality.ApplicationModal)

    def test_gesture_fallback_restores_frame(self):
        win = self.host()
        self.manager.configure(True, {})
        win.show()
        self.app.processEvents()
        bar = self.manager.get_window(win)
        bar.unsupported_interaction.emit()
        self.app.processEvents()
        self.assertIsNone(self.manager.get_window(win))
        self.assertFalse(win.windowFlags() & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(win.isVisible())

    @unittest.skipUnless(importlib.util.find_spec("vtkmodules"), "optional: VTK runtime")
    def test_real_vtk_window_identity(self):
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        win = self.host()
        view = QVTKRenderWindowInteractor(win)
        win.setCentralWidget(view)
        win.show()
        self.app.processEvents()
        original_handle, render_window = int(win.winId()), view.GetRenderWindow()
        self.manager.configure(True, {})
        self.app.processEvents()
        self.assertIsNone(self.manager.get_window(win))
        self.assertEqual(int(win.winId()), original_handle)
        self.assertIs(view.GetRenderWindow(), render_window)
        self.manager.restore()
        self.assertEqual(int(win.winId()), original_handle)
        self.assertIs(view.GetRenderWindow(), render_window)

    def test_platform_fallback_policies(self):
        from sindreqtstyle.window.platform.linux import requires_native_frame as linux_native
        from sindreqtstyle.window.platform.macos import requires_native_frame as macos_native
        win = self.host()
        win.setAttribute(Qt.WidgetAttribute.WA_X11NetWmWindowTypeDock)
        self.assertTrue(linux_native(win, "xcb"))
        sheet = QDialog(win)
        sheet.setWindowModality(Qt.WindowModality.WindowModal)
        self.assertTrue(macos_native(sheet))

    def test_pyside_native_message_is_not_boolean(self):
        import ctypes
        from ctypes import wintypes
        from shiboken6 import VoidPtr
        from sindreqtstyle.window.platform.windows import WindowsCaption, signed_point
        msg = wintypes.MSG()
        msg.message = 0x000f
        pointer = VoidPtr(ctypes.addressof(msg))
        self.assertEqual(WindowsCaption.nativeEventFilter(None, b"windows_generic_MSG", pointer), (False, 0))
        self.assertEqual(signed_point(((-93 & 65535) << 16) | (-147 & 65535)), (-147, -93))

    @unittest.skipUnless(sys.platform == "win32", "requires native Windows")
    def test_windows_shell_maximize_hit(self):
        if self.app.platformName() != "windows":
            self.skipTest("native QPA windows backend required")
        import ctypes
        from ctypes import wintypes
        from sindreqtstyle.window.platform.windows import HTMAXBUTTON, WM_NCHITTEST
        win = self.host()
        win.resize(600, 400)
        self.manager.configure(True, {})
        win.show()
        self.app.processEvents()
        bar = self.manager.get_window(win)
        button = bar.controls["maximize"]
        hwnd = int(win.winId())
        logical = button.mapTo(win, button.rect().center())
        dpr = win.devicePixelRatioF()
        point = wintypes.POINT(round(logical.x()*dpr), round(logical.y()*dpr))
        api = ctypes.WinDLL("user32", use_last_error=True)
        api.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        api.ClientToScreen.restype = wintypes.BOOL
        api.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        api.SendMessageW.restype = ctypes.c_ssize_t
        self.assertTrue(api.ClientToScreen(hwnd, ctypes.byref(point)))
        pos = ((point.y & 0xffff) << 16) | (point.x & 0xffff)
        self.assertEqual(api.SendMessageW(hwnd, WM_NCHITTEST, 0, pos), HTMAXBUTTON)

    def test_per_window_exclusion_survives_global_toggle(self):
        win = self.host()
        self.manager.configure(True, {})
        self.manager.set_window(win, False)
        self.manager.restore()
        self.manager.configure(True, {})
        self.assertIsNone(self.manager.get_window(win))
        self.assertFalse(win.windowFlags() & Qt.WindowType.FramelessWindowHint)


if __name__ == "__main__":
    unittest.main()
