"""实拍十二类 Qt 控件的四档交互时序：从真实事件发生后按墙钟取帧，绝不推进动画时钟。"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path

import PySide6
from PySide6.QtCore import (QAbstractAnimation, QCoreApplication, QEvent, QEventLoop, QPoint, QPointF,
                            QRect, Qt, QTimer, qVersion)
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QGridLayout, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QRadioButton, QSlider, QStyle, QStyleOptionSlider,
                               QTabBar, QToolButton, QVBoxLayout, QWidget)

from sindreqtstyle import get_titlebar, set_theme
from sindreqtstyle.animation import Feedback, get_motion_policy
from sindreqtstyle.widgets import Switch


def hover(app, widget, entered):
    """用 Qt 的原生事件传递路径，不移动真实桌面指针。"""
    if entered:
        xy = widget.rect().center()
        app.sendEvent(widget, QEnterEvent(QPointF(xy), QPointF(widget.mapTo(widget.window(), xy)),
                                          QPointF(widget.mapToGlobal(xy))))
    else:
        app.sendEvent(widget, QEvent(QEvent.Type.Leave))


def measure_idle(app, host, policy):
    """不以轮询测空闲；用一次性退出回调，在三段静止窗口实际量进程 CPU。"""
    values = []
    for _ in range(3):
        loop = QEventLoop()
        QTimer.singleShot(700, loop.quit)
        c, w = time.process_time_ns(), time.monotonic_ns()
        loop.exec()
        values.append(round(100 * (time.process_time_ns() - c) / (time.monotonic_ns() - w), 3))
    running = [anim.metaObject().className() for anim in host.findChildren(QAbstractAnimation)
               if anim.state() == QAbstractAnimation.State.Running]
    return {"window_seconds": .7, "process_cpu_percent": values, "median": statistics.median(values),
            "Sindre_running_animations": running, "Sindre_transient_layers": len(host.findChildren(Feedback)),
            "manager_active_timers": sum(t.isActive() for t in policy.findChildren(QTimer))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--revision", required=True, help="实际安装 wheel 的对应提交或工件标识")
    opts = ap.parse_args()
    opts.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    policy = get_motion_policy()
    m = {"revision": opts.revision, "platform": platform.platform(), "python": platform.python_version(),
         "Qt": qVersion(), "PySide": PySide6.__version__, "QPA": app.platformName(),
         "interaction": "QtTest and Qt Widgets events; widget.grab(); monotonic wall clock, no setCurrentTime",
         "reduced_motion": policy.reduced_motion(), "idle": {}, "runs": {}}
    if m["reduced_motion"]:
        raise RuntimeError("系统请求减少动效；保留系统设置，此机不用于采集开启态证据")
    host = QWidget()
    host.setWindowTitle("工作环境设置")
    host.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    grid = QGridLayout(host)
    button, tool = QPushButton("保存修改"), QToolButton()
    button.setProperty("sindreRole", "primary")
    tool.setText("缩放工具")
    check, radio = QCheckBox("显示参考线"), QRadioButton("几何排布")
    radio.setAutoExclusive(False)
    field, slider = QLineEdit("工作区名称"), QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    tabs, combo, progress = QTabBar(), QComboBox(), QProgressBar()
    for label in ("模型", "曲面"):
        tabs.addTab(label)
    combo.addItems(("跟随系统", "浅色", "深色"))
    toggle = Switch("展示标记")
    subjects = [button, tool, check, radio, field, slider, tabs, combo, progress, toggle]
    for i, widget in enumerate(subjects):
        widget.setFixedWidth(166)
        grid.addWidget(widget, i // 2, i % 2)
    host.resize(396, 300)
    host.show()
    dlg = QDialog(host)
    dlg.setWindowTitle("确认")
    dlg.resize(194, 84)
    body = QVBoxLayout(dlg)
    body.addWidget(QLabel("保留当前配置"))
    # 固定对话框位置，关闭前后截取的画面来自同一真实父窗口区域。
    dlg.move(host.mapToGlobal(QPoint(79, 91)))
    button_id = Qt.MouseButton.LeftButton
    stopped = QAbstractAnimation.State.Stopped
    native = {
        "Button":button, "ToolButton":tool, "CheckBox":check, "RadioButton":radio, "Input":field,
        "Slider":slider, "Tab":tabs, "ComboBox":combo, "ProgressBar":progress, "Dialog":dlg, "Switch":toggle}
    mode_results = m["runs"]
    for mode in ("subtle", "mechanical", "spring", "none"):
        set_theme("premium", mode="light", density="normal", animation=mode, titlebar=True)
        # 对 offscreen 平台，将焦点交给真实 Qt Widgets 顶层；不宣称 OS 前台键盘验证。
        host.activateWindow()
        app.processEvents()
        if app.activeWindow() is not host:
            QApplication.setActiveWindow(host)
        host.setFocus()
        app.processEvents()
        title = get_titlebar(host)
        if title is None:
            raise RuntimeError("本平台未安装主题标题栏，无法采集 12 类完整样本")
        native["TitleBar"] = title.controls["close"]
        m["DPR"] = host.devicePixelRatioF()
        settings = policy.get_policy()
        dst = opts.output / mode
        dst.mkdir(exist_ok=True)
        results = mode_results[mode] = {"duration": settings["duration_ms"],
                                        "easing": settings["easing"].type().name, "cases": {}}
        for name in ("Button","ToolButton","CheckBox","RadioButton","Input","Slider","Tab","ComboBox",
                     "ProgressBar","Dialog","TitleBar","Switch"):
            control = native[name]
            host.setFocus()
            if name == "CheckBox":
                check.setChecked(False)
            elif name == "RadioButton":
                radio.setChecked(False)
            elif name == "Switch":
                toggle.setChecked(False)
            elif name == "Tab":
                tabs.setCurrentIndex(0)
            elif name == "ProgressBar":
                progress.setValue(14)
            elif name == "Slider":
                slider.setValue(24)
            elif name in ("ToolButton","TitleBar"):
                QTest.mouseMove(host, QPoint(0,host.height()-1))
                hover(app, control, False)
            if dlg.isVisible():
                dlg.reject()
            QTest.qWait(270)
            def snap():
                if name == "Dialog" and not dlg.isVisible():
                    return host.grab(QRect(host.mapFromGlobal(dlg.pos()), dlg.size())).toImage()
                return control.grab().toImage()
            images = [(-1, None, snap())]
            t0 = time.perf_counter_ns()
            if name == "Button":
                QTest.mousePress(button, button_id, pos=button.rect().center())
            elif name == "ToolButton":
                QTest.mouseMove(tool,tool.rect().center())
            elif name == "CheckBox":
                QTest.keyClick(check, Qt.Key.Key_Space)
            elif name == "RadioButton":
                QTest.mouseClick(radio, button_id, pos=QPoint(8,radio.height()//2))
            elif name == "Input":
                field.setFocus(Qt.FocusReason.TabFocusReason)
            elif name == "Slider":
                opt = QStyleOptionSlider()
                slider.initStyleOption(opt)
                thumb = slider.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt,
                                                      QStyle.SubControl.SC_SliderHandle, slider).center()
                QTest.mousePress(slider,button_id,pos=thumb)
                QTest.mouseMove(slider,thumb+QPoint(55,0))
            elif name == "Tab":
                QTest.mouseClick(tabs,button_id,pos=tabs.tabRect(1).center())
            elif name == "ComboBox":
                combo.showPopup()
            elif name == "ProgressBar":
                progress.setValue(76)
            elif name == "Dialog":
                dlg.show()
            elif name == "TitleBar":
                hover(app,control,True)
            elif name == "Switch":
                QTest.keyClick(toggle,Qt.Key.Key_Space)
            case = {"frames": []}
            results["cases"][name] = case
            for sample in (0, 20, 42, 72, 100, 150, 222):
                while (dt := ((time.perf_counter_ns()-t0)/1e6)) < sample:
                    QTest.qWait(max(1, int(min(6, sample-dt))))
                app.processEvents()
                t = round((time.perf_counter_ns()-t0)/1e6, 2)
                layer = policy.existing(control)
                if name in ("TitleBar","Switch"):
                    anim = control.transition if name=="TitleBar" else toggle._slide
                    ph = {"active":anim.state()!=stopped, "value":round(control.level if name=="TitleBar"
                                                                      else toggle.position, 4)}
                else:
                    ph = {"active":bool(layer), "effect":layer.kind if layer else None,
                          "value":round(layer.phase,4) if layer else None}
                images.append((t, ph, snap()))
            # 保存前后业务值与弹窗可见性，防止仅靠不同像素认定业务交互已生效。
            case["native_state_after"] = {
                "Button":button.isDown, "ToolButton":tool.underMouse, "CheckBox":check.isChecked,
                "RadioButton":radio.isChecked, "Input":field.hasFocus, "Slider":slider.value,
                "Tab":tabs.currentIndex, "ComboBox":lambda:combo.view().isVisible(), "ProgressBar":progress.value,
                "Dialog":dlg.isVisible, "TitleBar":lambda:control.level, "Switch":toggle.isChecked}[name]()
            if name == "Button":
                QTest.mouseRelease(button,button_id,pos=button.rect().center())
            elif name == "Slider":
                QTest.mouseRelease(slider,button_id,pos=thumb+QPoint(55,0))
            elif name == "TitleBar":
                hover(app,control,False)
            elif name == "ComboBox":
                assert combo.view().grab().save(str(dst/"popup-open.png"))
                combo.hidePopup()
            elif name == "Dialog":
                dlg.accept()
            for index,(t,ph,img) in enumerate(images):
                filename = f"{name}-{index}.png"
                assert not img.isNull() and img.save(str(dst/filename))
                case["frames"].append({"ms":t,"phase":ph,"path":filename,
                                       "sha256":hashlib.sha256((dst/filename).read_bytes()).hexdigest()})
        host.setFocus()
        QTest.qWait(380)
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        m["idle"][mode] = measure_idle(app, host, policy)
    set_theme("native")
    host.setFocus()
    QTest.qWait(380)
    m["idle"]["native"] = measure_idle(app,host,policy)
    # 控件可操作、产生动态帧、主观观感是三个不同证据；关闭时 Qt 原生反馈仍须保留。
    for mode, run in mode_results.items():
        for case in run["cases"].values():
            post = case["frames"][1:]
            case["observed_animation"] = any(frame["phase"]["active"] for frame in post)
            case["distinct_post_event_frames"] = len({frame["sha256"] for frame in post})
        run["observed_active_count"] = sum(case["observed_animation"] for case in run["cases"].values())
    (opts.output/"manifest.json").write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({mode: run["observed_active_count"] for mode, run in mode_results.items()}))
    print(json.dumps(m["idle"],ensure_ascii=False))
    host.close()

if __name__ == "__main__":
    main()
