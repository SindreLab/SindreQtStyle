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
    from PySide6 import QtCore as C
    from PySide6 import QtWidgets as W
    from PySide6.QtTest import QTest
    from showcase import Example, init

    C.QLocale.setDefault(C.QLocale("zh_CN"))
    app = W.QApplication([])
    init(app)
    saved = app.styleSheet(), app.font()
    apply("premium", "light")
    w = Example("premium", "light")
    w.show()
    QTest.qWait(160)
    for i in (2, 0, 1):
        w.group.button(i).click()
        for m in (1, 0):
            w.modes.button(m).click()
            QTest.qWait(180)
            assert w.t.name == NAMES[i] and w.t.mode == ("dark" if m else "light")
            assert w.navs[0].height() == w.t.rh
            assert w.group.checkedId() == i
            assert w.save.isVisible() and w.save.width() >= 110
            assert w.save.mapTo(w, C.QPoint(0, w.save.height())).y() < w.height()
            assert w.rail.width() == w.t.side
            assert w.navs[4].isChecked()
            assert w.t["accent"].upper() == preset(w.t.name)[w.t.mode]["accent"]
    w.sgroup.button(1).click()
    assert w.t["accent"].upper() == "#704DE0"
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
    assert w.settings()[3] == 1
    w.navs[0].click()
    QTest.qWait(150)
    assert w.table.rowCount() == 10
    w.search.setText("pdf")
    assert w.table.rowCount() == 2
    w.search.clear()
    w.navs[2].click()
    assert w.table.rowCount() == 3
    w.pop(0, C.QPoint(540, 420))
    QTest.qWait(75)
    w.popup.actions()[1].trigger()
    w.popup.close()
    assert w.table.rowCount() == 2
    w.navs[5].click()
    QTest.qWait(150)
    assert w.exportwin.isVisible()
    w.exportwin.filename.clear()
    submit = next(b for b in w.exportwin.findChildren(W.QPushButton) if b.isDefault())
    assert not submit.isEnabled()
    w.exportwin.reject()
    QTest.qWait(100)
    w.close()
    QTest.qWait(120)
    apply("native")
    assert app.styleSheet() == saved[0] and app.font() == saved[1]
    print("OK", C.qVersion(), app.platformName(), w.devicePixelRatioF())
