"""隔离热切换 RSS 上升：每种模式各用新进程，同一个普通 Qt 窗口、同一份 QSS/Palette。"""

import argparse
import gc
import json
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
import psutil
import shiboken6

from bench import fixture, pump


def run(kind, count, allocator_probe=False):
    import sindreqtstyle as style

    app = QtWidgets.QApplication([])
    window = fixture()
    window.show()
    pump(app)
    variants = ("modern", "premium", "studio")
    inputs = {}
    # 生成三套真实配置各一次后还原；绕开热循环内的主题库逻辑。
    for name in variants:
        style.set_theme(name, mode="light", titlebar=False, animation="none")
        pump(app)
        inputs[name] = (app.styleSheet(), QtGui.QPalette(app.palette()))
    style.set_theme("native")
    pump(app)
    process = psutil.Process()
    rows = []
    for i in range(count):
        name = variants[i % len(variants)]
        if kind in ("raw", "raw-qss", "raw-palette"):
            qss, palette = inputs[name]
            if kind != "raw-qss":
                app.setPalette(palette)
            if kind != "raw-palette":
                app.setStyleSheet(qss)
        elif kind == "disabled":
            style.set_theme(name, mode="light", titlebar=False, animation="none")
        else:
            style.set_theme(name, mode="light")
        pump(app)
        window.repaint()
        pump(app)
        if (i+1) % 100 == 0 or i + 1 == count:
            gc.collect()
            rows.append({"n": i+1, "rss": process.memory_info().rss,
                "qobjects": len(app.findChildren(QtCore.QObject)),
                "widgets": len(app.allWidgets()), "binding_wrappers": len(shiboken6.getAllValidWrappers())})
    result = {"mode":kind, "pyside_qt":QtCore.qVersion(), "qpa":app.platformName(), "measurements":rows}
    if allocator_probe:
        import ctypes
        import sys
        # 一次性调试：保留同一个窗口、主题和所有对象，只回收 glibc 的空闲页；
        # 主程序不使用 malloc_trim，此数据不作性能门槛或“无泄漏”证明。
        probe = getattr(ctypes.CDLL(None), "malloc_trim", None) if sys.platform.startswith("linux") else None
        if probe is None:
            result["allocator_probe"] = {"status":"unavailable"}
        else:
            probe.argtypes = [ctypes.c_size_t]
            probe.restype = ctypes.c_int
            before = process.memory_info().rss
            freed = probe(0)
            result["allocator_probe"] = {"status":"measured", "before":before,
                "after":process.memory_info().rss, "trim_reported":freed}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["full", "disabled", "raw", "raw-qss", "raw-palette"])
    p.add_argument("--cycles", type=int, default=2000)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--allocator-probe", action="store_true", help="仅 Linux/glibc：末尾执行一次独立诊断")
    a = p.parse_args()
    if a.cycles < 1:
        p.error("次数不能少于 1")
    a.output.write_text(json.dumps(run(a.mode, a.cycles, a.allocator_probe), indent=2) + "\n", encoding="utf-8")
