"""从公开入口验证 Qt 控件行为与可读性，不以静态 QSS 条数代替运行测试。"""

from sindreqtstyle._qt import PYQT5, QtCore, QtGui, QtWidgets
if PYQT5:
    from PyQt5 import QtTest
else:
    from PySide6 import QtTest
import pytest

from sindreqtstyle import set_theme


@pytest.fixture(scope="module")
def app():
    """复用 GUI 线程中的唯一应用，让无显示器 CI 也可以用 offscreen 插件运行。"""
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def themed(app):
    """只测原生控件，不把标题栏或运动模糊引入几何和像素断言。"""
    set_theme("modern", mode="light", density="normal", titlebar=False, animation="none")
    yield app
    set_theme("native")
    app.processEvents()


def test_native_inventory(themed):
    """渲染实际控件；QToolTip 为静态服务，QWidget/QDialog/主窗口另行覆盖。"""
    # 覆盖选择自带项的便捷组件和使用模型的基础视图，两者都须可显示。
    classes = (
        "QPushButton QToolButton QCheckBox QRadioButton QLineEdit QTextEdit "
        "QPlainTextEdit QSpinBox QDoubleSpinBox QComboBox QSlider QScrollBar "
        "QProgressBar QGroupBox QFrame QScrollArea QTabWidget QTabBar QTableWidget "
        "QTableView QHeaderView QTreeWidget QTreeView QListWidget QListView QMenu "
        "QMenuBar QToolBar QStatusBar QDockWidget QMainWindow QDialog QWidget "
        "QMessageBox QCalendarWidget QDateTimeEdit QDial QLCDNumber QToolBox "
        "QMdiArea QMdiSubWindow QWizard"
    ).split()
    for name in classes:
        cls = getattr(QtWidgets, name)
        widget = cls(QtCore.Qt.Horizontal) if name == "QHeaderView" else cls()
        widget.ensurePolished()
        widget.resize(230, 120)
        assert not widget.grab().isNull(), name
        widget.close()
    QtWidgets.QToolTip.showText(QtCore.QPoint(5, 5), "Sample")
    themed.processEvents()
    QtWidgets.QToolTip.hideText()


def test_fields_keep_interaction_and_inner_editors(themed):
    """验证可编辑下拉、数值输入及只读状态的真实事件，不依赖不同样式的截图外观。"""
    page = QtWidgets.QWidget()
    layout = QtWidgets.QFormLayout(page)
    combo, number, entry = QtWidgets.QComboBox(), QtWidgets.QSpinBox(), QtWidgets.QLineEdit()
    combo.setEditable(True)
    combo.addItems(["Alpha", "Beta"])
    number.setRange(-30, 30)
    number.setValue(4)
    layout.addRow("Combo", combo)
    layout.addRow("Number", number)
    layout.addRow("Input", entry)
    page.show()
    themed.processEvents()
    assert combo.lineEdit().isVisible() and number.lineEdit().isVisible()
    for outer in (number, combo):
        editor = outer.lineEdit()
        assert outer.rect().contains(editor.geometry())
        assert editor.height() >= editor.fontMetrics().height()
    number.setFocus()
    QtTest.QTest.keyClick(number, QtCore.Qt.Key_Up)
    assert number.value() == 5
    combo.lineEdit().selectAll()
    QtTest.QTest.keyClicks(combo.lineEdit(), "editable")
    assert combo.currentText() == "editable"
    entry.setText("fixed")
    entry.setReadOnly(True)
    QtTest.QTest.keyClicks(entry, "x")
    assert entry.text() == "fixed"
    page.close()


def test_button_press_default_and_disabled(themed):
    """默认按钮还可用 Enter；按压核心是位移和颜色，控件本身不可改变布局。"""
    dialog = QtWidgets.QDialog()
    layout = QtWidgets.QVBoxLayout(dialog)
    button = QtWidgets.QPushButton("Apply")
    button.setProperty("sindreRole", "primary")
    button.setDefault(True)
    entry = QtWidgets.QLineEdit()
    layout.addWidget(entry)
    layout.addWidget(button)
    dialog.show()
    themed.processEvents()
    spy = QtTest.QSignalSpy(button.clicked)
    entry.setFocus()
    QtTest.QTest.keyClick(entry, QtCore.Qt.Key_Return)
    assert (len(spy) if PYQT5 else spy.count()) == 1
    before_rect, up = button.geometry(), button.grab().toImage()
    QtTest.QTest.mousePress(button, QtCore.Qt.LeftButton)
    themed.processEvents()
    assert button.isDown() and button.geometry() == before_rect
    assert up != button.grab().toImage()
    QtTest.QTest.mouseRelease(button, QtCore.Qt.LeftButton)
    assert (len(spy) if PYQT5 else spy.count()) == 2
    button.setDisabled(True)
    QtTest.QTest.mouseClick(button, QtCore.Qt.LeftButton)
    assert (len(spy) if PYQT5 else spy.count()) == 2
    dialog.close()


def test_checkbox_radio_slider_tree_and_tabs(themed):
    """键盘、互斥选择、树节点、标签页仍由 Qt 控件管理。"""
    page = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(page)
    cb = QtWidgets.QCheckBox("Tristate")
    cb.setTristate(True)
    a, b = QtWidgets.QRadioButton("A"), QtWidgets.QRadioButton("B")
    tree = QtWidgets.QTreeWidget()
    root = QtWidgets.QTreeWidgetItem(tree, ["Root"])
    child = QtWidgets.QTreeWidgetItem(root, ["Child"])
    tabs = QtWidgets.QTabWidget()
    tabs.addTab(QtWidgets.QWidget(), "One")
    tabs.addTab(QtWidgets.QWidget(), "Two")
    slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
    slider.setRange(0, 20)
    slider.setValue(5)
    for widget in (cb, a, b, slider, tree, tabs):
        layout.addWidget(widget)
    page.show()
    themed.processEvents()
    QtTest.QTest.keyClick(cb, QtCore.Qt.Key_Space)
    assert cb.checkState() == QtCore.Qt.PartiallyChecked
    QtTest.QTest.keyClick(cb, QtCore.Qt.Key_Space)
    assert cb.isChecked() and cb.checkState() == QtCore.Qt.Checked
    a.click()
    b.click()
    assert b.isChecked() and not a.isChecked()
    QtTest.QTest.keyClick(slider, QtCore.Qt.Key_Right)
    assert slider.value() == 6
    tree.setCurrentItem(root)
    QtTest.QTest.keyClick(tree, QtCore.Qt.Key_Right)
    assert root.isExpanded() and not tree.visualItemRect(child).isEmpty()
    QtTest.QTest.mouseClick(tabs.tabBar(), QtCore.Qt.LeftButton, pos=tabs.tabBar().tabRect(1).center())
    assert tabs.currentIndex() == 1
    page.close()


@pytest.mark.parametrize("density", ["compact", "normal", "comfortable"])
def test_density_hidpi_and_reserved_area(app, density):
    """字体不裁切，下拉和上下箭头留有实际可用的点击空间；允许系统字体自然撑大。"""
    set_theme("studio", mode="dark", density=density, titlebar=False, animation="none")
    try:
        target_height = {"compact": 26, "normal": 32, "comfortable": 40}[density]
        for control in (QtWidgets.QPushButton("Apply"), QtWidgets.QLineEdit(), QtWidgets.QSpinBox(), QtWidgets.QComboBox()):
            assert control.sizeHint().height() >= target_height - 1
        for direction in (QtCore.Qt.LeftToRight, QtCore.Qt.RightToLeft):
            box = QtWidgets.QComboBox()
            box.addItem("Calibre 2.4 / A")
            box.setEditable(True)
            box.setLayoutDirection(direction)
            box.resize(max(180, box.sizeHint().width()), box.sizeHint().height())
            box.show()
            app.processEvents()
            opt = QtWidgets.QStyleOptionComboBox()
            box.initStyleOption(opt)
            arrow = box.style().subControlRect(QtWidgets.QStyle.CC_ComboBox, opt,
                                                QtWidgets.QStyle.SC_ComboBoxArrow, box)
            assert arrow.width() >= 8 and arrow.height() >= 8
            assert box.rect().contains(arrow.center())
            assert not box.lineEdit().geometry().contains(arrow.center()), (density, direction)
            assert box.lineEdit().height() >= box.fontMetrics().height()
            # 逻辑像素不依赖屏幕倍率；实际 1.5x 机器/插件另行运行同一组测试。
            pix = box.grab()
            assert pix.devicePixelRatio() >= 1.0 and not pix.isNull()
            box.close()
    finally:
        set_theme("native")


@pytest.mark.parametrize("density,target", [("compact", 26), ("normal", 32), ("comfortable", 40)])
def test_spin_family_control_height_and_hit_rects(app, density, target):
    """数值和日期输入的本体/可点击区域由统一盒模型决定，不依赖平台额外行框。"""
    set_theme("modern", mode="light", density=density, titlebar=False, animation="none")
    try:
        for widget_type in (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox, QtWidgets.QDateTimeEdit):
            for large_font in (False, True):
                widget = widget_type()
                if large_font:
                    font = widget.font()
                    font.setPointSize(22)
                    widget.setFont(font)
                widget.resize(max(200, widget.sizeHint().width()), widget.sizeHint().height())
                widget.show()
                app.processEvents()
                context = (widget_type.__name__, density, large_font)
                assert widget.sizeHint().height() >= target, context
                assert widget.minimumHeight() >= target, context
                assert widget.lineEdit().height() >= widget.lineEdit().fontMetrics().height(), context
                option = QtWidgets.QStyleOptionSpinBox()
                widget.initStyleOption(option)
                up, down = (
                    widget.style().subControlRect(QtWidgets.QStyle.CC_SpinBox, option, button, widget)
                    for button in (QtWidgets.QStyle.SC_SpinBoxUp, QtWidgets.QStyle.SC_SpinBoxDown)
                )
                assert min(up.height(), down.height()) >= 11, context
                assert widget.rect().contains(up.center()) and widget.rect().contains(down.center()), context
                assert not up.intersects(down), context
                if widget_type is not QtWidgets.QDateTimeEdit:
                    widget.setRange(-10, 10)
                    widget.setValue(0)
                    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, pos=up.center())
                    assert widget.value() == pytest.approx(widget.singleStep()), context
                    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, pos=down.center())
                    assert widget.value() == pytest.approx(0), context
                widget.close()
    finally:
        set_theme("native")


def test_viewport_policy_preserves_business_intent(themed):
    """全局样式不得安装渲染特效，也不能顶替业务窗口自己的 QSS 或 model 数据。"""
    page = QtWidgets.QMainWindow()
    frame = QtWidgets.QFrame()
    frame.setObjectName("appCanvas")
    frame.setStyleSheet("QFrame#appCanvas { background: #0b323d; }")
    page.setCentralWidget(frame)
    table = QtWidgets.QTableWidget(1, 1, frame)
    table.setFocusPolicy(QtCore.Qt.NoFocus)
    table.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
    table.resize(170, 75)
    cell = QtWidgets.QTableWidgetItem("Model color")
    cell.setBackground(QtGui.QColor("#d8b147"))
    table.setItem(0, 0, cell)
    page.resize(360, 170)
    page.show()
    themed.processEvents()
    # 从实际像素复核模型背景色，而不只检查 model 的返回值。
    rect = table.visualItemRect(cell)
    assert rect.isValid()
    image = table.viewport().grab().toImage()
    dpr = image.devicePixelRatio()
    sample = image.pixelColor(int((rect.right() - 5) * dpr), int(rect.center().y() * dpr))
    assert max(abs(a-b) for a, b in zip(sample.getRgb()[:3], (216, 177, 71))) <= 3
    assert frame.graphicsEffect() is None and table.viewport().graphicsEffect() is None
    assert frame.styleSheet().endswith("background: #0b323d; }")
    page.close()


def test_scrollbar_step_buttons_and_view_state(themed):
    """不以隐藏步进箭头来换取外观；验证两个方向的原生命中与步进行为。"""
    for orientation in (QtCore.Qt.Horizontal, QtCore.Qt.Vertical):
        bar = QtWidgets.QScrollBar(orientation)
        bar.setRange(0, 100)
        bar.setSingleStep(3)
        bar.setValue(20)
        bar.resize(180, 12) if orientation == QtCore.Qt.Horizontal else bar.resize(12, 180)
        bar.show()
        themed.processEvents()
        opt = QtWidgets.QStyleOptionSlider()
        bar.initStyleOption(opt)
        for target, expected in ((QtWidgets.QStyle.SC_ScrollBarAddLine, 23),
                                 (QtWidgets.QStyle.SC_ScrollBarSubLine, 20)):
            rect = bar.style().subControlRect(QtWidgets.QStyle.CC_ScrollBar, opt, target, bar)
            assert rect.isValid()
            QtTest.QTest.mouseClick(bar, QtCore.Qt.LeftButton, pos=rect.center())
            assert bar.value() == expected, (orientation, target, rect)
        bar.close()


def test_explicit_no_frame_is_preserved(themed):
    """应用可自主去掉内层滚动/编辑区边框；常规有框容器不受影响。"""
    for widget_type in (QtWidgets.QScrollArea, QtWidgets.QTableView, QtWidgets.QTextEdit):
        no_frame, framed = widget_type(), widget_type()
        no_frame.setFrameShape(QtWidgets.QFrame.NoFrame)
        framed.setFrameShape(QtWidgets.QFrame.StyledPanel)
        no_frame.ensurePolished()
        framed.ensurePolished()
        assert no_frame.frameWidth() == 0, widget_type
        assert framed.frameWidth() > 0, widget_type


@pytest.mark.parametrize("density,target", [("compact", 26), ("normal", 32), ("comfortable", 40)])
def test_item_views_native_layout_focus_and_host_hint(app, density, target):
    """创建在主题应用前后的原生视图，校验绘画矩形、点击和热切换不会互相错位。"""
    before = QtWidgets.QListWidget()
    before.addItems(["First", "Second", "Third"])
    before.resize(220, 180)
    before.show()
    app.processEvents()
    original_delegate = before.itemDelegate()
    model = before.model()
    try:
        set_theme("premium", mode="light", density=density, titlebar=False)
        after = QtWidgets.QListWidget()
        after.resize(220, 190)
        after.addItems(["First", "Second", "Third"])
        after.show()
        tree = QtWidgets.QTreeWidget()
        tree.setColumnCount(2)
        tree.setHeaderLabels(["Document", "Type"])
        root = QtWidgets.QTreeWidgetItem(tree, ["Part", "Input"])
        child = QtWidgets.QTreeWidgetItem(root, ["Child", "STL"])
        child.setFlags(child.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
        child.setCheckState(0, QtCore.Qt.CheckState.Checked)
        root.setExpanded(True)
        tree.resize(320, 220)
        tree.show()
        app.processEvents()
        QtTest.QTest.qWait(20)
        for view in (before, after):
            rows = [view.visualItemRect(view.item(i)) for i in range(3)]
            assert rows[0].height() >= target - 2
            assert not rows[0].intersects(rows[1])
            assert not rows[1].intersects(rows[2])
            for i, rect in enumerate(rows):
                assert view.itemAt(rect.center()) == view.item(i)
            view.setCurrentRow(0)
            view.setFocus()
            QtTest.QTest.keyClick(view, QtCore.Qt.Key.Key_Down)
            assert view.currentRow() == 1
            assert view.item(1).isSelected()
            QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.LeftButton, pos=rows[2].center())
            assert view.currentRow() == 2
            # 常规未选中的业务行颜色必须能透出；避免透明 QSS 边框吞掉 BackgroundRole。
            color = QtGui.QColor("#D8B147")
            view.item(0).setBackground(color)
            QtTest.QTest.mouseMove(view.viewport(),
                                   QtCore.QPoint(3, view.viewport().height()-3))
            QtWidgets.QApplication.sendEvent(view.viewport(), QtCore.QEvent(QtCore.QEvent.Type.Leave))
            app.processEvents()
            first = view.visualItemRect(view.item(0))
            image = view.viewport().grab().toImage()
            point = first.center()
            dpr = image.devicePixelRatio()
            assert image.pixelColor(int((first.right() - 12) * dpr), int(point.y() * dpr)) == color
            other = QtWidgets.QLineEdit()
            other.show()
            other.setFocus()
            app.processEvents()
            # 模型不变、选中行仍然存在；焦点变化本身不会改变布局。
            assert view.currentRow() == 2
            assert view.visualItemRect(view.item(2)) == rows[2]
            other.close()
        # 非默认 delegate/model 不被接管；图标采用宿主自己的网格布局，模型显式尺寸原样保留。
        assert before.itemDelegate() is original_delegate and before.model() is model
        after.item(0).setSizeHint(QtCore.QSize(100, 25))
        after.doItemsLayout()
        assert after.visualItemRect(after.item(0)).height() == 25
        icons = QtWidgets.QListWidget()
        icons.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        icons.setGridSize(QtCore.QSize(56, 42))
        icons.addItems(["One", "Two", "Three"])
        icons.resize(230, 140)
        icons.show()
        app.processEvents()
        QtTest.QTest.qWait(10)
        assert icons.gridSize() == QtCore.QSize(56, 42)
        assert icons.visualItemRect(icons.item(0)).width() <= 56
        # 已经显示的列表在业务运行时切换为小图标网格；必须从列表 QSS 恢复图标尺寸。
        before.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        before.setGridSize(QtCore.QSize(52, 22))
        app.processEvents()
        QtTest.QTest.qWait(20)
        icon_row = before.visualItemRect(before.item(0))
        assert icon_row.height() <= 22
        assert not icon_row.intersects(before.visualItemRect(before.item(1)))
        before.setViewMode(QtWidgets.QListView.ViewMode.ListMode)
        before.setGridSize(QtCore.QSize())
        app.processEvents()
        QtTest.QTest.qWait(20)
        assert before.visualItemRect(before.item(0)).height() >= target - 2
        rects = [tree.visualItemRect(x) for x in (root, child)]
        assert not rects[0].intersects(rects[1])
        assert rects[1].height() >= target - 4
        tree.setCurrentItem(root)
        child.setBackground(1, QtGui.QBrush(QtGui.QColor("#D8B147")))
        QtTest.QTest.mouseMove(tree.viewport(), QtCore.QPoint(3,tree.viewport().height()-3))
        QtWidgets.QApplication.sendEvent(tree.viewport(), QtCore.QEvent(QtCore.QEvent.Type.Leave))
        tree.setFocus()
        app.processEvents()
        column = tree.visualRect(tree.indexFromItem(child, 1))
        img = tree.viewport().grab().toImage()
        dpr = img.devicePixelRatio()
        assert img.pixelColor(int((column.right() - 10) * dpr), int(column.center().y()*dpr)) == QtGui.QColor("#D8B147")
        tree.setCurrentItem(root)
        tree.setFocus()
        QtTest.QTest.keyClick(tree, QtCore.Qt.Key.Key_Left)
        assert not root.isExpanded()
        QtTest.QTest.keyClick(tree, QtCore.Qt.Key.Key_Right)
        assert root.isExpanded()
        before.setFont(QtGui.QFont(before.font().family(), 20))
        app.processEvents()
        QtTest.QTest.qWait(10)
        assert before.visualItemRect(before.item(0)).height() >= before.fontMetrics().height()
        assert not before.visualItemRect(before.item(0)).intersects(before.visualItemRect(before.item(1)))
        # 热切换保留选中项与原生模型，再恢复原生布局。
        set_theme("studio", mode="dark", density="compact", titlebar=False)
        app.processEvents()
        QtTest.QTest.qWait(10)
        assert before.currentRow() == 2 and after.currentRow() == 2
        set_theme("native")
        app.processEvents()
        QtTest.QTest.qWait(10)
        assert before.itemDelegate() is original_delegate and before.model() is model
        assert not after.visualItemRect(after.item(1)).intersects(after.visualItemRect(after.item(2)))
        assert not icons.visualItemRect(icons.item(0)).intersects(icons.visualItemRect(icons.item(1)))
        after.close()
        tree.close()
        icons.close()
    finally:
        before.close()
        set_theme("native")
