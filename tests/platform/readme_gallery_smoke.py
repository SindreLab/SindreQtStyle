"""按 README 的公开 show_gallery() 入口启动真实 Qt 事件循环，保存一张源安装证据。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback

import PySide6
from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

from sindreqtstyle import get_theme, show_gallery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--embedded", action="store_true", help="额外测试已有 QApplication 的嵌入入口")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)

    def capture():
        app = QtWidgets.QApplication.instance()
        try:
            assert sys.version_info[:2] == (3, 12)
            assert app.platformName() == os.environ.get("EXPECT_QPA", app.platformName())
            assert QtCore.QThread.currentThread() == app.thread()
            windows = [widget for widget in app.topLevelWidgets()
                       if isinstance(widget, QtWidgets.QMainWindow)
                       and widget.isVisible() and "SindreQtStyle" in widget.windowTitle()]
            assert len(windows) == 1, "未找到实际 Gallery 顶层窗口"
            window = windows[0]
            assert window.isVisible() and window.windowHandle() is not None
            assert QTest.qWaitForWindowExposed(window, 5000), "Gallery 原生窗口没有显示"
            if args.embedded:
                assert get_theme()["theme"] == "native"
                # 嵌入模式保留宿主外观；另验已显示窗口的一行主题 API。
                from sindreqtstyle import set_theme

                set_theme("modern")
                app.processEvents()
            assert get_theme()["theme"] == "modern" and window.isVisible()
            frame = window.grab()
            picture = args.output / "gallery.png"
            assert not frame.isNull() and frame.save(str(picture), "PNG")
            evidence = {"entry": "sindreqtstyle.show_gallery",
                        "startup": "embedded" if args.embedded else "standalone public entry",
                        "install": "uv sync --locked --python 3.12" if os.environ.get("QTSTYLE_README_LOCKED_SYNC") == "1" else "not asserted by this probe",
                        "python": sys.version.split()[0], "pyside": PySide6.__version__,
                        "qt": QtCore.qVersion(), "qpa": app.platformName(),
                        "pr_head": os.environ.get("QTSTYLE_HEAD_SHA"), "checkout_sha": os.environ.get("GITHUB_SHA"),
                        "theme": get_theme()["theme"], "pixels": [frame.width(), frame.height()],
                        "sha256": hashlib.sha256(picture.read_bytes()).hexdigest()}
            (args.output / "manifest.json").write_text(
                json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(evidence, ensure_ascii=False))
        except Exception:
            traceback.print_exc()
            app.exit(1)
            return
        app.exit(0)

    if args.embedded:
        app = QtWidgets.QApplication([])
        window = show_gallery()
        assert isinstance(window, QtWidgets.QMainWindow)
        QtCore.QTimer.singleShot(100, app, capture)
        return app.exec()

    class Probe(QtCore.QObject):
        """测试对象在主线程等待真实顶层窗口；不修改被测 API。"""

        @QtCore.Slot()
        def observe(self):
            app = QtWidgets.QApplication.instance()
            if any(isinstance(w, QtWidgets.QMainWindow) and w.isVisible()
                   for w in app.topLevelWidgets()):
                capture()
            else:
                QtCore.QTimer.singleShot(40, self, self.observe)

    # 保留 QObject 直到用户入口返回，避免线程退出时 Python 提前销毁绑定对象。
    observers = []

    def wait_for_application():
        # 不替换 API、QApplication 构造器或 Gallery。裸 show_gallery 创建并拥有
        # Qt 事件循环；只由测试线程等待它出现，最后用 Qt 原生 queued slot
        # 调回 GUI 线程。观察线程自身没有 Qt timer/event dispatcher。
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            app = QtWidgets.QApplication.instance()
            if isinstance(app, QtWidgets.QApplication):
                try:
                    gui_thread = app.thread()
                    probe = Probe()
                    probe.moveToThread(gui_thread)
                    assert probe.thread() == gui_thread
                    observers.append(probe)
                    if not QtCore.QMetaObject.invokeMethod(probe, "observe", QtCore.Qt.ConnectionType.QueuedConnection):
                        raise RuntimeError("未能调度 Qt 主线程观察方法")
                    return
                except RuntimeError:
                    pass  # 构造时尚未初始化 QObject 包装，下一次再试。
            time.sleep(.02)
        print("没有获得 show_gallery() 自建的 QApplication", file=sys.stderr, flush=True)

    observer = threading.Thread(target=wait_for_application, daemon=True)
    observer.start()
    result = show_gallery()
    assert isinstance(result, int)
    return result


if __name__ == "__main__":
    sys.exit(main())
