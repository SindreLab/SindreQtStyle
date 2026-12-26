"""使用公开入口验证原生对话框、Dock 和可逆菜单，不使用网页模拟。"""
import importlib.util
import sys
import unittest
from time import monotonic

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QTimer, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QDialog, QDockWidget, QLabel, QMainWindow,
    QMessageBox, QToolButton, QVBoxLayout, QWidget,
)

from sindreqtstyle import get_titlebar, set_theme, set_titlebar

B = QMessageBox.StandardButton


class WindowSpecialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        set_theme("native")
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.close()
            window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        set_theme("native")

    def wait_state(self, predicate, description, timeout=3000):
        deadline = monotonic() + timeout / 1000
        while not predicate() and monotonic() < deadline:
            QTest.qWait(20)
        self.assertTrue(predicate(), f"{self.app.platformName()}: {description}")

    def create_box(self, explicit=True):
        dialog = QMessageBox()
        if explicit:
            dialog.setOption(QMessageBox.Option.DontUseNativeDialog)
        self.windows.append(dialog)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle("Document")
        dialog.setText("Keep editing?")
        dialog.setInformativeText("The current work is retained.")
        dialog.setDetailedText("Details line one\nDetails line two")
        dialog.setStandardButtons(B.Ok | B.Cancel)
        dialog.setDefaultButton(B.Ok)
        dialog.setEscapeButton(B.Cancel)
        return dialog

    def test_widget_messagebox_default_escape_icon_and_details(self):
        set_theme("modern", animation="none")
        box = self.create_box()
        originals = list(box.buttons())
        default, cancel = box.defaultButton(), box.escapeButton()
        box.show()
        self.wait_state(lambda: get_titlebar(box) is not None and box.isVisible(), "widget dialog decoration missing")
        self.app.processEvents()
        bar = get_titlebar(box)
        self.assertEqual(box.buttons(), originals)
        self.assertIs(box.defaultButton(), default)
        self.assertIs(box.escapeButton(), cancel)
        self.assertTrue(default.isDefault())
        self.assertEqual(box.icon(), QMessageBox.Icon.Question)
        self.assertFalse(box.iconPixmap().isNull())
        self.assertTrue(bar.controls["close"].accessibleName())
        self.assertEqual(bar.controls["close"].focusPolicy(), Qt.FocusPolicy.NoFocus)
        self.assertTrue(bar.controls["minimize"].isHidden())
        self.assertTrue(bar.controls["maximize"].isHidden())
        for button in originals:
            if button.isVisible():
                top = button.mapTo(box, QPoint()).y()
                self.assertGreaterEqual(top, bar.height())
                self.assertLessEqual(top + button.height(), box.height())
        details = next(b for b in originals if box.standardButton(b) == B.NoButton)
        old_height = box.height()
        QTest.mouseClick(details, Qt.MouseButton.LeftButton)
        self.wait_state(lambda: box.height() > old_height, "details expansion clipped")
        QTest.keyClick(box, Qt.Key.Key_Escape)
        self.wait_state(lambda: not box.isVisible(), "escape did not close dialog")
        self.assertEqual(box.result(), B.Cancel)
        self.assertIs(box.clickedButton(), cancel)

    def test_widget_messagebox_exec_return_and_titlebar_close(self):
        set_theme("studio", animation="none")
        for kind in ("return", "close"):
            box = self.create_box()
            observations = []

            def act():
                bar = get_titlebar(box)
                observations.append(bar is not None and box.isModal())
                if bar is None:
                    box.done(-999)
                elif kind == "return":
                    box.defaultButton().setFocus()
                    QTest.keyClick(box, Qt.Key.Key_Return)
                else:
                    QTest.mouseClick(bar.controls["close"], Qt.MouseButton.LeftButton)

            QTimer.singleShot(100, box, act)
            # 若系统不确认退出，结束本测试且以明确错误码判失败，避免 CI 卡死。
            QTimer.singleShot(3000, box, lambda: box.done(-999) if box.isVisible() else None)
            result = box.exec()
            self.assertEqual(observations, [True])
            expected = B.Ok if kind == "return" else B.Cancel
            self.assertEqual(result, expected)
            self.assertIs(box.clickedButton(), box.button(expected))

    def test_visible_modal_theme_restore_does_not_exit_exec(self):
        set_theme("modern")
        box = self.create_box()
        facts = []

        def turn_native():
            facts.append(get_titlebar(box) is not None)
            set_theme("native")
            facts.append(box.isVisible())
            QTimer.singleShot(40, box, lambda: box.button(B.Cancel).click())

        QTimer.singleShot(100, box, turn_native)
        QTimer.singleShot(3000, box, lambda: box.done(-999) if box.isVisible() else None)
        self.assertEqual(box.exec(), B.Cancel)
        self.assertEqual(facts, [True, True])
        self.wait_state(lambda: get_titlebar(box) is None, "hidden modal native frame not restored")
        self.assertFalse(box.windowFlags() & Qt.WindowType.FramelessWindowHint)

    def test_existing_visible_dialog_never_restarts_exec(self):
        dialog = QDialog()
        self.windows.append(dialog)
        QVBoxLayout(dialog).addWidget(QLabel("Unchanged modal"))
        facts = []

        def turn_theme():
            set_theme("studio")
            facts.extend([dialog.isVisible(), get_titlebar(dialog) is None])
            QTimer.singleShot(40, dialog, dialog.accept)

        QTimer.singleShot(100, dialog, turn_theme)
        QTimer.singleShot(3000, dialog, lambda: dialog.done(-999) if dialog.isVisible() else None)
        self.assertEqual(dialog.exec(), QDialog.DialogCode.Accepted)
        self.assertEqual(facts, [True, True])

    def test_dock_float_toggle_rejoin_and_custom_bar_identity(self):
        set_theme("premium", animation="none")
        host = QMainWindow()
        self.windows.append(host)
        host.resize(640, 480)
        host.setCentralWidget(QLabel("Model viewport"))
        for custom in (False, True):
            dock = QDockWidget("Properties", host)
            content = QLabel("FDI")
            dock.setWidget(content)
            special = QLabel("Host title") if custom else None
            if special is not None:
                dock.setTitleBarWidget(special)
            host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
            host.show()
            self.app.processEvents()
            self.assertIsNotNone(get_titlebar(host))
            original = dock.features()
            dock.setFloating(True)
            self.wait_state(dock.isFloating, "dock float failed")
            self.assertIs(dock.titleBarWidget(), special)
            self.assertIsNone(get_titlebar(dock))
            self.assertIs(dock.widget(), content)
            self.assertEqual(dock.features(), original)
            self.assertFalse(dock.findChildren(QWidget, "sindreWindowTitleBar"))
            dock.toggleViewAction().trigger()
            self.wait_state(lambda: not dock.isVisible(), "floating dock hide failed")
            dock.toggleViewAction().trigger()
            self.wait_state(dock.isVisible, "floating dock show failed")
            dock.setFloating(False)
            self.wait_state(lambda: not dock.isFloating(), "dock restore failed")
            self.assertEqual(host.dockWidgetArea(dock), Qt.DockWidgetArea.RightDockWidgetArea)
            self.assertIs(dock.titleBarWidget(), special)
            host.removeDockWidget(dock)
            dock.deleteLater()
            self.app.processEvents()
        set_theme("native")
        self.assertIsNone(get_titlebar(host))

    def test_menu_fusion_shared_actions_restore_and_order(self):
        set_theme("modern", animation="none")
        host = QMainWindow()
        self.windows.append(host)
        host.resize(640, 480)
        menu_bar = host.menuBar()
        menu_bar.setNativeMenuBar(False)
        file_menu = menu_bar.addMenu("&File")
        save = file_menu.addAction("Save")
        save.setShortcut(QKeySequence("Ctrl+Shift+S"))
        file_menu_owner = file_menu.parent()
        save_owner = save.parent()
        calls = []
        save.triggered.connect(lambda: calls.append("save"))
        host.show()
        self.app.processEvents()
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        mirror = bar.add_menu_bar(menu_bar)
        self.assertIs(bar.add_menu_bar(menu_bar), mirror)
        self.assertTrue(menu_bar.isHidden())
        self.assertEqual(mirror.actions(), menu_bar.actions())
        added = menu_bar.addMenu("Edit")
        self.assertEqual(mirror.actions(), menu_bar.actions())
        menu_bar.removeAction(added.menuAction())
        self.assertEqual(mirror.actions(), menu_bar.actions())
        file_menu.menuAction().setText("Documents")
        self.assertEqual(mirror.actions()[0].text(), "Documents")
        save.trigger()
        self.assertEqual(calls, ["save"])
        self.assertIs(file_menu.parent(), file_menu_owner)
        self.assertIs(save.parent(), save_owner)
        self.assertEqual(save.shortcut(), QKeySequence("Ctrl+Shift+S"))
        set_theme("native")
        self.app.processEvents()
        self.assertIs(host.menuBar(), menu_bar)
        self.assertFalse(menu_bar.isHidden())
        self.assertIs(file_menu.parent(), file_menu_owner)
        self.assertIs(save.parent(), save_owner)
        save.trigger()
        self.assertEqual(calls, ["save", "save"])

    def test_late_native_widget_released_then_restore_frame(self):
        set_theme("studio", animation="none")
        host = QMainWindow()
        self.windows.append(host)
        root = QWidget()
        layout = QVBoxLayout(root)
        host.setCentralWidget(root)
        host.show()
        self.app.processEvents()
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        surface = QWidget(root)
        surface.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        layout.addWidget(surface)
        surface.show()
        self.app.processEvents()
        handle = int(host.winId())
        set_theme("native")
        self.app.processEvents()
        self.assertIs(get_titlebar(host), bar)
        self.assertEqual(int(host.winId()), handle)
        # 即使父级留下 WA_NativeWindow 等 Qt 的动态传播属性，只有真实活跃子表面
        # 仍在时才保护它。这里移除整个包含原生子表面的组件树。
        subtree = host.takeCentralWidget()
        subtree.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.wait_state(lambda: get_titlebar(host) is None, "native frame restoration not retried")
        self.assertTrue(host.isVisible())
        self.assertFalse(host.windowFlags() & Qt.WindowType.FramelessWindowHint)

    @unittest.skipUnless(importlib.util.find_spec("vtkmodules"), "optional real VTK widget")
    def test_late_vtk_widget_preserved_until_actual_destruction(self):
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        set_theme("modern", animation="none")
        host = QMainWindow()
        self.windows.append(host)
        host.show()
        self.app.processEvents()
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        view = QVTKRenderWindowInteractor(host)
        host.setCentralWidget(view)
        view.show()
        self.app.processEvents()
        handle, render_window = int(host.winId()), view.GetRenderWindow()
        set_theme("native")
        self.app.processEvents()
        self.assertIs(get_titlebar(host), bar)
        self.assertEqual(int(host.winId()), handle)
        self.assertIs(view.GetRenderWindow(), render_window)
        old = host.takeCentralWidget()
        old.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.wait_state(lambda: get_titlebar(host) is None, "safe VTK destruction did not resume native restore")
        self.assertTrue(host.isVisible())

    def test_effect_status_keeps_request_distinct_from_evidence(self):
        set_theme("premium", material="glass", animation="none")
        host = QMainWindow()
        self.windows.append(host)
        host.show()
        self.app.processEvents()
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        status = bar.get_window_effects()
        # Glass 是 Qt 样式，不等于向系统请求 Mica。诊断无原生副作用。
        self.assertEqual(status["requested_backdrop"], "none")
        self.assertFalse(status["visual_verified"])
        set_theme("premium", material="glass", backdrop="mica")
        self.assertIs(get_titlebar(host), bar)
        status = bar.get_window_effects()
        self.assertEqual(status["requested_backdrop"], "mica")
        self.assertFalse(status["visual_verified"])
        if self.app.platformName() != "windows":
            self.assertEqual(status["backdrop"], "unsupported")
            self.assertEqual(status["resolved_backdrop"], "none")
        status["requested_backdrop"] = "tampered"
        self.assertEqual(bar.get_window_effects()["requested_backdrop"], "mica")
        set_theme("premium", backdrop="none")
        self.assertEqual(bar.get_window_effects()["requested_backdrop"], "none")

    def test_system_shadow_requires_explicit_exclusive_window(self):
        set_theme("modern", animation="none")
        from sindreqtstyle.window.platform.material import current_handle
        host = QMainWindow()
        self.windows.append(host)
        host.setWindowTitle("Exclusive system shadow acceptance")
        host.resize(640, 480)
        host.show()
        self.app.processEvents()
        self.wait_state(lambda: host.isVisible() and host.windowHandle() is not None
                        and host.windowHandle().isExposed(), "dedicated host did not become visible and exposed")
        if self.app.platformName() == "windows":
            self.wait_state(lambda: current_handle(host) != 0, "dedicated host did not receive a native HWND")
        hwnd_before = current_handle(host)
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        self.assertIs(bar.parentWidget(), host)
        self.assertIs(bar.get_effect_host(), host)
        self.assertIs(bar.window_effects.window, host)
        initial = bar.get_window_effects()
        self.assertFalse(initial["owns_frame"])
        self.assertFalse(initial["explicit_system_shadow"])
        self.assertNotEqual(initial["shadow"], "frame-extended")
        with self.assertRaises(ValueError):
            bar.set_system_shadow(True)
        self.assertFalse(bar.get_window_effects()["owns_frame"])
        # 本测试新建的独立 Qt HWND 没有业务方 DWM 扩展边距写入者。
        status = bar.set_system_shadow(True, owns_frame=True)
        self.assertTrue(status["explicit_system_shadow"])
        self.assertFalse(status["visual_verified"])
        if self.app.platformName() == "windows":
            actual_hwnd = current_handle(host)
            self.assertEqual(actual_hwnd, hwnd_before, "ownership cannot cross a rebuilt native handle")
            self.assertTrue(status["owns_frame"], f"visible={host.isVisible()}, exposed={host.windowHandle().isExposed()}, "
                            f"host_hwnd={actual_hwnd}, parent_same={bar.get_effect_host() is host}, status={status!r}")
            self.assertEqual(bar.system_shadow_handle, actual_hwnd)
            self.assertIn(status["shadow"], ("frame-extended", "unsupported", "failed"))
            if status["shadow"] == "frame-extended":
                self.assertGreaterEqual(status["native_results"]["extend_frame"], 0)
                self.assertTrue(bar.window_effects.frame_applied)
        else:
            self.assertFalse(status["owns_frame"])
            self.assertEqual(status["shadow"], "unsupported")
        # 关闭时还原该 HWND 独占事务；显式主题其他选项继续可用。
        after = bar.set_system_shadow(False)
        self.assertFalse(after["owns_frame"])
        self.assertFalse(after["explicit_system_shadow"])
        self.assertFalse(bar.window_effects.frame_applied)
        self.assertNotEqual(after["shadow"], "frame-extended")
        bar.set_system_shadow(True, owns_frame=True)
        effects = bar.window_effects
        set_theme("native")
        self.assertIsNone(get_titlebar(host))
        self.assertFalse(effects.frame_applied)

    @unittest.skipUnless(sys.platform == "win32", "requires real Windows HWND")
    def test_real_exposed_qwindow_handle_and_hidden_restore(self):
        """真实平台正控，同时强制 QWidget 查询为零以稳定覆盖实测 fallback 分支。"""
        if self.app.platformName() != "windows":
            self.skipTest("requires native Windows QPA")
        from sindreqtstyle.window.platform.material import (
            DwmApi, DWMWA_SYSTEMBACKDROP_TYPE, MIN_BACKDROP_BUILD,
            current_handle, is_own_top_level,
        )

        class FallbackHost(QMainWindow):
            def internalWinId(self):
                return 0  # 仅控制 Python 的查询分支；真实 Qt QWindow 和 HWND 不作模拟。

        set_theme("modern", animation="none")
        host = FallbackHost()
        self.windows.append(host)
        host.setWindowTitle("Existing exposed HWND")
        host.resize(640, 480)
        child = QLabel("Native handle test", host)
        host.setCentralWidget(child)
        initial_native = host.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.assertEqual(current_handle(host), 0)
        self.assertEqual(current_handle(child), 0)
        before_window = host.windowHandle()
        self.assertTrue(before_window is None or not before_window.isExposed())
        self.assertEqual(host.testAttribute(Qt.WidgetAttribute.WA_NativeWindow), initial_native)
        host.show()
        self.wait_state(lambda: host.isVisible() and host.windowHandle() is not None
                        and host.windowHandle().isExposed(), "fallback host did not actually expose")
        exposed = host.windowHandle()
        hwnd = current_handle(host)
        self.assertNotEqual(hwnd, 0)
        self.assertTrue(is_own_top_level(hwnd))
        self.assertEqual(hwnd, int(exposed.winId()))  # 该 QWindow 已真实 expose。
        self.assertEqual(host.internalWinId(), 0)
        self.assertEqual(current_handle(child), 0)
        self.assertIs(host.windowHandle(), exposed)
        after_native = host.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.assertEqual(current_handle(host), hwnd)
        self.assertEqual(host.testAttribute(Qt.WidgetAttribute.WA_NativeWindow), after_native)
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        effects = bar.window_effects
        api = DwmApi()
        baseline_hr, baseline = (api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
                                 if api.build >= MIN_BACKDROP_BUILD else (None, None))
        set_theme("modern", backdrop="mica", animation="none")
        result = bar.set_system_shadow(True, owns_frame=True)
        self.assertTrue(result["owns_frame"])
        self.assertFalse(result["visual_verified"])
        frame_applied = result["shadow"] == "frame-extended"
        backdrop_applied = result["backdrop"] == "applied"
        if frame_applied:
            self.assertGreaterEqual(result["native_results"]["extend_frame"], 0)
        if backdrop_applied:
            self.assertGreaterEqual(baseline_hr, 0)
            hr, value = api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
            self.assertGreaterEqual(hr, 0)
            self.assertEqual(value, 2)
        host.hide()
        self.wait_state(lambda: not host.isVisible() and not exposed.isExposed(), "window did not hide")
        self.assertEqual(current_handle(host), 0)  # 隐藏 fallback 不许调用 QWindow.winId。
        self.assertIs(host.windowHandle(), exposed)
        if frame_applied or backdrop_applied:
            self.assertEqual(effects.known_handle(), hwnd)
        set_theme("native")
        self.assertIsNone(get_titlebar(host))
        restored = effects.get_status()
        if frame_applied:
            self.assertGreaterEqual(restored["native_results"].get("restore_frame", -1), 0, restored)
        if backdrop_applied and baseline != 2:
            self.assertGreaterEqual(restored["native_results"].get("restore_verify", -1), 0, restored)
        self.assertFalse(effects.frame_applied)
        self.assertIsNone(effects.backdrop_applied)
        host.show()
        self.wait_state(lambda: host.isVisible() and host.windowHandle() is not None
                        and host.windowHandle().isExposed(), "restored native host did not expose")
        actual = current_handle(host)
        self.assertTrue(is_own_top_level(actual))
        if backdrop_applied and actual == hwnd:
            hr, value = api.get(actual, DWMWA_SYSTEMBACKDROP_TYPE)
            self.assertGreaterEqual(hr, 0)
            self.assertEqual(value, baseline)
        import json
        print(json.dumps({"case": "real-qwindow-fallback-hidden-restore",
                          "before_hwnd": hwnd, "after_hwnd": actual,
                          "apply": result, "restore": restored}, ensure_ascii=True))

    @unittest.skipUnless(sys.platform == "win32", "requires real Windows QWindow lifetime")
    def test_exposed_future_window_system_request_and_surface_destruction(self):
        if self.app.platformName() != "windows":
            self.skipTest("requires native Windows QPA")
        from sindreqtstyle.window.platform.material import current_handle

        class FallbackHost(QMainWindow):
            def internalWinId(self):
                return 0

        set_theme("premium", backdrop="mica", animation="none")
        host = FallbackHost()
        self.windows.append(host)
        host.resize(640, 480)
        host.show()
        self.wait_state(lambda: host.windowHandle() is not None and host.windowHandle().isExposed(),
                        "future window never exposed")
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        self.wait_state(lambda: bar.get_window_effects()["backend"] == "dwm",
                        "after-expose automatic DWM request never reached the native backend")
        self.assertEqual(bar.get_window_effects()["requested_backdrop"], "mica")
        self.assertNotEqual(current_handle(host), 0)
        bar.set_system_shadow(True, owns_frame=True)
        self.assertTrue(bar.get_window_effects()["owns_frame"])
        surface = host.windowHandle()
        effects = bar.window_effects
        surface.destroy()
        self.app.processEvents()
        self.assertEqual(current_handle(host), 0)
        self.assertEqual(effects.known_handle(), 0)
        self.assertFalse(effects.frame_applied)
        self.assertFalse(bar.get_window_effects()["owns_frame"])
        # 不会因为 Windows 重用 HWND 数值让旧独占授权出现在新窗口。
        host.hide()
        host.show()
        self.wait_state(lambda: host.windowHandle() is not None and host.windowHandle().isExposed(),
                        "recreated window did not expose")
        self.assertNotEqual(current_handle(host), 0)
        self.assertFalse(bar.get_window_effects()["owns_frame"])
        self.assertFalse(effects.frame_applied)
        set_theme("native")
        self.app.processEvents()

    def test_corner_control_and_explicit_exclusion(self):
        set_theme("modern")
        host = QMainWindow()
        self.windows.append(host)
        menu = host.menuBar()
        menu.setNativeMenuBar(False)
        button = QToolButton()
        menu.setCornerWidget(button, Qt.Corner.TopRightCorner)
        host.show()
        self.app.processEvents()
        bar = get_titlebar(host)
        self.assertIsNotNone(bar)
        with self.assertRaises(ValueError):
            bar.add_menu_bar(menu)
        self.assertIs(menu.cornerWidget(Qt.Corner.TopRightCorner), button)
        set_titlebar(host, False)
        box = self.create_box()
        set_titlebar(box, False)
        box.show()
        self.app.processEvents()
        self.assertIsNone(get_titlebar(box))
        self.assertEqual(box.options(), QMessageBox.Option.DontUseNativeDialog)
        box.button(B.Cancel).click()


if __name__ == "__main__":
    unittest.main()
