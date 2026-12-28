"""实际 QApplication/工作台交互；无窗口管理器时不声称覆盖平台原生行为。"""

from sindreqtstyle._qt import PYQT5, QtCore as C, QtWidgets as W

from sindreqtstyle import get_theme, set_theme, show_gallery, show_theme_editor
from sindreqtstyle.widgets import CommandPalette, RangeSlider, SegmentedControl, Switch


def test_gallery_edit_record_and_restore():
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("modern", mode="light")
    win = show_gallery()
    assert isinstance(win, W.QMainWindow)
    app.processEvents()
    assert win.isVisible()
    assert win.pages.count() == 6
    before = win.records.rowCount()
    win.record_inspection()
    assert win.records.rowCount() == before + 1
    win.nav.setCurrentRow(2)
    assert win.pages.currentIndex() == 2
    editor = show_theme_editor()
    editor.fields["theme"].setCurrentIndex(editor.fields["theme"].findData("premium"))
    editor.fields["mode"].setCurrentIndex(editor.fields["mode"].findData("dark"))
    editor.accent.setText("#516BA1")
    editor.apply()
    assert get_theme()["theme"] == "premium"
    assert get_theme()["resolved_mode"] == "dark"
    assert get_theme()["accent"].lower() == "#516ba1"
    editor.accent.setText("invalid")
    editor.apply()
    assert "六位" in editor.note.text()
    assert get_theme()["accent"].lower() == "#516ba1"
    editor.native()
    assert get_theme()["theme"] == "native"
    win.close()
    editor.close()
    app.sendPostedEvents(None,C.QEvent.Type.DeferredDelete)


def test_optional_widgets_use_native_semantics():
    app = W.QApplication.instance() or W.QApplication([])
    switch = Switch("轮廓")
    assert isinstance(switch,W.QCheckBox)
    switch.click()
    assert switch.isChecked()
    bounds = RangeSlider(0, 25)
    bounds.set_values(-2,90)
    assert bounds.get_values() == (0,25)
    bounds.set_values(20,21)
    bounds.upper.setValue(8)
    assert bounds.get_values() == (8,8)
    tabs=SegmentedControl(["图纸","检验"])
    tabs.set_index(1)
    assert tabs.get_index()==1
    palette=CommandPalette(["打开图纸","关闭窗口"])
    palette.search.setText("图纸")
    assert palette.commands.currentItem().text()=="打开图纸"
    palette.search.setText("不存在")
    assert palette.commands.currentItem() is None
    palette.close()

def test_gallery_native_compare_in_child_process():
    """实际执行“原生对照”，确认两次独立渲染都返回且结果可导出。"""
    import time
    if PYQT5:
        from PyQt5.QtTest import QTest
    else:
        from PySide6.QtTest import QTest
    app=W.QApplication.instance() or W.QApplication([])
    set_theme("studio",mode="dark")
    window=show_gallery()
    window.resize(800,600)
    window.nav.setCurrentRow(4)
    tabs = window.indexed[4].findChild(W.QTabWidget)
    tabs.setCurrentIndex(1)
    app.processEvents()
    window.compare()
    assert window.nav.currentRow() == 4 and tabs.currentIndex() == 1
    deadline=time.monotonic()+30
    while window._comparison is not None and time.monotonic()<deadline:
        QTest.qWait(50)
    assert window._comparison is None
    dialogs=[dlg for dlg in window._windows if "原生与当前样式" in dlg.windowTitle()]
    assert len(dialogs)==1
    previews=[w.pixmap() for w in dialogs[0].findChildren(W.QLabel, "galleryRenderedComparison")
              if w.pixmap() is not None and not w.pixmap().isNull()]
    assert len(previews)==2
    assert previews[0].toImage()!=previews[1].toImage()
    assert get_theme()["theme"]=="studio"
    window.close()
    set_theme("native")
    app.sendPostedEvents(None,C.QEvent.Type.DeferredDelete)

