"""共享动效策略、原生下拉及进度的真实 Qt 回归；不修改系统辅助设置。"""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QEasingCurve, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QProgressBar, QPushButton, QVBoxLayout, QWidget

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


def test_combobox_actual_popup_open_close_feedback(rig, record_testsuite_property):
    host, layout, policy = rig
    combo = QComboBox()
    combo.addItems(["One", "Two", "Three"])
    layout.addWidget(combo)
    set_theme("premium", mode="light", titlebar=False, animation="subtle")
    host.show()
    QCoreApplication.processEvents()
    spy = QSignalSpy(combo.currentIndexChanged)
    combo.showPopup()
    shown = combo.view().isVisible()
    record_testsuite_property("qt_combobox_popup_is_widget", shown)
    if shown:
        layer = policy.existing(combo)
        assert layer is not None and layer.kind == "open"
        # 所有逻辑仍交给 Qt，不从模拟动画改写选择或阻挡下拉关闭。
        combo.hidePopup()
        assert not combo.view().isVisible()
        assert policy.existing(combo).kind == "close"
    else:
        # 某些平台使用系统原生菜单而非 Qt view，交给原生窗口，不挂一个假的动画窗口。
        combo.hidePopup()
        assert policy.existing(combo) is None or policy.existing(combo).kind == "focus"
    assert combo.currentIndex() == 0 and spy.count() == 0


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
