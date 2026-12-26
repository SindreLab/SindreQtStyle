"""主题编辑器不隐式捕获已解析预设，也不得提交 toolbar 上的草稿。"""

from PySide6 import QtCore as C, QtWidgets as W

from sindreqtstyle import get_theme, set_theme, show_gallery, show_theme_editor
from sindreqtstyle.theme.manager import current_request


def test_mode_retains_explicit_override_but_not_unsubmitted_draft():
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("modern", mode="light", accent="#123456", density="compact", titlebar=False, backdrop="mica")
    win = show_gallery()
    try:
        assert win.editor.accent.text() == "#123456"
        win.editor.accent.setText("not-a-color")
        win.mode.setCurrentIndex(win.mode.findData("dark"))
        assert get_theme()["resolved_mode"] == "dark"
        assert get_theme()["accent"] == "#123456"
        assert current_request()["density"] == "compact"
        assert not current_request()["titlebar"]
        assert win.editor.fields["backdrop"].currentData() == "mica"
        assert current_request()["backdrop"] == "mica"
        win.editor.fields["density"].setCurrentIndex(win.editor.fields["density"].findData("normal"))
        win.editor.apply()
        assert current_request()["density"] == "normal" and current_request()["backdrop"] == "mica"
        assert win.editor.accent.text() == "#123456"
        assert win.mode.currentData() == "dark"
        # 恢复测量前已提交请求，而不是将字体/品牌色默认值变成显式配置。
        before = current_request()
        win.editor.accent.setText("#FFFFFF")
        win.benchmark()
        assert current_request() == before
        assert win.editor.accent.text() == "#123456"
    finally:
        win.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_implicit_default_reresolves_and_editors_reflect_applied_request():
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("modern", mode="light")
    win = show_gallery()
    editor = win.open_editor()
    detached = show_theme_editor()
    try:
        old = get_theme()["accent"]
        assert win.editor.accent.text() == editor.accent.text() == detached.accent.text() == ""
        win.mode.setCurrentIndex(win.mode.findData("dark"))
        assert get_theme()["resolved_mode"] == "dark" and get_theme()["accent"] != old
        assert current_request().get("accent") is None
        assert editor.fields["mode"].currentData() == "dark"
        editor.accent.setText("#654321")
        editor.apply()
        assert get_theme()["accent"] == "#654321"
        assert win.editor.accent.text() == "#654321"
        assert editor.accent.text() == detached.accent.text() == "#654321"
        assert detached.fields["mode"].currentData() == "dark"
        # 独立入口在提交后也重新读取实际请求，清空草稿就恢复预设色。
        detached.accent.clear()
        detached.apply()
        assert current_request().get("accent") is None
        assert detached.accent.text() == ""
    finally:
        detached.close()
        win.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_custom_theme_compare_passes_only_selected_registered_preset():
    """用实际 QProcess 复现 add_theme 只在父进程注册的情况。"""
    from copy import deepcopy
    import time
    from PySide6.QtTest import QTest
    from sindreqtstyle import add_theme
    from sindreqtstyle.theme.tokens import presets

    app = W.QApplication.instance() or W.QApplication([])
    config = deepcopy(presets()["modern"])
    config["name"] = "gallery-compare-custom"
    config["light"]["accent"] = "#146B92"
    add_theme(config["name"], config, replace=True)
    set_theme(config["name"], mode="light")
    win = show_gallery()
    try:
        app.processEvents()
        win.editor.accent.setText("not yet applied")
        before = current_request()
        win.compare()
        deadline = time.monotonic() + 30
        while win._comparison is not None and time.monotonic() < deadline:
            QTest.qWait(50)
        assert win._comparison is None
        dialogs = [d for d in win._windows if "原生与当前样式" in d.windowTitle()]
        assert len(dialogs) == 1
        assert current_request() == before and get_theme()["accent"] == "#146B92"
    finally:
        win.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)
