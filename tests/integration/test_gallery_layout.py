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
        assert abs(center(label) - center(spin)) <= 6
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
