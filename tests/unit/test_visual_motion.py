"""在真实 QApplication 中验证原创资源、状态反馈及清理；不依赖 pytest-qt。"""

import json

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QLineEdit, QProgressBar, QPushButton,
    QRadioButton, QSlider, QTabBar, QToolButton, QVBoxLayout, QWidget,
)

from sindreqtstyle.animation import Feedback, MotionManager
from sindreqtstyle.icons import NAMES, get_icon


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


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
    m = MotionManager(qapp)
    m.configure(dict(accent="#126B64", focus="#12685F", surface_alt="#E9EDEF", radius=5,
                     animation="mechanical", duration_ms=90))
    yield host, m, controls
    m.restore()
    host.close()
    host.deleteLater()
    m.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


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
    QTest.qWait(240)
    assert host.findChildren(Feedback) == []


def test_focus_keyboard_press_slider_and_event_passthrough(rig):
    _, m, (button, _, _, _, field, slider, _, _) = rig
    field.setFocus()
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
    QTest.qWait(220)
    assert host.findChildren(Feedback) == []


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
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, d)
    QVBoxLayout(d).addWidget(box)
    d.show()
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
    manager = MotionManager(qapp)
    manager.configure(dict(accent="#3858A9", animation="subtle", radius=5))
    # 应用没有保存 C++ 内部 QTabBar 的 Python 引用，仍应收到第一次业务切换。
    gc.collect()
    tabs.setCurrentIndex(1)
    layer = manager.existing(tabs.tabBar())
    assert layer is not None and layer.kind == "tab"
    tabs.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not manager.connected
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
    assert len(records) == 2
    for i in range(1000):
        manager.configure(dict(accent="#256D90", animation=("spring", "subtle", "mechanical")[i % 3]))
    assert records.keys() == manager.connected.keys()
    assert all(manager.connected[key][1] is handle for key, handle in records.items())
    tabs.setCurrentIndex(1)
    progress.setValue(83)
    assert len(progress.findChildren(Feedback)) == 1
    manager.configure({"animation": "none"})
    assert not manager.connected
