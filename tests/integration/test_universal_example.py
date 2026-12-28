"""在独立进程测试示例，隔离字体、区域设置和 QApplication 生命周期。"""

import os
import subprocess
import sys
from pathlib import Path


def test_universal_example(tmp_path):
    subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve())],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        cwd=tmp_path,
        timeout=60,
        check=True,
    )
    assert not list(tmp_path.iterdir())


if __name__ == "__main__":
    # 只引入示例，主题库由当前解释器的已安装包提供。
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "examples" / "universal")
    )
    import sindreqtstyle as ss
    from design import NAMES, apply, preset
    from sindreqtstyle._qt import PYQT5, QtCore as C, QtWidgets as W
    if PYQT5:
        from PyQt5.QtTest import QTest
    else:
        from PySide6.QtTest import QTest
    from showcase import Page, ShowcaseWindow, init

    C.QLocale.setDefault(C.QLocale("zh_CN"))
    app = W.QApplication([])
    init(app)
    saved = app.styleSheet(), app.font()
    apply("premium", "light")
    w = ShowcaseWindow("premium", "light")
    w.show()
    QTest.qWait(160)
    for i in (2, 0, 1):
        w.theme_buttons.button(i).click()
        for m in (1, 0):
            w.modes.button(m).click()
            QTest.qWait(180)
            assert w.theme.name == NAMES[i] and w.theme.mode == (
                "dark" if m else "light"
            )
            assert w.nav_buttons[Page.FILES].height() == w.theme.nav_height
            assert w.theme_buttons.checkedId() == i
            assert w.save.isVisible() and w.save.width() >= 110
            assert w.save.mapTo(w, C.QPoint(0, w.save.height())).y() < w.height()
            assert w.rail.width() == w.theme.sidebar_width
            assert w.nav_buttons[Page.APPEARANCE].isChecked()
            assert (
                w.theme["accent"].upper()
                == preset(w.theme.name)[w.theme.mode]["accent"]
            )
    w.accent_buttons.button(1).click()
    assert w.theme["accent"].upper() == "#704DE0"
    w.slider.setValue(120)
    assert w.percent.value() == 120
    w.toggle.click()
    assert ss.get_theme()["animation"] == "none"
    w.undo.click()
    assert w.settings() == ("premium", "light", 0, 0, 100, True)
    w.density.setCurrentIndex(1)
    w.save.click()
    w.reset.click()
    w.undo.click()
    assert w.settings().density_index == 1
    w.nav_buttons[Page.FILES].click()
    QTest.qWait(150)
    assert w.table.rowCount() == 10
    w.search.setText("pdf")
    assert w.table.rowCount() == 2
    w.search.clear()
    w.nav_buttons[Page.FAVORITES].click()
    assert w.table.rowCount() == 3
    w.show_file_menu(0, C.QPoint(540, 420))
    QTest.qWait(75)
    w.popup.actions()[1].trigger()
    w.popup.close()
    assert w.table.rowCount() == 2
    # 在筛选结果中操作文件，再从回收站还原，确保不会误用原始行号。
    w.nav_buttons[Page.FILES].click()
    w.search.setText("pdf")
    selected = w.visible_files[1]
    w.show_file_menu(1, C.QPoint(540, 420))
    w.popup.actions()[-1].trigger()
    w.popup.close()
    assert selected.deleted and w.table.rowCount() == 1
    w.nav_buttons[Page.TRASH].click()
    w.show_file_menu(w.visible_files.index(selected), C.QPoint(540, 420))
    w.popup.actions()[-1].trigger()
    w.popup.close()
    assert not selected.deleted and selected not in w.visible_files
    w.nav_buttons[Page.EXPORT].click()
    QTest.qWait(150)
    assert w.export_dialog.isVisible()
    w.export_dialog.filename.clear()
    submit = next(
        b for b in w.export_dialog.findChildren(W.QPushButton) if b.isDefault()
    )
    assert not submit.isEnabled()
    w.export_dialog.reject()
    QTest.qWait(100)
    w.close()
    QTest.qWait(120)
    apply("native")
    assert app.styleSheet() == saved[0] and app.font() == saved[1]
    print("OK", C.qVersion(), app.platformName(), w.devicePixelRatioF())
