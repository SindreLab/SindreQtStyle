"""在 Qt 离屏后端捕获相同布局。每一组在单独进程中运行。"""

import argparse
import json
from pathlib import Path

from design import NAMES, apply
from sindreqtstyle._qt import BINDING, BINDING_VERSION, PYQT5
from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtWidgets as W

if PYQT5:
    from PyQt5.QtTest import QTest
else:
    from PySide6.QtTest import QTest
from showcase import Page, ShowcaseWindow, init


def capture(name, mode, folder):
    C.QLocale.setDefault(C.QLocale("zh_CN"))
    app = W.QApplication([])
    init(app)
    apply(name, mode)
    app.setCursorFlashTime(0)
    w = ShowcaseWindow(name, mode)
    prefix = name + "-" + mode
    folder.mkdir(exist_ok=True, parents=True)
    # 图片保留设备像素，交互区域始终按窗口逻辑坐标记录。
    points = {
        "qt": C.qVersion(),
        "binding": BINDING,
        "binding_version": BINDING_VERSION,
        "qpa": app.platformName(),
        "dpr": w.devicePixelRatioF(),
        "font": app.font().family(),
    }

    def shot(key, target):
        QTest.qWait(185)
        if app.focusWidget() and key not in ("dialog", "menu"):
            app.focusWidget().clearFocus()
        QTest.qWait(220)
        pic = target.grab()
        path = folder / (prefix + "-" + key + ".png")
        if not pic.save(str(path)):
            raise OSError(path)
        print(key, pic.width(), pic.height())

    w.show()
    QTest.qWait(170)
    w.sync_navigation()
    w.sync_header()
    shot("settings", w)

    def bounds(b):
        point = b.mapTo(w, C.QPoint(0, 0))
        return [point.x(), point.y(), b.width(), b.height()]

    points["nav"] = [bounds(b) for b in w.nav_buttons]
    points["covers"] = [bounds(b[0]) for b in w.covers]
    points["modes"] = [bounds(w.modes.button(i)) for i in range(3)]
    w.go(Page.FILES)
    QTest.qWait(200)
    w.table.selectRow(2)
    shot("files", w)
    points["export"] = bounds(w.transfer)
    points["row"] = bounds(w.table.cellWidget(2, 4))
    w.show_file_menu(2, C.QPoint(590, 410))
    QTest.qWait(150)
    w.popup.setActiveAction(w.popup.actions()[1])
    shot("menu", w.popup)
    w.popup.close()
    QTest.qWait(100)
    w.export()
    QTest.qWait(180)
    w.export_dialog.sync()
    shot("dialog", w.export_dialog)
    w.export_dialog.reject()
    QTest.qWait(80)
    w.close()
    (folder / (prefix + ".json")).write_text(json.dumps(points))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("theme", choices=NAMES)
    parser.add_argument("mode", choices=("light", "dark"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    capture(args.theme, args.mode, args.folder)
