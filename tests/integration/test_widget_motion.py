"""真实 Qt 开关/载入交互与可达性；系统偏好边界注入，不修改操作系统设置。"""

import pytest
from PySide6 import QtCore as C, QtGui as G, QtTest as T, QtWidgets as W

from sindreqtstyle import set_animation, set_theme
from sindreqtstyle.animation import get_motion_policy
from sindreqtstyle.widgets import Loading, Switch


@pytest.fixture
def controls(monkeypatch):
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("native")
    policy = get_motion_policy()
    # 不依赖所在 Runner 的真实系统偏好；由相同的生产 policyChanged 路径进入。
    preference = {"reduce": False}
    monkeypatch.setattr(policy, "reduced_motion", lambda: preference["reduce"])
    host = W.QWidget()
    switch = Switch("显示轮廓")
    loading = Loading("读取工件")
    layout = W.QVBoxLayout(host)
    layout.addWidget(switch)
    layout.addWidget(loading)
    host.show()
    app.processEvents()
    try:
        yield app, switch, loading, policy, preference
    finally:
        host.hide()
        host.close()
        set_theme("native")
        host.deleteLater()
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("mode", ["subtle", "spring", "mechanical", "none"])
def test_switch_four_modes_use_real_keyboard_and_finite_animation(controls, mode):
    app, switch, loading, policy, _ = controls
    set_theme("modern", animation=mode, titlebar=False)
    app.processEvents()
    switch.setFocus()
    changes = T.QSignalSpy(switch.toggled)
    T.QTest.keyClick(switch, C.Qt.Key.Key_Space)
    assert switch.isChecked() and changes.count() == 1
    expected = policy.get_policy()
    assert expected["mode"] == mode
    running = C.QAbstractAnimation.State.Running
    stopped = C.QAbstractAnimation.State.Stopped
    if mode == "none":
        assert switch._slide.state() == stopped and switch.position == 1.0
        assert loading.bar.maximum() > 0 and loading.bar.isHidden()
        assert loading.label.text() == "读取工件"
        return

    assert switch._slide.state() == running
    duration = switch._slide.duration()
    assert duration == expected["duration_ms"] and duration > 0
    switch._slide.setCurrentTime(round(duration * .6))  # 真实 Qt easing 帧
    if mode == "spring":
        assert 1.07 < switch.position <= 1.12  # 确认真实有限过冲，不只是相同位置换颜色。
    else:
        assert 0 < switch.position < 1
    T.QTest.qWait(duration + 35)
    assert switch.position == 1.0 and switch._slide.state() == stopped
    assert loading.bar.minimum() == loading.bar.maximum() == 0


def test_motion_switch_none_native_and_runtime_reduced_preference(controls):
    _, switch, loading, policy, preference = controls
    running = C.QAbstractAnimation.State.Running
    stopped = C.QAbstractAnimation.State.Stopped
    set_theme("premium", animation="spring", titlebar=False)
    switch.click()
    assert switch._slide.state() == running
    set_animation("none")
    assert switch._slide.state() == stopped and switch.position == 1.0
    assert loading.bar.isHidden() and loading.bar.maximum() == 1
    set_animation("spring")
    assert loading.bar.maximum() == 0
    switch.click()
    assert switch._slide.state() == running
    preference["reduce"] = True
    policy.preference_changed()
    assert not policy.get_policy()["enabled"]
    assert switch.position == 0 and switch._slide.state() == stopped
    assert loading.bar.maximum() == 1 and loading.bar.isHidden()
    preference["reduce"] = False
    policy.preference_changed()
    assert policy.get_policy()["enabled"]
    assert loading.bar.maximum() == 0
    switch.click()
    assert switch._slide.state() == running
    set_theme("native")
    assert switch._slide.state() == stopped and switch.position == 1
    assert loading.bar.maximum() == 1 and loading.bar.isHidden()


def test_widgets_stop_when_hidden_or_disabled(controls):
    _, switch, loading, _, _ = controls
    set_theme("studio", animation="spring", titlebar=False)
    stopped = C.QAbstractAnimation.State.Stopped
    switch.click()
    switch.hide()
    assert switch.position == 1 and switch._slide.state() == stopped
    switch.show()
    switch.click()
    switch.setDisabled(True)
    assert switch.position == 0 and switch._slide.state() == stopped
    switch.click()
    assert not switch.isChecked()
    loading.setDisabled(True)
    assert loading.bar.maximum() == 1 and loading.bar.isHidden()
    loading.setEnabled(True)
    assert loading.bar.maximum() == 0
    loading.hide()
    assert loading.bar.maximum() == 1
    loading.show()
    assert loading.bar.maximum() == 0


def test_switch_repeated_toggles_bound_thumb_and_restore(controls):
    _, switch, _, _, _ = controls
    set_theme("modern", animation="spring", titlebar=False)
    for i in range(20):
        switch.click()
        switch._slide.setCurrentTime(round(switch._slide.duration() * .6))
        assert -.12 <= switch.position <= 1.12
    T.QTest.qWait(switch._slide.duration() + 35)
    assert switch.position == float(switch.isChecked())


def test_switch_high_contrast_palette_qt_pixels_and_focus(controls):
    app, switch, _, _, _ = controls
    set_theme("native")
    pal = G.QPalette()
    roles = G.QPalette.ColorRole
    for role, color in ((roles.Window, "black"), (roles.WindowText, "yellow"),
                        (roles.Text, "yellow"), (roles.Base, "black"),
                        (roles.ButtonText, "white"), (roles.Highlight, "cyan"),
                        (getattr(roles, "Accent", roles.Highlight), "cyan")):
        pal.setColor(role, G.QColor(color))
    switch.setPalette(pal)
    switch.setFocus()
    T.QTest.keyClick(switch, C.Qt.Key.Key_Space)
    assert switch.isChecked() and switch.hasFocus()
    app.processEvents()
    img = switch.grab().toImage()
    mid_y = int(switch.height() * img.devicePixelRatio() / 2)
    def sample(x):
        return img.pixelColor(int(x * img.devicePixelRatio()), mid_y)
    assert sample(11) == G.QColor("cyan")  # on 轨道
    assert sample(31) == G.QColor("black")  # 对比拇指，仍可用位置判别状态


def test_widget_local_optout_stops_existing_motion(controls):
    _, switch, loading, _, _ = controls
    set_theme("modern", animation="spring", titlebar=False)
    switch.click()
    assert switch._slide.state() == C.QAbstractAnimation.State.Running
    switch.setProperty("sindreMotion", False)
    assert switch.position == 1 and switch._slide.state() == C.QAbstractAnimation.State.Stopped
    switch.click()
    assert switch.position == 0
    loading.setProperty("sindreMotion", False)
    assert loading.bar.maximum() == 1 and loading.bar.isHidden()
    loading.setProperty("sindreMotion", True)
    assert loading.bar.maximum() == 0


def test_search_input_reuses_theme_icon_and_native_clear_button(controls):
    from sindreqtstyle import get_icon
    from sindreqtstyle.widgets import SearchInput
    _, switch, _, _, _ = controls
    field = SearchInput(parent=switch.parentWidget())
    field.setText("sample")
    set_theme("modern", mode="light", titlebar=False)
    action = field._search_action
    light = action.icon().pixmap(20, 20).toImage()
    assert light == get_icon("search").pixmap(20, 20).toImage()
    assert field.isClearButtonEnabled()
    set_theme("modern", mode="dark", titlebar=False)
    assert field._search_action is action
    dark = action.icon().pixmap(20,20).toImage()
    assert dark == get_icon("search").pixmap(20,20).toImage()
    assert dark != light and field.text() == "sample"
