"""真实 Qt 开关/载入交互与可达性；系统偏好边界注入，不修改操作系统设置。"""

import pytest
from sindreqtstyle._qt import PYQT5, QtCore as C, QtGui as G, QtWidgets as W

if PYQT5:
    from PyQt5 import QtTest as T
else:
    from PySide6 import QtTest as T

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
    assert switch.isChecked() and (len(changes) if PYQT5 else changes.count()) == 1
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


def test_switch_high_contrast_palette_qt_pixels_and_focus(controls, record_property, request, tmp_path):
    """验证 Qt 本身的焦点事件、键盘切换、实拍焦点描边和高对比像素。

    无窗口管理器的 Xvfb、无输入 seat 的 Weston 可能不给系统键盘焦点。
    先限时等待真实 QWindow 激活，再通过 QApplication 文档化的 Qt Widgets
    激活入口建立测试内焦点。它会发送真实 FocusIn/Out；并不请求或证明系统输入焦点。
    """
    from pathlib import Path
    app, switch, _, _, _ = controls
    set_theme("native")
    host = switch.window()
    report = request.config.getoption("xmlpath", default=None)
    output = (Path(report).parent if report else tmp_path) / "switch-focus-evidence"
    output.mkdir(parents=True, exist_ok=True)
    record_property("focus_evidence_directory", "switch-focus-evidence")

    def capture(widget, name):
        image = widget.grab().toImage()
        assert image.save(str(output / name), "PNG")
        return image
    # 同窗口、同平台默认设置、同类原生控件对照；两次 Tab 起点均为 QLineEdit。
    peer = W.QLineEdit(host)
    peer.setObjectName("native-tab-start")
    peer.setText("原生复选框 Tab 起点")
    native_box = W.QCheckBox("原生复选框对照", host)
    native_box.setObjectName("native-checkbox")
    switch_peer = W.QLineEdit(host)
    switch_peer.setObjectName("switch-tab-start")
    switch_peer.setText("Switch Tab 起点")
    switch.setObjectName("themed-switch")
    for widget in (peer, native_box, switch_peer):
        host.layout().addWidget(widget)
        widget.show()
    host.show()
    app.processEvents()
    assert T.QTest.qWaitForWindowExposed(host, 2000)
    host.activateWindow()
    native_active = (T.QTest.qWaitForWindowActive(host, 500)
                     and G.QGuiApplication.focusWindow() == host.windowHandle())
    record_property("native_window_focus_received", str(bool(native_active)))
    if native_active:
        # 先等待系统/QPA 激活同步到 Qt Widgets；已取得活动窗口时绝不调用 fallback。
        for _ in range(20):
            if app.activeWindow() is host:
                break
            T.QTest.qWait(10)
    fallback_used = not native_active or app.activeWindow() is not host
    record_property("qt_widgets_activation_fallback_used", str(fallback_used))
    record_property("focus_verification_scope", "Qt Widgets activation fallback" if fallback_used
                    else "Qt QPA activation without fallback")
    # 此入口维护真实的 Widgets 焦点链和 FocusIn/Out，不更改桌面系统输入焦点。
    if fallback_used:
        W.QApplication.setActiveWindow(host)
    assert app.activeWindow() is host
    # 两个等价起点→各自控件→另一个文本起点，实际比较平台遍历结果。
    for first, second in ((peer, native_box), (native_box, switch_peer), (switch_peer, switch)):
        W.QWidget.setTabOrder(first, second)
    behavior = app.styleHints().tabFocusBehavior()  # 只读；不替用户开启 macOS 完整键盘访问。
    record_property("tab_focus_behavior", str(behavior))
    assert isinstance(switch, W.QCheckBox)
    assert switch.focusPolicy() == native_box.focusPolicy(), "Switch 应保留 QCheckBox 的平台焦点策略"
    peer.setFocus(C.Qt.FocusReason.OtherFocusReason)
    assert peer.hasFocus() and app.focusWidget() is peer
    T.QTest.keyClick(peer, C.Qt.Key.Key_Tab)
    native_tab_target = app.focusWidget()
    native_tab_entered = native_tab_target is native_box and native_box.hasFocus()
    record_property("native_checkbox_tab_entered", str(native_tab_entered))
    record_property("native_tab_result", native_tab_target.objectName() if native_tab_target else "<none>")
    capture(host, "native-checkbox-after-tab.png")

    class FocusEvents(C.QObject):
        def __init__(self, parent):
            super().__init__(parent)
            self.received = []

        def eventFilter(self, obj, event):
            if event.type() in (C.QEvent.Type.FocusIn, C.QEvent.Type.FocusOut):
                self.received.append((event.type(), event.reason()))
            return False

    probe = FocusEvents(switch)
    switch.installEventFilter(probe)
    switch_peer.setFocus(C.Qt.FocusReason.OtherFocusReason)
    assert switch_peer.hasFocus() and app.focusWidget() is switch_peer
    T.QTest.keyClick(switch_peer, C.Qt.Key.Key_Tab)
    switch_tab_target = app.focusWidget()
    switch_tab_entered = switch_tab_target is switch and switch.hasFocus()
    record_property("switch_tab_entered", str(switch_tab_entered))
    record_property("switch_tab_result", switch_tab_target.objectName() if switch_tab_target else "<none>")
    capture(host, "switch-after-tab.png")

    # Qt 文档明确说明 macOS 等平台的 TabFocusBehavior 可只遍历文本/列表控件。
    # 如果原生复选框能被 Tab 选中（尤其是 AllControls），Switch 必须真正沿 Tab 链进入。
    # 若两者在平台限制下都被跳过，验证真实显式焦点路线，而不是把 Tab 失败记为通过。
    assert switch_tab_entered == native_tab_entered
    if behavior == C.Qt.TabFocusBehavior.TabFocusAllControls:
        assert native_tab_entered and switch_tab_entered
    if switch_tab_entered:
        record_property("switch_focus_path", "actual Tab traversal")
        assert (C.QEvent.Type.FocusIn, C.Qt.FocusReason.TabFocusReason) in probe.received
    else:
        assert behavior != C.Qt.TabFocusBehavior.TabFocusAllControls
        assert native_tab_target in (peer, switch_peer), "原生对照必须实际落在允许的文本起点"
        assert switch_tab_target in (peer, switch_peer), "不能把整个窗口失去焦点当作平台 Tab 限制"
        record_property("switch_focus_path", "explicit Qt setFocus; native and Switch skipped by platform Tab policy")
        switch.setFocus(C.Qt.FocusReason.OtherFocusReason)
        assert (C.QEvent.Type.FocusIn, C.Qt.FocusReason.OtherFocusReason) in probe.received
    # 不论 Tab 策略是否允许，都必须获得真实焦点、接受键盘 Space 并呈现可视焦点。
    assert switch.hasFocus() and app.focusWidget() is switch
    toggled = T.QSignalSpy(switch.toggled)
    T.QTest.keyClick(switch, C.Qt.Key.Key_Space)
    assert switch.isChecked() and switch.hasFocus() and (len(toggled) if PYQT5 else toggled.count()) == 1

    pal = G.QPalette()
    roles = G.QPalette.ColorRole
    for role, color in ((roles.Window, "black"), (roles.WindowText, "yellow"),
                        (roles.Text, "yellow"), (roles.Base, "black"),
                        (roles.ButtonText, "white"), (roles.Highlight, "cyan"),
                        (getattr(roles, "Accent", roles.Highlight), "cyan")):
        pal.setColor(role, G.QColor(color))
    switch.setPalette(pal)
    focused = capture(switch, "switch-focused-high-contrast.png")
    mid_y = int(switch.height() * focused.devicePixelRatio() / 2)

    def sample(x):
        return focused.pixelColor(int(x * focused.devicePixelRatio()), mid_y)

    assert sample(11) == G.QColor("cyan")  # on 轨道
    assert sample(31) == G.QColor("black")  # 对比拇指，仍可用位置判别状态

    # 焦点样式必须实际改变同一控件边界像素，不能仅有 native focusPolicy 声明。
    peer.setFocus(C.Qt.FocusReason.TabFocusReason)
    assert peer.hasFocus() and not switch.hasFocus() and switch.isChecked()
    assert any(kind == C.QEvent.Type.FocusOut for kind, reason in probe.received)
    blurred = capture(switch, "switch-unfocused-high-contrast.png")
    assert focused.size() == blurred.size()
    edge = max(2, round(4 * focused.devicePixelRatio()))
    edge_changes = sum(focused.pixelColor(x, y) != blurred.pixelColor(x, y)
                       for x in range(edge, focused.width() - edge) for y in range(edge))
    assert edge_changes >= 2, "聚焦时必须绘制可见的键盘焦点轮廓"
    record_property("focus_outline_changed_pixels", str(edge_changes))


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
