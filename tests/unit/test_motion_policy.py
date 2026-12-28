"""共享动效策略、原生下拉及进度的真实 Qt 回归；不修改系统辅助设置。"""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QElapsedTimer, QEvent, QObject, QEasingCurve, QPointF, Qt
from PySide6.QtGui import QColor, QEnterEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QProgressBar, QProxyStyle, QPushButton, QStyle,
    QStyleFactory, QVBoxLayout, QWidget,
)

from sindreqtstyle import set_animation, set_theme
from sindreqtstyle.animation import get_motion_policy, motion_sensitive


class Preference(QObject):
    """直接注入测试动效偏好，真实平台设置完全不动。"""

    def __init__(self, parent):
        super().__init__(parent)
        self.name = "NoPreference"

    def motionPreference(self):
        return SimpleNamespace(name=self.name)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def rig(app):
    set_theme("native")
    policy = get_motion_policy()
    native_hints = policy.accessibility
    injected = Preference(policy)
    policy.accessibility = injected
    policy.preference_changed()
    host = QWidget()
    layout = QVBoxLayout(host)
    try:
        yield host, layout, policy
    finally:
        # 先清理可见窗口和反馈，再恢复原始系统偏好。
        host.hide()
        set_theme("native")
        policy.accessibility = native_hints
        policy.preference_changed()
        injected.deleteLater()
        host.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_one_shared_policy_four_modes_no_redundant_notifications(rig):
    _, _, policy = rig
    assert policy is get_motion_policy()
    off = policy.get_policy()
    assert off["mode"] == "none" and not off["enabled"] and off["duration_ms"] == 0
    spy = QSignalSpy(policy.policyChanged)
    set_theme("modern", mode="light", titlebar=False, animation="subtle")
    assert spy.count() == 1
    expected = {
        "subtle": (150, QEasingCurve.Type.OutCubic),
        "spring": (180, QEasingCurve.Type.OutBack),
        "mechanical": (105, QEasingCurve.Type.OutQuad),
        "none": (0, QEasingCurve.Type.Linear),
    }
    for mode, (duration, kind) in expected.items():
        set_animation(mode)
        p = policy.get_policy()
        assert p["mode"] == mode and p["duration_ms"] == duration and p["easing"].type() == kind
        assert p["enabled"] == (mode != "none")
        p["easing"].setType(QEasingCurve.Type.InBounce)
        assert policy.get_policy()["easing"].type() == kind
    assert spy.count() == 4
    set_theme("modern", mode="dark", titlebar=False, animation="none")
    assert spy.count() == 4
    set_theme("native")
    assert spy.count() == 4 and not policy.listening


def test_shared_policy_live_system_reduce_stops_feedback_and_reenables(rig):
    host, layout, policy = rig
    button = QPushButton("Apply")
    layout.addWidget(button)
    set_theme("modern", mode="light", titlebar=False, animation="spring")
    host.show()
    QCoreApplication.processEvents()
    spy = QSignalSpy(policy.policyChanged)
    QTest.mousePress(button, Qt.MouseButton.LeftButton)
    assert policy.existing(button) is not None
    policy.accessibility.name = "ReducedMotion"
    policy.preference_changed()
    p = policy.get_policy()
    assert p["mode"] == "spring" and p["reduced_motion"] and not p["enabled"] and p["duration_ms"] == 0
    assert policy.existing(button) is None and spy.count() == 1
    policy.preference_changed()
    assert spy.count() == 1
    click = QSignalSpy(button.clicked)
    QTest.mouseRelease(button, Qt.MouseButton.LeftButton)
    assert click.count() == 1 and policy.existing(button) is None
    policy.accessibility.name = "NoPreference"
    policy.preference_changed()
    assert policy.get_policy()["enabled"] and spy.count() == 2
    assert policy.existing(button) is None
    # 旧 PySide6 没有系统提示 API，仍允许应用级 none，不虚报操作系统信息。
    policy.accessibility = None
    assert not policy.reduced_motion()
    set_animation("none")
    assert not policy.get_policy()["enabled"]


@pytest.mark.parametrize("orientation,inverted,rtl", [
    (Qt.Orientation.Horizontal, False, False),
    (Qt.Orientation.Horizontal, True, True),
    (Qt.Orientation.Vertical, True, False),
])
def test_progress_uses_real_native_style_without_changing_value(rig, orientation, inverted, rtl):
    host, layout, policy = rig
    bars = (QProgressBar(), QProgressBar())
    # 局部 QSS 必须保留，不被全局 accent 的临时差色覆盖。
    for bar in bars:
        bar.setOrientation(orientation)
        bar.setInvertedAppearance(inverted)
        bar.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        bar.setRange(0, 10)
        bar.setTextVisible(False)
        size = (180, 24) if orientation == Qt.Orientation.Horizontal else (24, 180)
        bar.setFixedSize(*size)
        bar.setStyleSheet("QProgressBar::chunk {background: #146C43; border-radius: 2px;}")
        layout.addWidget(bar)
    active, reference = bars
    reference.setProperty("sindreMotion", False)
    active.setValue(2)
    reference.setValue(5)
    set_theme("premium", mode="light", titlebar=False, animation="subtle")
    host.show()
    QCoreApplication.processEvents()
    count = QSignalSpy(active.valueChanged)
    active.setValue(8)
    layer = policy.existing(active)
    assert layer is not None and layer.kind == "progress"
    duration = policy.get_policy()["duration_ms"]
    assert layer.animation.duration() == duration
    layer.animation.pause()
    layer.set_phase(.5)
    actual, expected = active.grab().toImage(), reference.grab().toImage()
    assert active.value() == 8 and reference.value() == 5 and count.count() == 1
    # 真实 80% 值的动画中间帧，应与相同原生样式的 50% 控件一致。
    def colors(image):
        positions = ((.25, .5), (.75, .5)) if orientation == Qt.Orientation.Horizontal else ((.5, .25), (.5, .75))
        return [image.pixelColor(int(image.width()*x), int(image.height()*y)).name() for x,y in positions]
    assert colors(actual) == colors(expected)
    assert QColor("#146C43").name() in colors(actual)
    assert len(set(colors(actual))) == 2
    set_animation("none")
    assert active.value() == 8 and count.count() == 1
    assert policy.existing(active) is None


class FlashPopupStyle(QProxyStyle):
    """仅测试实例启用 Qt 自己的菜单闪烁，重现平台异步关闭，不模拟关闭事件。"""

    def styleHint(self, hint, option=None, widget=None, result=None):
        if hint == QStyle.StyleHint.SH_Menu_FlashTriggeredItem:
            return 1
        return super().styleHint(hint, option, widget, result)


class PopupTrace(QObject):
    """观察真实原生 view 事件及对应反馈种类；不拦截、不改变可见性。"""

    def __init__(self, combo, policy):
        super().__init__()
        self.combo, self.policy = combo, policy
        self.events = []

    def eventFilter(self, view, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            layer = self.policy.existing(self.combo)
            self.events.append((event.type().name, view.isVisible(), None if layer is None else layer.kind))
        return False


@pytest.mark.parametrize("force_flash", [False, True], ids=["platform-default", "qt-native-flash"])
def test_combobox_actual_popup_open_close_feedback(rig, force_flash, record_testsuite_property):
    host, layout, policy = rig
    combo = QComboBox()
    combo.addItems(["One", "Two", "Three"])
    layout.addWidget(combo)
    if force_flash:
        proxy = FlashPopupStyle(QStyleFactory.create("Fusion"))
        proxy.setParent(combo)
        combo.setStyle(proxy)
    set_theme("premium", mode="light", titlebar=False, animation="subtle")
    host.show()
    QCoreApplication.processEvents()

    # Qt 6.12.1 的 QComboBox::hidePopup() 在 SH_Menu_FlashTriggeredItem 且已选中项目时
    # 先闪烁当前选项再真正隐藏 view；Cocoa 原生默认开启该 style hint。
    # https://github.com/qt/qtbase/blob/v6.12.1/src/widgets/widgets/qcombobox.cpp
    variant = "flash_fixture" if force_flash else "platform_default"
    flash = bool(combo.style().styleHint(QStyle.StyleHint.SH_Menu_FlashTriggeredItem, None, combo))
    record_testsuite_property(f"qt_combobox_{variant}_flash_hint", flash)
    trace = PopupTrace(combo, policy)
    view = combo.view()
    view.installEventFilter(trace)
    spy = QSignalSpy(combo.currentIndexChanged)
    try:
        combo.showPopup()
        shown = view.isVisible()
        if not force_flash:
            record_testsuite_property("qt_combobox_popup_is_widget", shown)
        assert shown and ("Show", True, "open") in trace.events, (
            QApplication.platformName(), variant, shown, trace.events,
            "若系统使用非 Qt view 的原生菜单，需要独立平台 UI 验收；不能宣称本测试已验证菜单。")
        if force_flash:
            assert flash and view.selectionModel().hasSelection()

        # 所有关闭逻辑仍交给 Qt。只等待真实可见状态与 Hide 事件，不手动 hide、
        # 不禁用平台动画，也不以等待某个固定时间代替真实关闭。
        clock = QElapsedTimer()
        clock.start()
        combo.hidePopup()
        immediate_visible = view.isVisible()
        record_testsuite_property(f"qt_combobox_{variant}_immediate_visible", immediate_visible)
        if force_flash:
            # 真实 Qt 异步分支对照：旧测试在这里立即要求 False 会确定失败。
            assert immediate_visible
        while (view.isVisible() or not any(e[0] == "Hide" for e in trace.events)) and clock.elapsed() < 1000:
            QTest.qWait(10)
        record_testsuite_property(f"qt_combobox_{variant}_hide_ms", clock.elapsed())
        assert not view.isVisible() and any(e[0] == "Hide" and e[2] == "close" for e in trace.events), (
            QApplication.platformName(), variant, flash, immediate_visible, clock.elapsed(),
            view.isVisible(), trace.events,
        )
        assert combo.currentIndex() == 0 and spy.count() == 0
        clock.restart()
        while policy.existing(combo) is not None and clock.elapsed() < 1000:
            QTest.qWait(10)
        assert policy.existing(combo) is None, (variant, trace.events)
    finally:
        view.removeEventFilter(trace)


def test_render_widget_is_detected_even_as_root_and_dialog_finishes(rig):
    host, layout, policy = rig
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    viewport = QOpenGLWidget()
    assert motion_sensitive(viewport)
    assert not motion_sensitive(host)
    dialog = QDialog(host)
    pane = QWidget(dialog)
    pane.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
    assert motion_sensitive(dialog)
    dialog.deleteLater()
    # 不需要创建 GL 上下文即可验证排除判定；真实 GPU 性能由系统测试另验。
    viewport.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    set_theme("modern", mode="light", titlebar=False, animation="subtle")
    host.show()
    plain = QDialog(host)
    plain.show()
    QCoreApplication.processEvents()
    done = QSignalSpy(plain.finished)
    plain.accept()
    assert done.count() == 1 and not plain.isVisible() and plain.windowOpacity() == 1


@pytest.mark.parametrize("mode,easing,duration", [
    ("subtle", QEasingCurve.Type.OutCubic, 150), ("mechanical", QEasingCurve.Type.OutQuad, 105),
    ("spring", QEasingCurve.Type.OutBack, 180), ("none", QEasingCurve.Type.Linear, 0)])
def test_titlebar_real_hover_obeys_policy(rig, mode, easing, duration):
    """原生窗口按钮采用相同的时序；系统无障碍偏好模拟只限本测试对象。"""
    from PySide6.QtCore import QAbstractAnimation, QPointF
    from PySide6.QtGui import QEnterEvent
    from sindreqtstyle import get_titlebar
    host, layout, policy = rig
    # 固定尺寸的普通窗口只请求标题和关闭按钮。全屏时标题栏按设计隐藏，
    # 该状态与恢复过程由 test_window_system 单独覆盖。
    host.setWindowTitle("Caption feedback")
    flags = Qt.WindowType
    host.setWindowFlags(flags.Window | flags.CustomizeWindowHint |
                        flags.WindowTitleHint | flags.WindowCloseButtonHint)
    layout.addWidget(QPushButton("Content"))
    host.setFixedSize(480, 260)
    set_theme("premium", mode="light", animation=mode)
    host.showNormal()
    assert QTest.qWaitForWindowExposed(host, 3000), (host.isVisible(), host.windowState())
    bar = get_titlebar(host)
    button = bar.controls["close"]
    # Cocoa 首次曝光可能仍带 WindowFullScreen。用 Qt 请求恢复并等待
    # 窗口状态和实际标题栏同步，不手动显示按钮或修改产品的全屏策略。
    if host.isFullScreen():
        host.showNormal()
    clock = QElapsedTimer()
    clock.start()
    while (host.isFullScreen() or not button.isVisible()) and clock.elapsed() < 4000:
        QTest.qWait(10)
    assert not host.isFullScreen() and button.isVisible() and button.isEnabled(), (
        host.isVisible(), host.windowFlags(), host.windowState(), bar.isVisible(), button.isHidden()
    )
    # 首次显示时，平台可能已派发真实 Enter。先让离开动画到达终点，
    # 避免在仍为 1 的悬停强度上重复 Enter，误判无需重播的动画。
    running = QAbstractAnimation.State.Running
    QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
    if button.transition.state() == running:
        button.transition.setCurrentTime(button.transition.duration())
    assert button.level == 0. and button.transition.state() != running
    point = QPointF(button.rect().center())
    QApplication.sendEvent(button, QEnterEvent(point, point, QPointF(button.mapToGlobal(point.toPoint()))))
    assert (button.transition.state() == running) == bool(duration)
    if duration:
        assert button.transition.duration() == duration and button.transition.easingCurve().type() == easing
        button.transition.setCurrentTime(24)
        assert 0 < button.level < 1
        policy.accessibility.name = "ReducedMotion"
        policy.preference_changed()
    assert button.transition.state() != running and button.level == 1.
    # 保证快速离开时不会重新播放，交互终态仍正确。
    QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
    assert button.transition.state() != running and button.level == 0.


def test_mark_follows_real_state_not_release(rig):
    """覆盖键盘、撤销点击、业务回填、三态、互斥取消及自绘 Switch。"""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QCheckBox, QRadioButton
    from sindreqtstyle.widgets import Switch
    host, layout, policy = rig
    box = QCheckBox("Select by region")
    box.setTristate(True)
    first, second = QRadioButton("First"), QRadioButton("Second")
    switch = Switch("Show guides")
    for w in (box, first, second, switch):
        layout.addWidget(w)
    set_theme("modern", mode="light", animation="mechanical", titlebar=False)
    host.show()
    QApplication.processEvents()
    click = QSignalSpy(box.clicked)
    QTest.mousePress(box, Qt.MouseButton.LeftButton, pos=QPoint(8, box.height()//2))
    QTest.mouseRelease(box, Qt.MouseButton.LeftButton, pos=QPoint(-8, -8))
    assert click.count() == 0 and box.checkState() == Qt.CheckState.Unchecked
    assert policy.existing(box) is None or policy.existing(box).kind != "mark"
    box.setCheckState(Qt.CheckState.PartiallyChecked)
    layer = policy.existing(box)
    assert layer is not None and layer.kind == "mark"
    assert (layer.begin, layer.end) == (Qt.CheckState.Unchecked, Qt.CheckState.PartiallyChecked)
    QTest.keyClick(box, Qt.Key.Key_Space)
    assert box.checkState() == Qt.CheckState.Checked and click.count() == 1
    assert policy.existing(box).begin == Qt.CheckState.PartiallyChecked
    first.setChecked(True)
    second.setChecked(True)
    assert not first.isChecked() and second.isChecked()
    assert policy.existing(first).end == Qt.CheckState.Unchecked
    assert policy.existing(second).end == Qt.CheckState.Checked
    switch.setChecked(True)
    assert policy.existing(switch) is None and switch._slide.state().name == "Running"
    assert not host.grab().isNull()
    set_animation("none")
    box.setCheckState(Qt.CheckState.Unchecked)
    assert policy.existing(box) is None and not box.isChecked()


@pytest.mark.parametrize("shape,gallery", [
    ("RoundedNorth",False), ("RoundedSouth",False), ("RoundedWest",False),
    ("RoundedEast",False), ("RoundedNorth",True)])
def test_tab_single_moving_indicator_and_native_final(rig, shape, gallery):
    """用当前 QWidget 的像素验证旧、目标两个位置不可同时出现选中线；包括工作台专用样式。"""
    from PySide6.QtWidgets import QTabBar
    from sindreqtstyle import get_color
    from sindreqtstyle.animation import tab_edge
    host, layout, policy = rig
    bar = QTabBar()
    if gallery:
        bar.setObjectName("galleryPageTabBar")
    bar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    bar.setShape(getattr(QTabBar.Shape, shape))
    for label in ("Edit", "Review", "Export"):
        bar.addTab(label)
    vertical = shape.endswith(("West","East"))
    bar.setFixedSize(42,330) if vertical else bar.setFixedSize(330,40)
    layout.addWidget(bar)
    set_theme("premium", mode="light", animation="spring", titlebar=False)
    host.show()
    QApplication.processEvents()

    def ink(index):
        image = bar.grab().toImage()
        pt = tab_edge(bar, index).center() * image.devicePixelRatio()
        pixel = image.pixelColor(pt.toPoint())
        # 可容许边缘抗锯齿，但不可把无彩色背景当指示线。
        color = QColor(get_color("accent"))
        return max(abs(a-b) for a,b in zip(pixel.getRgb()[:3], color.getRgb()[:3])) <= 40

    assert ink(0) and not ink(2)
    rects = [bar.tabRect(i) for i in range(bar.count())]
    bar.setCurrentIndex(2)
    active = policy.existing(bar)
    assert active is not None and active.kind == "tab"
    assert ink(0) and not ink(2), "不能既有旧位置运动条，又有新位置静态条"
    assert [bar.tabRect(i) for i in range(bar.count())] == rects
    # 忙碌的 GUI 线程可能晚派发最后一次动画事件；等真正释放，不能把睡够时间当完成。
    timer = QElapsedTimer()
    timer.start()
    while policy.existing(bar) is not None and timer.elapsed() < 1800:
        QTest.qWait(10)
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    assert not ink(0) and ink(2)
    assert policy.existing(bar) is None
    assert bar.property("sindreTabIndicatorMoving") is None


def test_tab_retarget_from_displayed_frame_restore_and_local_style(rig):
    """连续换页不重建层；关闭、控件退出、局部样式与移除最后一页均无残留。"""
    from PySide6.QtWidgets import QTabBar
    from sindreqtstyle.animation import Feedback
    host, layout, policy = rig
    bar = QTabBar()
    for name in ("Edit", "Review", "Export"):
        bar.addTab(name)
    layout.addWidget(bar)
    set_theme("premium", mode="light", animation="subtle", titlebar=False)
    host.show()
    QApplication.processEvents()
    calls=QSignalSpy(bar.currentChanged)
    bar.setCurrentIndex(2)
    layer=policy.existing(bar)
    layer.animation.setCurrentTime(36)
    from PySide6.QtCore import QRectF
    displayed=QRectF(*(a+(b-a)*layer.phase for a,b in zip(layer.begin.getRect(), layer.end.getRect())))
    bar.setCurrentIndex(1)
    assert calls.count()==2 and policy.existing(bar) is layer and layer.begin==displayed
    for i in range(90):
        bar.setCurrentIndex(i%3)
    assert len(bar.findChildren(Feedback))==1
    set_animation("none")
    assert policy.existing(bar) is None and bar.property("sindreTabIndicatorMoving") is None
    bar.setCurrentIndex(0)
    assert policy.existing(bar) is None
    set_animation("spring")
    bar.setCurrentIndex(1)
    assert policy.existing(bar) is not None
    bar.setProperty("sindreMotion",False)
    assert policy.existing(bar) is None and bar.property("sindreTabIndicatorMoving") is None
    bar.setProperty("sindreMotion",True)
    bar.setCurrentIndex(2)
    bar.hide()
    assert policy.existing(bar) is None and bar.property("sindreTabIndicatorMoving") is None
    bar.show()
    bar.setStyleSheet("QTabBar::tab:selected {border-bottom: 3px solid #CB7644;}")
    bar.setCurrentIndex(0)
    assert policy.existing(bar) is None and "#CB7644" in bar.styleSheet()
    bar.setStyleSheet("")
    host.setStyleSheet("QLabel { color: #BB5511; }")
    bar.setCurrentIndex(1)
    assert policy.existing(bar) is not None, "父窗中与页签无关的样式不应关闭反馈"
    while bar.count():
        bar.removeTab(0)
    assert policy.existing(bar) is None and bar.property("sindreTabIndicatorMoving") is None


def test_standalone_window_manager_does_not_access_global_theme(app, monkeypatch):
    """独立窗口接管不应创建另一套应用状态，也不能修改其他实例的运行策略。"""
    from sindreqtstyle.window.manager import WindowManager
    from sindreqtstyle import animation
    from shiboken6 import isValid

    def no_global_theme():
        pytest.fail("standalone WindowManager must not access the global motion policy")

    monkeypatch.setattr(animation, "get_motion_policy", no_global_theme)
    previous = getattr(app, "_sindreQtStyleManager", None)
    windows = WindowManager(app)
    host = QWidget()
    try:
        host.resize(360, 200)
        host.show()
        windows.configure(True, {"animation": "spring", "duration_ms": 120})
        button = windows.get_window(host).controls["close"]
        assert button.motion is None and getattr(app, "_sindreQtStyleManager", None) is previous
        QCoreApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        button.settle_hover()
        QCoreApplication.sendEvent(button, QEnterEvent(QPointF(3, 3), QPointF(3, 3), QPointF(button.mapToGlobal(button.rect().center()))))
        assert button.transition.duration() == 144
        assert button.transition.easingCurve().type() == QEasingCurve.Type.OutBack
        assert button.transition.state() == button.transition.State.Running
        windows.configure(True, {"animation": "none"})
        assert button.level == 1.0 and button.transition.state() == button.transition.State.Stopped
        windows.restore()
        transition = button.transition
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(button) and not isValid(transition)
        assert getattr(app, "_sindreQtStyleManager", None) is previous
    finally:
        windows.restore()
        host.close()
        host.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_injected_caption_disconnects_during_pending_animation(rig):
    """删除正在反馈的窗口后，主题和系统动效通知不得触及已析构对象。"""
    from sindreqtstyle import get_titlebar
    from shiboken6 import isValid
    host, _, policy = rig
    set_theme("studio", mode="light", titlebar=True, animation="spring")
    host.show()
    QCoreApplication.processEvents()
    button = get_titlebar(host).controls["close"]
    assert button.motion is policy
    QCoreApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
    button.settle_hover()
    QCoreApplication.sendEvent(button, QEnterEvent(QPointF(3, 3), QPointF(3, 3), QPointF(button.mapToGlobal(button.rect().center()))))
    animation = button.transition
    assert animation.state() == animation.State.Running

    # 先取消标题栏，立即处理延后销毁，而不是等待旧动画自然完结。
    from sindreqtstyle import set_titlebar
    set_titlebar(host, False)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not isValid(button) and not isValid(animation)
    # 真正的共享策略信号仍可发送；确保不再持有销毁的动画对象。
    policy.accessibility.name = "ReducedMotion"
    policy.preference_changed()
    assert not policy.get_policy()["enabled"]
    set_animation("none")
    assert not policy.active
