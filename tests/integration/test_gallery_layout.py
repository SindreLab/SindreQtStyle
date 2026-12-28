"""工作台在常用逻辑宽度下不得把实际原生控件拉成巨大空洞。"""

from PySide6 import QtCore as C, QtWidgets as W

from sindreqtstyle import set_theme, show_gallery, show_theme_editor


def test_gallery_fields_and_editor_natural_geometry():
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("modern", mode="light", titlebar=False)
    window = show_gallery()
    try:
        window.resize(1920, 1080)
        window.nav.setCurrentRow(1)
        app.processEvents()
        page = window.indexed[1]
        row = page.findChild(W.QWidget, "inputDimensionRow")
        spin = page.findChild(W.QSpinBox, "inputHoleCount")
        fine = page.findChild(W.QDoubleSpinBox, "inputTolerance")
        form = row.parentWidget().layout()
        label = form.labelForField(row)
        center = lambda widget: widget.mapTo(page, widget.rect().center()).y()
        # Font metrics vary slightly between platform styles while the row
        # remains vertically aligned.
        assert abs(center(label) - center(spin)) <= 8
        assert row.height() <= max(spin.height(), fine.height()) + 4
        assert spin.width() <= 130 and fine.width() <= 160
        assert page.findChild(W.QTabWidget).width() <= 1120
        assert max(field.width() for field in page.findChildren(W.QLineEdit)
                   if not isinstance(field.parentWidget(), W.QAbstractSpinBox)) <= 420
        window.nav.setCurrentRow(5)
        app.processEvents()
        editor = window.editor
        expected = (W.QBoxLayout.Direction.LeftToRight if editor.width() >= 820
                    else W.QBoxLayout.Direction.TopToBottom)
        assert editor.groups_layout.direction() == expected
        assert all(field.width() <= 330 for field in editor.fields.values())
        window.resize(810, 820)
        window.nav.setCurrentRow(1)
        for _ in range(4):
            app.processEvents()
        panel = page.findChild(W.QTabWidget).currentWidget()
        expected = (W.QBoxLayout.Direction.LeftToRight if panel.width() >= 760
                    else W.QBoxLayout.Direction.TopToBottom)
        assert panel.columns.direction() == expected
        assert row.height() <= max(spin.height(), fine.height()) + 4
        assert -6 <= center(spin) - center(label) <= 50
        standalone = show_theme_editor()
        for width in (900, 540):
            standalone.resize(width, 760)
            for _ in range(4):
                app.processEvents()
            assert all(group.height() >= group.minimumSizeHint().height()
                       for group in standalone.findChildren(W.QGroupBox))
            expected = (W.QBoxLayout.Direction.LeftToRight if standalone.width() >= 820
                        else W.QBoxLayout.Direction.TopToBottom)
            assert standalone.groups_layout.direction() == expected
        standalone.close()
    finally:
        window.close()
        window.deleteLater()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_data_and_document_views_have_meaningful_bounded_samples():
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("studio", mode="dark", titlebar=False)
    window = show_gallery()
    try:
        window.resize(1920, 1080)
        window.nav.setCurrentRow(2)
        app.processEvents()
        data = window.indexed[2]
        table = data.findChild(W.QTableView)
        assert table.model().rowCount() == 8
        assert 200 <= table.height() <= 495
        assert table.width() <= 1120
        window.nav.setCurrentRow(3)
        app.processEvents()
        mdi = window.indexed[3].findChild(W.QMdiArea)
        assert len(mdi.subWindowList()) == 2
        assert 250 <= mdi.height() <= 455
        window.nav.setCurrentRow(4)
        app.processEvents()
        assert window.indexed[4].findChild(W.QTabWidget).width() <= 1120
    finally:
        window.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_material_drawing_controls_keep_state_and_table_rows_visible():
    """按 Qt 按键/鼠标实际切换视图、调整孔型、记录复核；视觉检验不是只比图片字节。"""
    from PySide6.QtTest import QTest
    from sindreqtstyle.widgets.plate import Drawing

    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="dark", titlebar=False)
    window = show_gallery()
    try:
        window.resize(1280, 820)
        app.processEvents()
        page = window.indexed[0]
        canvas = page.findChild(Drawing, "technicalDrawing")
        initial = canvas.grab().toImage()
        plan = page.findChild(W.QToolButton, "galleryViewPlan")
        plan.setFocus()
        QTest.keyClick(plan, C.Qt.Key.Key_Space)
        assert plan.isChecked() and canvas.plan
        assert canvas.grab().toImage() != initial
        pattern = page.findChild(W.QComboBox, "galleryHolePattern")
        pattern.setFocus()
        QTest.keyClick(pattern, C.Qt.Key.Key_Down)
        assert canvas.holes == 4
        assert any(x.text() == "4 × Ø8 mm" for x in page.findChildren(W.QLabel))
        iso = page.findChild(W.QToolButton, "galleryViewIso")
        QTest.mouseClick(iso, C.Qt.MouseButton.LeftButton)
        assert iso.isChecked() and not plan.isChecked() and not canvas.plan
        record = window.records
        assert record.rowAt(record.viewport().height() - 1) in (-1, 4)
        last_row = record.visualItemRect(record.item(4, 0))
        assert record.viewport().rect().contains(last_row.center())
        button = next(x for x in page.findChildren(W.QPushButton) if x.text() == "记录复核")
        QTest.mouseClick(button, C.Qt.MouseButton.LeftButton)
        assert record.rowCount() == 6 and window.record_total.text().startswith("6 项")
        set_theme("studio", mode="light", titlebar=False)
        app.processEvents()
        assert canvas.holes == 4 and record.rowCount() == 6
    finally:
        window.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_native_group_legend_remains_clickable_with_material_chrome():
    """新的内置标题位置必须仍由 Qt 命中，而不只是画出一个假标题。"""
    from PySide6.QtTest import QTest

    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="light", titlebar=False)
    group = W.QGroupBox("启用尺寸")
    group.setCheckable(True)
    child = W.QLineEdit("24.02")
    W.QVBoxLayout(group).addWidget(child)
    group.show()
    try:
        app.processEvents()
        option = W.QStyleOptionGroupBox()
        group.initStyleOption(option)
        rect = group.style().subControlRect(
            W.QStyle.ComplexControl.CC_GroupBox, option,
            W.QStyle.SubControl.SC_GroupBoxCheckBox, group)
        assert rect.isValid() and not rect.intersects(child.geometry())
        QTest.mouseClick(group, C.Qt.MouseButton.LeftButton, pos=rect.center())
        assert not group.isChecked() and not child.isEnabled()
        QTest.mouseClick(group, C.Qt.MouseButton.LeftButton, pos=rect.center())
        assert group.isChecked() and child.isEnabled()
    finally:
        group.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_sample_controls_update_reading_and_restore_without_resetting_nav():
    from PySide6.QtTest import QTest

    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="dark", titlebar=False)
    win = show_gallery()
    try:
        win.nav.setCurrentRow(1)
        tabs = win.indexed[1].findChild(W.QTabWidget)
        tabs.setCurrentIndex(1)
        app.processEvents()
        pane = tabs.currentWidget()
        value = pane.findChild(W.QLabel, "measurementValue")
        cursor = pane.findChild(W.QScrollBar, "measurementPoint")
        assert value.text() == "24.02" and cursor.focusPolicy() == C.Qt.FocusPolicy.StrongFocus
        cursor.setFocus()
        QTest.keyClick(cursor, C.Qt.Key.Key_End)
        assert value.text() == "36.04"
        cut = next(x for x in pane.findChildren(W.QRadioButton) if x.text() == "剖视")
        QTest.mouseClick(cut, C.Qt.MouseButton.LeftButton)
        assert value.text() == "36.06"
        assert any(x.text() == "超出公差" for x in pane.findChildren(W.QLabel))
        pin = next(x for x in pane.findChildren(W.QPushButton) if x.text() == "固定测点")
        pin.click()
        assert not cursor.isEnabled()
        reset = next(x for x in pane.findChildren(W.QPushButton) if x.text() == "还原设置")
        reset.click()
        assert value.text() == "24.02" and cursor.isEnabled() and not reset.isEnabled()
        win.resize(840, 620)
        for _ in range(4):
            app.processEvents()
        expected = (W.QBoxLayout.Direction.LeftToRight if pane.width() >= 760
                    else W.QBoxLayout.Direction.TopToBottom)
        assert pane.columns.direction() == expected
        # 内容区可能受页面最小宽度约束而保持双列，也可能切换为上下排列。
        first, second = (pane.columns.itemAt(i).widget() for i in range(2))
        if expected == W.QBoxLayout.Direction.TopToBottom:
            assert second.y() >= first.y() + first.height()
        else:
            assert (second.x() >= first.x() + first.width() or
                    first.x() >= second.x() + second.width())
        assert first.width() <= pane.width() and second.width() <= pane.width()
        assert all(w.height() >= w.minimumSizeHint().height() for w in (first, second))
    finally:
        win.close()
        win.deleteLater()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_catalog_filters_selection_saves_for_this_window_and_empty_results():
    from PySide6.QtTest import QTest
    from sindreqtstyle.widgets import Badge, Loading, SearchInput, SegmentedControl, Switch

    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="light", titlebar=False)
    win = show_gallery()
    try:
        win.nav.setCurrentRow(4)
        app.processEvents()
        pane = win.indexed[4].findChild(W.QTabWidget).currentWidget()
        results = pane.findChild(W.QTableWidget)
        badge, search = pane.findChild(Badge), pane.findChild(SearchInput)
        filters = pane.findChild(SegmentedControl)
        selected = pane.findChild(W.QLabel, "catalogTitle")
        save = next(x for x in pane.findChildren(W.QPushButton) if x.text() == "标记为已复核")
        read = next(x for x in pane.findChildren(W.QPushButton) if x.text() == "重新读取列表")
        local = next(x for x in pane.findChildren(Switch) if "仅当前工件" in x.text())
        assert results.rowCount() == 5 and save.isEnabled()
        local.click()
        assert results.rowCount() == 3
        filters.set_index(1)
        assert results.rowCount() == 2
        QTest.mouseClick(save, C.Qt.MouseButton.LeftButton)
        assert results.rowCount() == 1 and "中心孔" in selected.text()
        filters.set_index(2)
        search.setText("定位法兰")
        assert results.rowCount() == 1 and badge.text() == "已复核" and not save.isEnabled()
        search.setText("不存在")
        assert not results.rowCount() and not save.isEnabled() and selected.text() == "没有匹配的图纸"
        search.clear()
        read.click()
        assert not read.isEnabled() and pane.findChild(Loading).isVisible()
        QTest.qWait(650)
        assert read.isEnabled() and not pane.findChild(Loading).isVisible() and results.rowCount() == 2
    finally:
        win.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_palette_empty_search_stays_editable_and_clear_restores_keyboard():
    from PySide6.QtTest import QTest
    from sindreqtstyle.widgets import CommandPalette

    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="dark", titlebar=False)
    palette = CommandPalette(["查找图纸", "创建记录", "Open report"])
    empty_palette = CommandPalette([])
    selections = []
    palette.selected.connect(selections.append)
    try:
        palette.show()
        app.processEvents()
        # 无输入 seat 的 Wayland/不带窗口管理器的 X11 不一定会激活窗口。
        # focusWidget 是窗口激活后真正接收键盘的子控件；已激活时还必须有全局焦点。
        assert palette.focusWidget() is palette.search
        if palette.isActiveWindow():
            assert app.focusWidget() is palette.search and palette.search.hasFocus()
        QTest.keyClicks(palette.focusWidget(), "not-found")
        assert palette.empty.isVisible() and palette.empty_title.text() == "没有匹配的命令"
        assert palette.search.text() == "not-found" and palette.clear_search.isVisible()
        assert palette.focusWidget() is palette.search
        if palette.isActiveWindow():
            assert app.focusWidget() is palette.search and palette.search.hasFocus()
        QTest.keyClick(palette.focusWidget(), C.Qt.Key.Key_Return)
        assert palette.isVisible() and not selections

        # 先让清除按钮得到窗口内焦点，验证点击确实将焦点交还，而非原焦点恰好未变。
        palette.clear_search.setFocus(C.Qt.FocusReason.TabFocusReason)
        assert palette.focusWidget() is palette.clear_search
        QTest.mouseClick(palette.clear_search, C.Qt.MouseButton.LeftButton)
        app.processEvents()
        assert not palette.search.text() and palette.commands.isVisible()
        assert palette.focusWidget() is palette.search
        if palette.isActiveWindow():
            assert app.focusWidget() is palette.search and palette.search.hasFocus()
        QTest.keyClicks(palette.focusWidget(), "report")
        assert palette.search.text() == "report"
        assert palette.commands.currentItem().text() == "Open report"
        QTest.keyClick(palette.focusWidget(), C.Qt.Key.Key_Return)
        assert selections == ["Open report"] and not palette.isVisible()
        empty_palette.show()
        app.processEvents()
        assert empty_palette.empty.isVisible() and not empty_palette.clear_search.isVisible()
        assert empty_palette.empty_title.text() == "暂无可用命令"
        QTest.keyClick(empty_palette, C.Qt.Key.Key_Escape)
        assert not empty_palette.isVisible()
    finally:
        palette.close()
        empty_palette.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)


def test_gallery_toolbar_follows_the_current_page_and_controls_stay_clickable():
    """外观属于窗口，文档工具跟随页面；切页不显示上一页的文件名。"""
    from sindreqtstyle import set_theme, show_gallery
    app = W.QApplication.instance() or W.QApplication([])
    set_theme("premium", mode="light", titlebar=False)
    win = show_gallery()
    try:
        win.nav.setCurrentRow(1)
        app.processEvents()
        assert win.document_key.text().endswith(win.PAGE_NAMES[1])
        assert win.pages.currentIndex() == 1
        assert win.rail.isAncestorOf(win.preset) and win.rail.isAncestorOf(win.mode)
        assert not win.toolbar.isAncestorOf(win.preset)
        assert win.toolbar.actions() and win.preset.isVisible() and win.mode.isVisible()
    finally:
        win.close()
        set_theme("native")
        app.sendPostedEvents(None, C.QEvent.Type.DeferredDelete)
