"""使用真实 QApplication/QWidget 验证窗口接管，不把无窗口后端当作桌面验收。"""
import importlib.util
import sys
from time import monotonic
import unittest

from sindreqtstyle._qt import (
    PYQT5, QCoreApplication, QEvent, QMargins, Qt, QColor, QIcon, QPixmap,
    QApplication, QDialog, QDockWidget, QFileDialog, QLabel, QMainWindow, QMenu,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)
from sindreqtstyle.window.manager import WindowManager

if PYQT5:
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QOpenGLWidget
    from PyQt5.sip import voidptr as VoidPtr
else:
    from PySide6.QtTest import QTest
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from shiboken6 import VoidPtr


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

    def test_native_message_is_not_boolean(self):
        import ctypes
        from ctypes import wintypes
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
        from sindreqtstyle.window.platform.material import current_handle, is_own_top_level
        from sindreqtstyle.window.platform.windows import HTMAXBUTTON, WM_NCHITTEST
        win = self.host()
        win.resize(600, 400)
        self.manager.configure(True, {})
        win.show()
        self.wait_state(win, lambda: win.isVisible() and win.windowHandle() is not None
                        and win.windowHandle().isExposed() and current_handle(win) != 0,
                        "managed HWND must already exist and be exposed")
        bar = self.manager.get_window(win)
        self.assertIsNotNone(bar)
        button = bar.controls["maximize"]
        hwnd = current_handle(win)
        self.assertTrue(is_own_top_level(hwnd))
        self.assertEqual((win, bar), self.manager.native_adapter.find_managed_caption(hwnd))
        logical = button.mapTo(win, button.rect().center())
        api = ctypes.WinDLL("user32", use_last_error=True)
        api.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        api.ClientToScreen.restype = wintypes.BOOL
        api.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        api.SendMessageW.restype = ctypes.c_ssize_t

        def screen_position(target, target_hwnd, position):
            dpr = target.devicePixelRatioF()
            point = wintypes.POINT(round(position.x()*dpr), round(position.y()*dpr))
            self.assertTrue(api.ClientToScreen(target_hwnd, ctypes.byref(point)))
            return ((point.y & 0xffff) << 16) | (point.x & 0xffff)

        pos = screen_position(win, hwnd, logical)
        self.assertEqual(api.SendMessageW(hwnd, WM_NCHITTEST, 0, pos), HTMAXBUTTON)
        body_pos = screen_position(win, hwnd, win.rect().center())
        self.assertNotEqual(api.SendMessageW(hwnd, WM_NCHITTEST, 0, body_pos), HTMAXBUTTON)
        # 取得有效原生系统菜单即可；不要在 CI 打开阻塞系统菜单等待用户选择。
        native = self.manager.native_adapter
        menu_hwnd, menu = native.get_system_menu(win)
        self.assertEqual(menu_hwnd, hwnd)
        self.assertTrue(menu and native.user.IsMenu(menu))

        hidden = self.host()
        self.assertIsNone(hidden.windowHandle())
        self.assertFalse(hidden.testAttribute(Qt.WidgetAttribute.WA_WState_Created))
        self.assertEqual(native.get_system_menu(hidden), (0, 0))
        self.assertIsNone(hidden.windowHandle())
        self.assertFalse(hidden.testAttribute(Qt.WidgetAttribute.WA_WState_Created))

        unmanaged = self.host()
        self.manager.set_window(unmanaged, False)
        unmanaged.resize(320, 200)
        unmanaged.show()
        self.wait_state(unmanaged, lambda: unmanaged.isVisible() and unmanaged.windowHandle() is not None
                        and unmanaged.windowHandle().isExposed() and current_handle(unmanaged) != 0,
                        "unmanaged HWND must exist without force-create")
        other_hwnd = current_handle(unmanaged)
        self.assertNotEqual(other_hwnd, hwnd)
        self.assertEqual(native.find_managed_caption(other_hwnd), (None, None))
        self.assertEqual(native.get_system_menu(unmanaged), (0, 0))
        other_pos = screen_position(unmanaged, other_hwnd, unmanaged.rect().center())
        msg = wintypes.MSG()
        msg.hWnd, msg.message, msg.lParam = other_hwnd, WM_NCHITTEST, other_pos
        self.assertEqual(native.nativeEventFilter(b"windows_generic_MSG",
                                                  VoidPtr(ctypes.addressof(msg))), (False, 0))
        self.assertNotEqual(api.SendMessageW(other_hwnd, WM_NCHITTEST, 0, other_pos), HTMAXBUTTON)
        # 明确创建一个原生子控件用于负控，而不是调用 QWidget.winId 强迫
        # 任何普通业务窗口变成原生；系统顶层身份检查必须拒绝该子 HWND。
        child = QWidget(unmanaged)
        child.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        child.resize(60, 40)
        child.show()
        self.wait_state(unmanaged, lambda: child.windowHandle() is not None
                        and int(child.effectiveWinId() or 0) not in (0, other_hwnd),
                        "dedicated native child must already have a handle")
        child_hwnd = int(child.effectiveWinId())
        self.assertFalse(is_own_top_level(child_hwnd))
        self.assertEqual(native.find_managed_caption(child_hwnd), (None, None))
        # 即使系统尚保留被隐藏窗口的 HWND，缓存也不应让消息继续命中。
        win.hide()
        self.app.processEvents()
        self.assertEqual(native.find_managed_caption(hwnd), (None, None))
        self.assertEqual(native.get_system_menu(win), (0, 0))
        print(f"NATIVE_CAPTION_RESULT hwnd={hwnd} max_hit={HTMAXBUTTON} menu={menu} "
              f"unmanaged_hwnd={other_hwnd} rejected_child={child_hwnd} visual_verified=False")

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
