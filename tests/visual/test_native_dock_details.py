"""从真实 Qt 绘制结果核验业务表格、停靠面板和可拖分隔条，不安装业务 QSS。"""

from collections import Counter

import pytest
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from PySide6.QtTest import QTest

from sindreqtstyle import get_color, set_theme


@pytest.fixture
def app():
    instance = W.QApplication.instance() or W.QApplication([])
    yield instance
    set_theme("native")


def contrast(first, second):
    """按截图的两个不透明像素计算 sRGB 对比，不复用引擎的达标逻辑。"""
    def lum(color):
        channels = G.QColor(color).getRgbF()[:3]
        return sum(weight * (v / 12.92 if v <= 0.04045 else ((v + .055) / 1.055) ** 2.4)
                   for v, weight in zip(channels, (.2126, .7152, .0722)))
    low, high = sorted((lum(first), lum(second)))
    return (high + .05) / (low + .05)


def pixels(widget, rect):
    """按 Qt 的逻辑矩形采集原生控件像素；分数缩放时不越过截图边缘。"""
    image = widget.grab().toImage()
    dpr = image.devicePixelRatio()
    area = C.QRect(round(rect.x() * dpr), round(rect.y() * dpr),
                   round(rect.width() * dpr), round(rect.height() * dpr)).intersected(image.rect())
    assert not area.isEmpty()
    center = image.pixelColor(area.center()).name()
    colors = Counter(image.pixelColor(x, y).name() for x in range(area.left(), area.right() + 1)
                     for y in range(area.top(), area.bottom() + 1))
    return center, colors


@pytest.mark.parametrize("preset", ("modern", "premium", "studio"))
@pytest.mark.parametrize("mode", ("light", "dark"))
def test_native_item_group_and_dock_glyphs(app, preset, mode):
    """同页验证逐项勾选、分组标题和停靠按钮，而非独立 QCheckBox 或 Gallery 的外观。"""
    set_theme(preset, mode=mode, animation="none")
    win = W.QMainWindow()
    panel = W.QWidget()
    win.setCentralWidget(panel)
    layout = W.QVBoxLayout(panel)
    model = G.QStandardItemModel(win)
    model.appendRow(G.QStandardItem("读取记录"))
    model.item(0).setCheckable(True)
    for cls in (W.QListView, W.QTreeView, W.QTableView):
        view = cls()
        view.setModel(model)
        layout.addWidget(view)
    group = W.QGroupBox("自定义公差")
    group.setCheckable(True)
    group.setChecked(False)
    layout.addWidget(group)
    dock = W.QDockWidget("参数", win)
    dock.setWidget(W.QLabel("尺寸"))
    win.addDockWidget(C.Qt.DockWidgetArea.RightDockWidgetArea, dock)
    win.resize(580, 420)
    win.show()
    try:
        app.processEvents()
        for view in (panel.findChild(cls) for cls in (W.QListView, W.QTreeView, W.QTableView)):
            index = model.index(0, 0)
            option = W.QStyleOptionViewItem()
            view.initViewItemOption(option)
            view.itemDelegateForIndex(index).initStyleOption(option, index)
            option.rect = view.visualRect(index)
            box = view.style().subElementRect(W.QStyle.SubElement.SE_ItemViewItemCheckIndicator, option, view)
            inner, colors = pixels(view.viewport(), box)
            assert sum(n for color, n in colors.items() if contrast(color, inner) >= 3) >= 4
            QTest.mouseClick(view.viewport(), C.Qt.MouseButton.LeftButton, pos=box.center())
            assert model.item(0).checkState() == C.Qt.CheckState.Checked
            model.item(0).setCheckState(C.Qt.CheckState.Unchecked)
        option = W.QStyleOptionGroupBox()
        group.initStyleOption(option)
        box = group.style().subControlRect(W.QStyle.ComplexControl.CC_GroupBox, option,
                                           W.QStyle.SubControl.SC_GroupBoxCheckBox, group)
        assert group.rect().contains(box)
        inner, colors = pixels(group, box)
        assert sum(n for color, n in colors.items() if contrast(color, inner) >= 3) >= 4
        QTest.mouseClick(group, C.Qt.MouseButton.LeftButton, pos=box.center())
        assert group.isChecked()
        for name in ("qt_dockwidget_closebutton", "qt_dockwidget_floatbutton"):
            button = dock.findChild(W.QAbstractButton, name)
            assert button.isVisible()
            _, colors = pixels(dock, button.geometry())
            _, title = pixels(dock, C.QRect(0, button.y(), dock.width(), button.height()))
            background = title.most_common(1)[0][0]
            assert sum(n for color, n in colors.items() if contrast(color, background) >= 3) >= 4
    finally:
        win.close()


@pytest.mark.parametrize("orientation", (C.Qt.Orientation.Horizontal, C.Qt.Orientation.Vertical))
def test_separator_line_does_not_shrink_hit_area(app, orientation):
    """停靠栏、QSplitter 在两个方向都只绘一根线；自定义的宽命中带不被缩小。"""
    set_theme("premium", mode="dark", animation="none", titlebar=False)
    horizontal = orientation == C.Qt.Orientation.Horizontal
    win = W.QMainWindow()
    pair = W.QSplitter(orientation)
    pair.setHandleWidth(9)
    for text in ("第一组", "第二组"):
        pair.addWidget(W.QLabel(text))
    win.setCentralWidget(pair)
    dock = W.QDockWidget("复核", win)
    dock.setWidget(W.QLabel("测项"))
    side = C.Qt.DockWidgetArea.LeftDockWidgetArea if horizontal else C.Qt.DockWidgetArea.TopDockWidgetArea
    win.addDockWidget(side, dock)
    win.resize(560, 350)
    win.show()
    try:
        app.processEvents()
        # 两个逻辑矩形取各自接缝的中段，不采样内容、阴影或交叉点。
        dg, cg = dock.geometry(), pair.geometry()
        handle = pair.handle(1)
        hg = handle.geometry().translated(pair.pos())
        if horizontal:
            seam = C.QRect(dg.right() + 1, dg.center().y(), cg.left() - dg.right() - 1, 1)
            grip = C.QRect(hg.left(), hg.center().y(), hg.width(), 1)
        else:
            seam = C.QRect(dg.center().x(), dg.bottom() + 1, 1, cg.top() - dg.bottom() - 1)
            grip = C.QRect(hg.center().x(), hg.top(), 1, hg.height())
        width = C.QRect.width if horizontal else C.QRect.height
        assert width(grip) == 9 and width(seam) >= 3
        for band in (seam, grip):
            _, colors = pixels(win, band)
            # 允许光标已悬停和分数 DPR 的抗锯齿。细线必须实际可见，大片区域仍是窗底。
            background = G.QColor(get_color("window")).name()
            surface = colors[background]
            assert surface > sum(colors.values()) / 2
            assert any(contrast(color, background) > 1.1 for color in colors)
    finally:
        win.close()
