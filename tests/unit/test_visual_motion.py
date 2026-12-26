"""在真实 QApplication 中验证原创资源、状态反馈及清理；不依赖 pytest-qt。"""

import json
import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QColor, QEnterEvent, QFocusEvent, QIcon, QPalette
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QLineEdit, QProgressBar, QPushButton,
    QRadioButton, QSlider, QTabBar, QToolButton, QVBoxLayout, QWidget,
)

from shiboken6 import getCppPointer

from sindreqtstyle.animation import Feedback, MotionManager
from sindreqtstyle.icons import NAMES, get_icon


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


class TestPreference(QObject):
    """输入偏好的测试替身，不更改系统设置；真实平台值另测并写入 JUnit。"""
    __test__ = False

    def __init__(self, name, parent):
        super().__init__(parent)
        self.name = name

    def motionPreference(self):
        return SimpleNamespace(name=self.name)


def controlled_manager(app, name="NoPreference"):
    manager = MotionManager(app)
    manager.accessibility = TestPreference(name, manager)
    return manager


@pytest.fixture
def rig(qapp):
    host = QWidget()
    layout = QVBoxLayout(host)
    controls = [QPushButton("Apply"), QToolButton(), QCheckBox("Lock"), QRadioButton("Orbit"),
                QLineEdit("Name"), QSlider(Qt.Orientation.Horizontal), QProgressBar(), QTabBar()]
    for w in controls:
        layout.addWidget(w)
    controls[-2].setValue(10)
    for name in ("Draft", "Refine"):
        controls[-1].addTab(name)
    host.resize(260, 300)
    host.show()
    QTest.qWait(18)
    m = controlled_manager(qapp)
    m.configure(dict(accent="#126B64", focus="#12685F", surface_alt="#E9EDEF", radius=5,
                     animation="mechanical", duration_ms=90))
    yield host, m, controls
    m.restore()
    host.close()
    host.deleteLater()
    m.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait_feedback_idle(host, maximum_ms=1000):
    """有界等待真实动画结束和 DeferredDelete；超时保留种类/时间/状态诊断。"""
    deadline = time.monotonic() + maximum_ms / 1000
    while True:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        layers = host.findChildren(Feedback)
        if not layers or time.monotonic() >= deadline:
            break
        QTest.qWait(10)
    def state(layer):
        return (layer.kind, layer.done, layer.animation.state().name,
                layer.animation.currentTime(), layer.animation.duration())
    assert not layers, [state(layer) for layer in layers]


def test_real_qt_controls_keep_their_click_and_idle(rig):
    host, m, controls = rig
    for w in controls[:4]:
        spy = QSignalSpy(w.clicked)
        before = w.isChecked()
        # 复选/单选只有图标与文字命中；点击铺满整行的 QWidget 中心实际是空白。
        pos = QPoint(7, w.height()//2) if isinstance(w, (QCheckBox, QRadioButton)) else w.rect().center()
        QTest.mousePress(w, Qt.MouseButton.LeftButton, pos=pos)
        assert m.existing(w) is not None
        assert not w.grab().isNull()
        QTest.mouseRelease(w, Qt.MouseButton.LeftButton, pos=pos)
        assert spy.count() == 1
        if w.isCheckable():
            assert w.isChecked() != before
    wait_feedback_idle(host)
    # 空闲持续超过最长瞬态反馈，不允许清理导致下一次 hover 自激。
    QTest.qWait(340)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert host.findChildren(Feedback) == []
    assert not any(m.existing(w) for w in controls)


def test_focus_keyboard_press_slider_and_event_passthrough(rig):
    _, m, (button, _, _, _, field, slider, _, _) = rig
    # 这里检验 Qt 接到 FocusIn 后的反馈，不假定无人值守 CI 有前台窗口管理器。
    QApplication.sendEvent(field, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
    assert m.existing(field).kind == "focus"
    spy = QSignalSpy(button.clicked)
    button.setFocus()
    QTest.keyClick(button, Qt.Key.Key_Space)
    assert spy.count() == 1
    assert m.existing(button).kind == "release"
    QTest.mousePress(slider, Qt.MouseButton.LeftButton)
    assert m.existing(slider).kind == "handle"
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton)


def test_programmatic_progress_and_tab_bounded_lifetime(rig):
    host, m, controls = rig
    progress, tabs = controls[-2:]
    spy = QSignalSpy(progress.valueChanged)
    progress.setValue(59)
    tabs.setCurrentIndex(1)
    for i in range(60, 65):
        progress.setValue(i)
    assert progress.value() == 64 and spy.count() == 6
    assert len(progress.findChildren(Feedback)) == 1
    assert tabs.currentIndex() == 1
    assert m.existing(progress).kind == "progress" and m.existing(tabs).kind == "tab"
    assert not host.grab().isNull()
    wait_feedback_idle(host)


def test_reconfigure_none_restore_no_replay(rig):
    host, m, controls = rig
    w = controls[0]
    QTest.mousePress(w, Qt.MouseButton.LeftButton)
    assert m.existing(w)
    m.configure({"animation":"none"})
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not host.findChildren(Feedback)
    controls[-2].setValue(78)
    assert not m.existing(controls[-2])


def test_dialog_closes_immediately_without_window_opacity(rig):
    host, m, _ = rig
    d = QDialog(host)
    d.resize(160, 80)
    d.show()
    QCoreApplication.processEvents()
    assert m.existing(d).kind == "entry"
    finished = QSignalSpy(d.finished)
    d.accept()
    assert not d.isVisible() and finished.count() == 1
    assert d.windowOpacity() == 1
    d.deleteLater()


def test_original_svg_at_fractional_dpi(qapp):
    for name in sorted(NAMES):
        icon = get_icon(name, size=18)
        assert not icon.isNull()
        for dpr in (1.,1.25,1.5,2.):
            img = icon.pixmap(QSize(18,18), dpr)
            assert not img.isNull() and abs(img.devicePixelRatio() - dpr) < .01
            assert abs(img.width()/dpr - 18) <= 1.
    with pytest.raises(ValueError):
        get_icon("../outside")
    with pytest.raises(ValueError):
        get_icon("search",color="unknown color")
    with pytest.raises(ValueError):
        get_icon("search",size=-4)


def test_preexisting_symbol_follows_new_palette(qapp):
    old = qapp.palette()
    symbol = get_icon("dot")
    try:
        for color in ("#FF0000", "#0066EE"):
            new = QPalette(old)
            new.setColor(QPalette.ColorRole.WindowText, QColor(color))
            qapp.setPalette(new)
            image = symbol.pixmap(QSize(20,20)).toImage()
            assert image.pixelColor(10,10).name().lower() == color.lower()
        explicit = get_icon("dot", color="#47267C")
        disabled = explicit.pixmap(QSize(20,20), QIcon.Mode.Disabled).toImage().pixelColor(10,10)
        assert .35 < disabled.alphaF() < .55
    finally:
        qapp.setPalette(old)


def test_preset_colors_and_different_defaults():
    from importlib.resources import files
    source = files("sindreqtstyle").joinpath("theme","presets")
    def l(color):
        parts = [int(color[i:i+2],16)/255 for i in (1,3,5)]
        linear = [s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4 for s in parts]
        return sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))
    def contrast(a,b):
        hi,lo = sorted([l(a),l(b)], reverse=True)
        return (hi+.05)/(lo+.05)
    configs=[json.loads(source.joinpath(name+".json").read_text("utf-8"))
             for name in ("modern","premium","studio")]
    assert len({c["defaults"]["material"] for c in configs}) == 3
    assert len({c["defaults"]["animation"] for c in configs}) == 3
    for c in configs:
        for mode in ("light","dark"):
            p=c[mode]
            for fg,bg in [("text","surface"),("muted","surface"),("accent_text","accent"),("selected_text","selected")]:
                assert contrast(p[fg],p[bg])>=4.5, (c["name"],mode,fg,bg)


def test_native_internal_tabbar_survives_python_wrapper_collection(qapp):
    import gc
    from PySide6.QtWidgets import QTabWidget

    tabs = QTabWidget()
    tabs.addTab(QWidget(), "Front")
    tabs.addTab(QWidget(), "Side")
    tabs.show()
    QTest.qWait(10)
    manager = controlled_manager(qapp)
    manager.configure(dict(accent="#3858A9", animation="subtle", radius=5))
    # 应用没有保存 C++ 内部 QTabBar 的 Python 引用，仍应收到第一次业务切换。
    gc.collect()
    tabs.setCurrentIndex(1)
    tab_key = getCppPointer(tabs.tabBar())[0]
    layer = manager.existing(tabs.tabBar())
    assert layer is not None and layer.kind == "tab"
    tabs.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert tab_key not in manager.connected
    manager.restore()
    manager.deleteLater()


def test_progress_updates_do_not_accumulate_widgets(rig):
    _, m, controls = rig
    bar = controls[-2]
    for index in range(1800):
        bar.setValue(index % 100)
    assert len(bar.findChildren(Feedback)) == 1
    assert bar.value() == 99
    m.restore()


def test_thousand_motion_reconfigurations_keep_one_native_connection(rig):
    _, manager, controls = rig
    progress, tabs = controls[-2:]
    records = {key: value[1] for key, value in manager.connected.items()}
    subject = {getCppPointer(w)[0] for w in (progress, tabs)}
    # 共享 QApplication 可能已有平台或上一示例创建的其他进度/标签控件。
    assert subject <= records.keys()
    for i in range(1000):
        manager.configure(dict(accent="#256D90", animation=("spring", "subtle", "mechanical")[i % 3]))
    assert subject <= manager.connected.keys()
    assert all(manager.connected[key][1] is records[key] for key in subject)
    tabs.setCurrentIndex(1)
    progress.setValue(83)
    assert len(progress.findChildren(Feedback)) == 1
    manager.configure({"animation": "none"})
    assert not manager.connected

def test_reduced_motion_keeps_native_clicks_and_stops_active_animation(rig):
    _, manager, controls = rig
    w = controls[0]
    spy = QSignalSpy(w.clicked)
    QTest.mousePress(w, Qt.MouseButton.LeftButton)
    assert manager.existing(w) is not None
    manager.accessibility.name = "ReducedMotion"
    manager.preference_changed()
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton)
    assert manager.reduced_motion()
    assert manager.existing(w) is None and spy.count() == 1
    QTest.mouseClick(w, Qt.MouseButton.LeftButton)
    assert manager.existing(w) is None and spy.count() == 2


def test_real_host_preference_and_real_button(qapp, record_testsuite_property):
    """不注入偏好、不改用户系统；两个分支都检验原生点击。"""
    manager = MotionManager(qapp)
    w = QPushButton("Read platform preference")
    w.show()
    QTest.qWait(20)
    native = manager.accessibility
    pref = getattr(native, "motionPreference", lambda: None)()
    name = getattr(pref, "name", "Unavailable")
    record_testsuite_property("qt_platform", qapp.platformName())
    record_testsuite_property("os_motion_preference", name)
    spy = QSignalSpy(w.clicked)
    try:
        manager.configure(dict(accent="#126B64", animation="spring", radius=5))
        QTest.mousePress(w, Qt.MouseButton.LeftButton)
        shown = manager.existing(w) is not None
        record_testsuite_property("actual_press_feedback", shown)
        assert shown == (name != "ReducedMotion"), (qapp.platformName(), name, w.isVisible(), w.isEnabled())
        QTest.mouseRelease(w, Qt.MouseButton.LeftButton)
        assert spy.count() == 1
    finally:
        manager.restore()
        w.close()
        w.deleteLater()
        manager.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_hover_reentry_after_feedback_cleanup_stays_idle(rig, monkeypatch):
    """以实际 Qt Enter/Leave 事件检查重入；合成鼠标坐标不改变操作系统指针。"""
    from sindreqtstyle import animation

    host, manager, controls = rig
    # 将真实平台初始 hover 事件排出测试输入，先模拟一次确实离开再进入。
    w = controls[0]
    position = [w.mapToGlobal(QPoint(-20, -20))]
    monkeypatch.setattr(animation, "QCursor", SimpleNamespace(pos=lambda: position[0]))
    QApplication.sendEvent(w, QEvent(QEvent.Type.Leave))
    local = QPointF(w.rect().center())
    position[0] = w.mapToGlobal(local.toPoint())
    def enter():
        QApplication.sendEvent(w, QEnterEvent(local, QPointF(w.mapTo(host, local.toPoint())), QPointF(position[0])))
    enter()
    layer = manager.existing(w)
    assert layer is not None and layer.kind == "hover"
    # 模拟同一宿主被 Qt 插件重复 Enter/Leave；不能重置仍在进行的视觉反馈。
    for _ in range(12):
        QApplication.sendEvent(w, QEvent(QEvent.Type.Leave))
        enter()
        assert manager.existing(w) is layer
    wait_feedback_idle(host)
    # 即使旧子绘制层已销毁，再来的同一 Enter 仍不能重新启动。
    for _ in range(12):
        QApplication.sendEvent(w, QEvent(QEvent.Type.Leave))
        enter()
        assert manager.existing(w) is None
    QTest.qWait(340)
    assert not host.findChildren(Feedback)
    # 真正移出宿主才允许下一次入场，再确认正常按压和释放不能被重复 Enter 取代。
    position[0] = w.mapToGlobal(QPoint(-20, -20))
    QApplication.sendEvent(w, QEvent(QEvent.Type.Leave))
    position[0] = w.mapToGlobal(local.toPoint())
    enter()
    assert manager.existing(w).kind == "hover"
    QTest.mousePress(w, Qt.MouseButton.LeftButton)
    enter()
    assert manager.existing(w).kind == "press"
    spy = QSignalSpy(w.clicked)
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton)
    enter()
    assert manager.existing(w).kind == "release" and spy.count() == 1
    wait_feedback_idle(host)
    assert manager.existing(w) is None
