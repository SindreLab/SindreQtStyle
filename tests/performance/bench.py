"""真实 Widgets 性能基线：在同一 QPA 会话比较 Native 和主题，并保留原始计量。"""

import argparse
import gc
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import time

import psutil
import PySide6
from PySide6 import QtCore, QtGui, QtWidgets
import shiboken6


def pump(app):
    app.processEvents()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    app.processEvents()


def idle(app, seconds):
    """事件循环自然休眠，仅创建一枚本地、单发的停止闹钟。"""
    loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(round(seconds * 1000), loop.quit)
    t0, c0 = time.perf_counter(), time.process_time()
    loop.exec()
    elapsed = time.perf_counter() - t0
    return round(100 * (time.process_time() - c0) / elapsed, 4)


def p95(values):
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def fixture():
    window = QtWidgets.QMainWindow()
    panel = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(panel)
    for cls in (QtWidgets.QLineEdit, QtWidgets.QPushButton, QtWidgets.QCheckBox,
                QtWidgets.QComboBox, QtWidgets.QSlider, QtWidgets.QProgressBar):
        layout.addWidget(cls())
    tree = QtWidgets.QTreeWidget()
    tree.setHeaderLabels(["资源", "类型"])
    for index in range(32):
        QtWidgets.QTreeWidgetItem(tree, [f"模型 {index:02d}", "网格"])
    layout.addWidget(tree)
    window.setCentralWidget(panel)
    dock = QtWidgets.QDockWidget("检查器", window)
    dock.setWidget(QtWidgets.QPlainTextEdit("选择一个模型查看参数。"))
    window.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, dock)
    window.resize(960, 640)
    return window


def benchmark(args):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    if os.environ.get("EXPECT_QPA") and app.platformName() != os.environ["EXPECT_QPA"]:
        raise RuntimeError(f"实际 QPA {app.platformName()} 与要求不符")
    screen = app.primaryScreen()
    env = {"platform": platform.system(), "os_release": platform.release(),
           "machine": platform.machine(), "python": platform.python_version(),
           "pyside": PySide6.__version__, "qt": QtCore.qVersion(),
           "qpa": app.platformName(), "screen_dpr": screen.devicePixelRatio(),
           "logical_screen": [screen.size().width(), screen.size().height()],
           "commit": os.environ.get("GITHUB_SHA")}
    process = psutil.Process()
    window = fixture()
    window.show()
    pump(app)
    native_rss = process.memory_info().rss
    native_cpu = [idle(app, args.idle) for _ in range(args.idle_samples)]
    t0 = time.perf_counter()
    import sindreqtstyle as style
    import_ms = (time.perf_counter() - t0) * 1000
    def switch(name):
        t1 = time.perf_counter()
        style.set_theme(name, mode="light")
        pump(app)
        window.repaint()
        pump(app)
        return (time.perf_counter() - t1) * 1000
    first = switch("modern")
    themed_rss = process.memory_info().rss
    # 等待有限进入动效结束，避免把运行中的动画误算作空闲。
    idle(app, 0.3)
    themed_cpu = [idle(app, args.idle) for _ in range(args.idle_samples)]
    variants = ["premium", "studio", "modern"]
    switch_measurements = [switch(variants[n % 3]) for n in range(args.samples)]
    previous = style.get_theme()["theme"]
    switch_rss = []
    every = max(1, args.cycles // 10)
    for n in range(args.cycles):
        target = variants[(n + args.samples) % 3]
        assert previous != target, "没有真正切换主题"
        switch(target)
        previous = style.get_theme()["theme"]
        assert previous == target
        if n == args.cycles-1 or (n+1) % every == 0:
            gc.collect()
            switch_rss.append([n+1, process.memory_info().rss])
    live = []
    closed_rss = []
    for n in range(args.cycles):
        transient = QtWidgets.QDialog(window)
        transient.setWindowTitle("瞬时窗口")
        QtWidgets.QVBoxLayout(transient).addWidget(QtWidgets.QLabel("验收"))
        transient.show()
        pump(app)
        transient.close()
        transient.deleteLater()
        pump(app)
        if shiboken6.isValid(transient):
            live.append(n+1)
        del transient
        if n == args.cycles-1 or (n+1) % every == 0:
            gc.collect()
            closed_rss.append([n+1, process.memory_info().rss])
    window.close()
    style.set_theme("native")
    pump(app)
    cpu_delta = statistics.median(themed_cpu) - statistics.median(native_cpu)
    mem_delta = (themed_rss-native_rss)/1_000_000
    checks = {"cold_theme_under_200ms": first <= 200,
              "switch_p95_under_150ms": p95(switch_measurements) <= 150,
              "idle_cpu_delta_under_1pp": cpu_delta <= 1,
              "rss_delta_under_30MB": mem_delta <= 30,
              "all_transients_destroyed": not live,
              "stability_1000_each": (args.cycles >= 1000 and not live)}
    report = {"environment": env, "scope": "real Qt client widgets, not native compositor UX certification",
              "checks": checks, "import_ms": round(import_ms, 3), "cold_first_set_and_paint_ms": round(first, 3),
              "warm_switch_raw_ms": [round(v,3) for v in switch_measurements],
              "warm_switch_p95_ms": round(p95(switch_measurements), 3),
              "idle_seconds_per_sample": args.idle, "idle_native_cpu_pct": native_cpu,
              "idle_theme_cpu_pct": themed_cpu, "median_idle_cpu_delta_pp": round(cpu_delta, 4),
              "rss_native_bytes": native_rss, "rss_after_first_theme_bytes": themed_rss,
              "rss_delta_MB": round(mem_delta, 3), "cycles_each": args.cycles,
              "sampled_switch_rss_bytes": switch_rss, "sampled_dispose_rss_bytes": closed_rss,
              "undisposed_window_numbers": live, "leak_claim": "review growth after warmup; no blanket pass",
              "vtk": {"status":"not_measured", "reason":"dedicated real GPU run required"}}
    if args.vtk:
        from bench_vtk import device_evidence, measure_vtk
        report["vtk"] = measure_vtk(app, style)
        qualification = device_evidence(report["vtk"])
        report["vtk"].update(qualification)
        # --enforce --vtk 只能签本次驱动标识的目标型号和数值，不签物理机器或两卡矩阵。
        checks["vtk_reported_target_model_scene_under_3pct"] = qualification["reported_model_numeric_target_met"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cycles", type=int, default=1000)
    parser.add_argument("--samples", type=int, default=21)
    parser.add_argument("--idle", type=float, default=5)
    parser.add_argument("--idle-samples", type=int, default=3)
    parser.add_argument("--vtk", action="store_true", help="同窗口原生/主题交替做真实可选 VTK 测量")
    parser.add_argument("--enforce", action="store_true", help="已测本机门槛失败时返回非零")
    args = parser.parse_args()
    if min(args.samples, args.cycles, args.idle_samples) < 1 or args.idle <= 0:
        parser.error("次数与时长必须为正")
    report = benchmark(args)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return int(args.enforce and not all(report["checks"].values()))


if __name__ == "__main__":
    sys.exit(main())
