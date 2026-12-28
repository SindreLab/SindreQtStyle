"""控件标本与自行绘制的工程示例。没有业务库、在线服务和外部图片依赖。"""

from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle._qt import QtWidgets as W
from sindreqtstyle._qt import check_signal

from .components import (
    Badge,
    Card,
    EmptyState,
    Loading,
    RangeSlider,
    SearchInput,
    SegmentedControl,
    Skeleton,
    Stepper,
    Switch,
    Toast,
)
from .plate import Drawing


def label(text, size=None, bold=False, muted=False):
    widget = W.QLabel(text)
    font = widget.font()
    if size is not None:
        font.setPointSizeF(size)
    font.setWeight(G.QFont.Weight.DemiBold if bold else G.QFont.Weight.Normal)
    widget.setFont(font)
    if muted:
        widget.setProperty("sindreRole", "muted")
    return widget


def row(*widgets):
    holder = W.QWidget()
    layout = W.QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    return holder


def compact_row(*widgets):
    """表单中的一行始终保持自然高度；不会吸收整页的多余垂直空间。"""
    holder = row(*widgets)
    holder.setSizePolicy(W.QSizePolicy.Policy.Preferred, W.QSizePolicy.Policy.Fixed)
    holder.layout().setAlignment(C.Qt.AlignmentFlag.AlignLeading | C.Qt.AlignmentFlag.AlignVCenter)
    return holder


def form_group(title):
    group = W.QGroupBox(title)
    group.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Fixed)
    form = W.QFormLayout(group)
    form.setFormAlignment(C.Qt.AlignmentFlag.AlignTop | C.Qt.AlignmentFlag.AlignLeading)
    form.setLabelAlignment(C.Qt.AlignmentFlag.AlignLeading | C.Qt.AlignmentFlag.AlignVCenter)
    form.setFieldGrowthPolicy(W.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setRowWrapPolicy(W.QFormLayout.RowWrapPolicy.WrapLongRows)
    form.setVerticalSpacing(8)
    return group, form


class GroupedPanel(W.QWidget):
    """样例专用响应布局：窄窗按上下顺序浏览，宽窗采用自然高度的双列。"""

    def __init__(self, groups, weights=None):
        super().__init__()
        self.weights = weights or (1,) * len(groups)
        self.columns = W.QBoxLayout(W.QBoxLayout.Direction.TopToBottom, self)
        self.columns.setContentsMargins(0, 12, 0, 0)
        self.columns.setSpacing(14)
        self.columns.setAlignment(C.Qt.AlignmentFlag.AlignTop)
        for group in groups:
            self.columns.addWidget(group, 0, C.Qt.AlignmentFlag.AlignTop)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        direction = (W.QBoxLayout.Direction.LeftToRight if self.width() >= 760
                     else W.QBoxLayout.Direction.TopToBottom)
        if self.columns.direction() != direction:
            self.columns.setDirection(direction)
            stretch = 1 if direction == W.QBoxLayout.Direction.LeftToRight else 0
            for i in range(self.columns.count()):
                self.columns.setStretch(i, self.weights[i] * stretch)


def grouped_page(*groups):
    return GroupedPanel(groups)


def mount_panel(layout, panel, *, height=585):
    """宽屏仍保留合理阅读宽度；内容之后留白，不向控件行分摊余量。"""
    panel.setMaximumWidth(1120)
    if height is not None:
        panel.setMaximumHeight(height)
    panel.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Preferred)
    layout.addWidget(panel)
    layout.addStretch(1)


def action(text, slot, *, primary=False):
    button = W.QPushButton(text)
    if primary:
        button.setProperty("sindreRole", "primary")
    button.clicked.connect(lambda checked=False: slot())
    return button


def card(title, description=""):
    result = Card(title, description)
    result.setProperty("sindreRole", "panel")
    return result


def inspection(host):
    """同一份合成检验单：查看不同投影、调整孔型并把复核记入下方表格。"""
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(26, 7, 24, 17)
    outer.setSpacing(7)
    title = label("定位法兰检验", 24, True)
    outer.addWidget(title)
    outer.addWidget(label("FIX–104    /    修订 C     ·     铝合金 6061–T6", 10, muted=True))
    outer.addSpacing(8)

    split = W.QSplitter(C.Qt.Orientation.Horizontal)
    split.setObjectName("gallerySplit")
    split.setHandleWidth(12)
    split.setChildrenCollapsible(False)
    sheet = W.QFrame()
    sheet.setObjectName("gallerySheet")
    drawing_area = W.QVBoxLayout(sheet)
    drawing_area.setContentsMargins(0, 4, 0, 0)
    drawing_area.setSpacing(8)
    picture_heading = W.QHBoxLayout()
    picture_heading.addWidget(label("工件预览", 12, True))
    picture_heading.addStretch()
    choices = W.QFrame()
    choices.setObjectName("galleryViewPicker")
    switches = W.QHBoxLayout(choices)
    switches.setContentsMargins(2, 2, 2, 2)
    switches.setSpacing(1)
    group = W.QButtonGroup(choices)
    canvas = Drawing()
    canvas.setObjectName("technicalDrawing")
    for name, is_plan in (("立体", False), ("正视", True)):
        btn = W.QToolButton()
        btn.setText(name)
        btn.setAccessibleName("切换到" + name + "视图")
        btn.setObjectName("galleryViewPlan" if is_plan else "galleryViewIso")
        btn.setProperty("sindreRole", "viewChoice")
        btn.setCheckable(True)
        btn.setChecked(not is_plan)
        btn.clicked.connect(lambda checked, p=is_plan: canvas.set_view(p))
        group.addButton(btn, int(is_plan))
        switches.addWidget(btn)
    picture_heading.addWidget(choices)
    drawing_area.addLayout(picture_heading)
    drawing_area.addWidget(canvas, 1)
    split.addWidget(sheet)

    inspector = W.QFrame()
    inspector.setObjectName("galleryInspector")
    inspector.setMinimumWidth(174)
    settings = W.QVBoxLayout(inspector)
    settings.setContentsMargins(17, 10, 15, 14)
    settings.setSpacing(8)
    settings.addWidget(label("检验参数", 12, True))
    settings.addSpacing(5)
    settings.addWidget(label("孔位布局", 9, muted=True))
    pattern = W.QComboBox()
    pattern.setAccessibleName("孔位布局")
    pattern.setObjectName("galleryHolePattern")
    pattern.addItems(["六孔  /  60°", "四孔  /  90°", "八孔  /  45°"])
    def change_pattern(index):
        canvas.holes = (6, 4, 8)[index]
        pattern_value.setText(f"{canvas.holes} × Ø8 mm")
        canvas.update()
    pattern.currentIndexChanged.connect(change_pattern)
    settings.addWidget(pattern)
    settings.addSpacing(5)
    divider = W.QFrame()
    divider.setFixedHeight(1)
    divider.setObjectName("galleryDivider")
    settings.addWidget(divider)
    settings.addWidget(label("图层", 9, muted=True))
    dims = W.QCheckBox("标注尺寸")
    dims.setChecked(True)
    def show_dimensions(on):
        canvas.dimensions = on
        canvas.update()
    dims.toggled.connect(show_dimensions)
    settings.addWidget(dims)
    locked = W.QCheckBox("锁定原点")
    locked.setChecked(True)
    locked.setEnabled(False)
    settings.addWidget(locked)
    settings.addSpacing(5)
    spec_rule = W.QFrame()
    spec_rule.setFixedHeight(1)
    spec_rule.setObjectName("galleryDivider")
    settings.addWidget(spec_rule)
    pattern_value = label("6 × Ø8 mm", 9, True)
    for caption, value in (("安装孔", pattern_value), ("中心孔", label("Ø24 mm", 9, True))):
        pair = W.QHBoxLayout()
        pair.addWidget(label(caption, 9, muted=True))
        pair.addStretch(1)
        pair.addWidget(value)
        settings.addLayout(pair)
    settings.addStretch(1)
    settings.addWidget(action("记录复核", host.record_inspection, primary=True))
    split.addWidget(inspector)
    split.setStretchFactor(0, 1)
    split.setStretchFactor(1, 0)
    split.setSizes([690, 222])
    outer.addWidget(split, 3)
    outer.addSpacing(5)

    heading = W.QHBoxLayout()
    heading.addWidget(label("测量记录", 13, True))
    heading.addStretch()
    host.record_total = label("5 项   ·   单位 mm", 9, muted=True)
    heading.addWidget(host.record_total)
    outer.addLayout(heading)
    records = W.QTableWidget(5, 4)
    records.setObjectName("galleryRecords")
    host.records = records
    records.setAccessibleName("测量记录")
    records.setHorizontalHeaderLabels(["检验项", "要求", "测量值", "状态"])
    records.verticalHeader().hide()
    records.setShowGrid(False)
    records.setFrameShape(W.QFrame.Shape.NoFrame)
    records.horizontalHeader().setDefaultAlignment(C.Qt.AlignmentFlag.AlignLeft | C.Qt.AlignmentFlag.AlignVCenter)
    records.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
    records.verticalHeader().setMinimumSectionSize(22)
    records.verticalHeader().setDefaultSectionSize(29)
    records.setMinimumHeight(187)
    records.setMaximumHeight(212)
    records.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
    records.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
    lines = (("中心孔径", "Ø 24.00 ± 0.05", "24.02", "通过"),
             ("节圆直径", "Ø 52.00 ± 0.08", "52.04", "通过"),
             ("同轴度", "≤ 0.05", "0.03", "通过"),
             ("盘体厚度", "12.00 ± 0.10", "12.01", "通过"),
             ("端面平面度", "≤ 0.08", "0.04", "通过"))
    for r, line in enumerate(lines):
        for c, value in enumerate(line):
            records.setItem(r, c, W.QTableWidgetItem(value))
    outer.addWidget(records, 1)
    return page


def input_page(host):
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(24, 16, 24, 15)
    outer.addWidget(label("输入与反馈", 20, True))
    outer.addWidget(label("编辑检验单，或在操作状态中逐点查看同一件样品。", 10, muted=True))
    tabs = W.QTabWidget()
    tabs.setObjectName("galleryPageTabs")
    tabs.tabBar().setObjectName("galleryPageTabBar")

    fields, form = form_group("检验信息")
    text = W.QLineEdit("FIX-104")
    text.setClearButtonEnabled(True)
    readonly = W.QLineEdit("rev-C / 只读")
    readonly.setReadOnly(True)
    disabled = W.QLineEdit("不可编辑")
    disabled.setDisabled(True)
    for key, widget in (("图号", text), ("修订号", readonly), ("禁用", disabled)):
        widget.setMaximumWidth(420)
        form.addRow(key, widget)
    combo = W.QComboBox()
    combo.addItems(["毫米 (mm)", "英寸 (in)"])
    combo.setMaximumWidth(230)
    form.addRow("单位", combo)
    spin = W.QSpinBox()
    spin.setObjectName("inputHoleCount")
    spin.setRange(1, 99)
    spin.setValue(6)
    spin.setMaximumWidth(130)
    fine = W.QDoubleSpinBox()
    fine.setObjectName("inputTolerance")
    fine.setDecimals(3)
    fine.setValue(.025)
    fine.setMaximumWidth(160)
    dimension_row = compact_row(spin, fine)
    dimension_row.setObjectName("inputDimensionRow")
    form.addRow("孔数 / 公差", dimension_row)

    comments, cf = form_group("现场备注")
    notes = W.QTextEdit()
    notes.setPlainText("确认孔距；保留装配间隙。")
    notes.setFixedHeight(100)
    cf.addRow("检验备注", notes)
    plain = W.QPlainTextEdit("RAW  |  A–A  24.02 mm")
    plain.setFixedHeight(84)
    cf.addRow("原始记录", plain)
    tabs.addTab(grouped_page(fields, comments), "字段")

    tabs.addTab(measurement_states(), "操作状态")

    date_group, df = form_group("检验时间")
    edit = W.QDateTimeEdit(C.QDateTime(C.QDate(2026, 1, 12), C.QTime(9, 30)))
    edit.setCalendarPopup(True)
    df.addRow("计划日期", edit)
    detail = label("选择日历中的日期，计划字段会同步更新。", 10, muted=True)
    detail.setWordWrap(True)
    df.addRow(detail)
    calendar_group = W.QGroupBox("日期选择")
    cl = W.QVBoxLayout(calendar_group)
    cal = W.QCalendarWidget()
    cal.setSelectedDate(edit.date())
    cal.clicked.connect(edit.setDate)
    edit.dateChanged.connect(cal.setSelectedDate)
    cl.addWidget(cal)
    tabs.addTab(grouped_page(date_group, calendar_group), "日历")
    mount_panel(outer, tabs, height=None)
    return page



def sheet_layout(title, *, inspector=False):
    """画布与旁栏沿用工作台材质，只由样例组织内容，不覆盖通用控件样式。"""
    sheet = W.QFrame()
    sheet.setObjectName("galleryInspector" if inspector else "gallerySheet")
    sheet.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Fixed)
    layout = W.QVBoxLayout(sheet)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    layout.addWidget(label(title, 13, True))
    return sheet, layout


def divider(layout):
    line = W.QFrame()
    line.setObjectName("galleryDivider")
    line.setFixedHeight(1)
    layout.addWidget(line)


def measurement_states():
    """把原生控件接到本地检验样本；选点、方向和注记设置都有可见结果。"""
    readings = (("中心孔径", 24.00, .05, 24.02, 24.01), ("节圆直径", 52.00, .08, 52.04, 52.03),
                ("盘体厚度", 12.00, .10, 12.01, 12.02), ("止口直径", 36.00, .05, 36.04, 36.06))
    summary, display = sheet_layout("测点读数")
    part = label("", 10, muted=True)
    number = label("", 28, True)
    number.setObjectName("measurementValue")
    unit = label("mm", 11, muted=True)
    line = W.QHBoxLayout()
    line.setSpacing(6)
    line.addWidget(number, 0, C.Qt.AlignmentFlag.AlignBaseline)
    line.addWidget(unit, 0, C.Qt.AlignmentFlag.AlignBaseline)
    line.addStretch()
    display.addWidget(part)
    display.addLayout(line)
    nominal = label("", 10)
    verdict = label("", 10, True)
    display.addWidget(nominal)
    display.addWidget(verdict)
    divider(display)
    position = W.QScrollBar(C.Qt.Orientation.Horizontal)
    position.setObjectName("measurementPoint")
    position.setAccessibleName("切换当前测点")
    position.setRange(0, len(readings)-1)
    position.setPageStep(1)
    position.setFocusPolicy(C.Qt.FocusPolicy.StrongFocus)
    where = label("", 10, True)
    display.addWidget(where)
    display.addWidget(position)
    display.addWidget(label("用左右方向键逐个查看四处测点。", 9, muted=True))

    options, settings = sheet_layout("检视设置", inspector=True)
    settings.addWidget(label("测量方向", 10, True))
    face, section = W.QRadioButton("正视"), W.QRadioButton("剖视")
    face.setChecked(True)
    settings.addWidget(compact_row(face, section))
    tolerance = W.QCheckBox("显示公差范围")
    tolerance.setChecked(True)
    annotations = W.QCheckBox("显示图层注记")
    annotations.setTristate(True)
    annotations.setCheckState(C.Qt.CheckState.PartiallyChecked)
    annotations.setToolTip("未选：不显示；部分：仅测点；全选：含视角")
    settings.addWidget(tolerance)
    settings.addWidget(annotations)
    divider(settings)
    # 真实读取本地样本的偏差占公差比例；滑块调整预警点，不假装有后台采集。
    threshold = W.QSlider(C.Qt.Orientation.Horizontal)
    threshold.setAccessibleName("预警阈值（百分比）")
    threshold.setRange(1, 100)
    threshold.setValue(80)
    ratio = W.QProgressBar()
    ratio.setAccessibleName("偏差占公差比例")
    ratio.setToolTip("满格表示已达到公差；百分比保留实际读数，即使大于 100%。")
    rate = label("", 10)
    limit = label("", 10, True)
    settings.addWidget(limit)
    settings.addWidget(threshold)
    settings.addWidget(rate)
    settings.addWidget(ratio)

    angle = W.QDial()
    angle.setAccessibleName("检视角度")
    angle.setRange(0, 90)
    angle.setNotchesVisible(True)
    angle.setFixedSize(56, 56)
    angle.setValue(45)
    lcd = W.QLCDNumber(2)
    lcd.setAccessibleName("当前角度")
    lcd.setFixedSize(62, 30)
    lcd.setSegmentStyle(W.QLCDNumber.SegmentStyle.Flat)
    lcd.setFrameShape(W.QFrame.Shape.NoFrame)
    lcd.display(45)
    angle.valueChanged.connect(lcd.display)
    display.addWidget(compact_row(label("检视角", 10), angle, lcd, label("°", 10)))
    caption = label("", 10, muted=True)
    display.addWidget(caption)
    divider(display)
    pin = W.QPushButton("固定测点")
    pin.setCheckable(True)
    reset = W.QPushButton("还原设置")
    display.addWidget(compact_row(pin, reset))

    def refresh(*_):
        index = position.value()
        name, target, error, front, cut = readings[index]
        measured = front if face.isChecked() else cut
        percent = round(abs(measured-target) / error * 100)
        number.setText(f"{measured:.2f}")
        part.setText(f"FIX-104  /  {name}")
        where.setText(f"测点 {index + 1} / {len(readings)}  ·  {name}")
        nominal.setText(f"标称 {target:.2f} mm" +
                        (f"   ·   公差 ±{error:.2f} mm" if tolerance.isChecked() else ""))
        verdict.setText("超出公差" if percent > 100 else
                        "接近公差上限" if percent >= threshold.value() else "在公差范围内")
        state = annotations.checkState()
        caption.setVisible(state != C.Qt.CheckState.Unchecked)
        caption.setText(f"P{index+1:02d} · {name}" +
                        (f" · {'正视' if face.isChecked() else '剖视'} {angle.value()}°"
                         if state == C.Qt.CheckState.Checked else ""))
        limit.setText(f"预警阈值  ·  {threshold.value()}%")
        rate.setText(f"实际偏差  {abs(measured-target):.2f} mm   /   公差 {error:.2f} mm")
        ratio.setValue(min(100, percent))
        ratio.setFormat(f"{percent}%")
        position.setEnabled(not pin.isChecked())
        reset.setEnabled(bool(index or section.isChecked() or not tolerance.isChecked() or
                              state != C.Qt.CheckState.PartiallyChecked or pin.isChecked() or
                              threshold.value() != 80 or angle.value() != 45))

    def restore():
        pin.setChecked(False)
        position.setValue(0)
        face.setChecked(True)
        tolerance.setChecked(True)
        annotations.setCheckState(C.Qt.CheckState.PartiallyChecked)
        threshold.setValue(80)
        angle.setValue(45)

    for sig in (position.valueChanged, face.toggled, tolerance.toggled, check_signal(annotations),
                angle.valueChanged, threshold.valueChanged, pin.toggled):
        sig.connect(refresh)
    reset.clicked.connect(restore)
    refresh()
    return GroupedPanel((summary, options), (3, 2))


def data_page(host):
    """合成工单的模型、树形和列表；实际原生视图足够显示多行且保留选择操作。"""
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(24, 16, 24, 15)
    outer.addWidget(label("数据视图", 20, True))
    outer.addWidget(label("FIX 工件批次  /  下面均为可选择的合成条目。", 10, muted=True))
    tabs = W.QTabWidget()
    tabs.setObjectName("galleryPageTabs")
    tabs.tabBar().setObjectName("galleryPageTabBar")
    table = W.QTableView()
    model = G.QStandardItemModel(table)
    model.setHorizontalHeaderLabels(["工件编号", "检验项目", "测量值", "工序", "复核"])
    rows = (
        ("FIX-104", "中心孔径", "24.02 mm", "车削", "通过"),
        ("FIX-104", "节圆直径", "52.04 mm", "钻孔", "通过"),
        ("FIX-104", "同轴度", "0.03 mm", "校测", "通过"),
        ("FIX-104", "盘体厚度", "12.01 mm", "磨削", "通过"),
        ("FIX-104", "端面平面度", "0.04 mm", "磨削", "通过"),
        ("FIX-105", "轴套内径", "10.01 mm", "磨削", "通过"),
        ("FIX-106", "底座宽度", "—", "铣削", "待检"),
        ("FIX-106", "底座平面度", "—", "校测", "待检"),
    )
    for values in rows:
        model.appendRow([G.QStandardItem(value) for value in values])
    table.setModel(model)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
    table.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().hide()
    table.selectRow(2)
    tabs.addTab(table, "表格模型")

    tree_view = W.QTreeView()
    model = G.QStandardItemModel(tree_view)
    model.setHorizontalHeaderLabels(["装配关系", "状态"])
    for name, details in (
        ("FIX–104  定位法兰", ("加工正视图", "B–B 剖面", "修订 C", "检验记录")),
        ("FIX–105  轴套", ("尺寸表", "配合公差")),
        ("FIX–106  底座", ("安装孔", "基准面", "检验记录")),
    ):
        root = G.QStandardItem(name)
        model.appendRow([root, G.QStandardItem("已归档")])
        for value in details:
            root.appendRow([G.QStandardItem(value), G.QStandardItem("可查看")])
    tree_view.setModel(model)
    tree_view.expandAll()
    tree_view.header().setSectionResizeMode(0, W.QHeaderView.ResizeMode.Stretch)
    tree_view.setAlternatingRowColors(True)
    tabs.addTab(tree_view, "树模型")

    list_view = W.QListView()
    model = G.QStandardItemModel(list_view)
    for value in ("01 · 正视图", "02 · B–B 剖面", "03 · 公差记录", "04 · 加工备注",
                  "05 · 修订 C", "06 · 人工复核记录"):
        model.appendRow(G.QStandardItem(value))
    list_view.setModel(model)
    tabs.addTab(list_view, "列表模型")

    tree = W.QTreeWidget()
    tree.setHeaderLabels(["部件", "层级"])
    for name, number, parts in (
        ("固定总成", "01", ("法兰盘", "轴套", "定位销")),
        ("检验夹具", "02", ("底座", "支撑块", "测头")),
    ):
        root = W.QTreeWidgetItem(tree, [name, number])
        for idx, part in enumerate(parts, start=1):
            W.QTreeWidgetItem(root, [part, f"{number}.{idx:02d}"])
    tree.expandAll()
    tree.header().setSectionResizeMode(0, W.QHeaderView.ResizeMode.Stretch)
    tabs.addTab(tree, "树形条目")
    tabs.setMinimumHeight(325)
    mount_panel(outer, tabs, height=495)
    return page


def windows_page(host):
    page = W.QWidget()
    layout = W.QVBoxLayout(page)
    layout.setContentsMargins(24, 16, 24, 15)
    layout.addWidget(label("窗口实验台", 20, True))
    box = W.QGroupBox("独立窗口")
    b = W.QVBoxLayout(box)
    text = label("切换主题时可让窗口保持打开，观察已有窗口与后续窗口的标题栏行为。", 9, muted=True)
    text.setWordWrap(True)
    b.addWidget(text)
    b.addWidget(compact_row(action("普通窗口", host.open_sample),
                            action("模态对话框", lambda: host.open_sample(True)),
                            action("消息框", host.open_message)))
    b.addWidget(compact_row(action("停靠面板", host.toggle_dock), action("打开向导", host.open_wizard)))
    box.setMaximumWidth(720)
    box.setSizePolicy(W.QSizePolicy.Policy.Preferred, W.QSizePolicy.Policy.Fixed)
    layout.addWidget(box)
    tools = W.QToolBox()
    mdi = W.QMdiArea()
    mdi.setMinimumHeight(320)
    notes = W.QPlainTextEdit("FIX–104 · 修订 C\n\n确认安装孔距、中心孔径；保留装配间隙。\n此为文档内部窗口，不是系统顶层窗口。")
    notes.setReadOnly(True)
    first = mdi.addSubWindow(notes)
    first.setWindowTitle("检验便笺")
    first.resize(320, 155)
    first.move(16, 16)
    first.show()
    values = W.QTableWidget(3, 2)
    values.setHorizontalHeaderLabels(["项目", "读数"])
    values.verticalHeader().hide()
    values.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
    for row_idx, vals in enumerate((("孔径", "24.02"), ("节圆", "52.04"), ("厚度", "12.01"))):
        for col_idx, value in enumerate(vals):
            values.setItem(row_idx, col_idx, W.QTableWidgetItem(value))
    second = mdi.addSubWindow(values)
    second.setWindowTitle("测量明细")
    second.resize(285, 170)
    second.move(236, 120)
    second.show()
    mdi.setHorizontalScrollBarPolicy(C.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    tools.addItem(mdi, "多文档子窗口")
    guide = W.QLabel("高 DPI、多屏贴靠、任务栏与原生菜单请在目标桌面上实测。")
    guide.setWordWrap(True)
    tools.addItem(guide, "平台说明")
    mount_panel(layout, tools, height=455)
    return page



def drawing_catalog(host):
    """资料仅保存在本窗口；搜索/筛选作用于同一模型，切换选项不会伪造保存或联网。"""
    docs = [
        ("FIX-104", "定位法兰 · 零件图", "C", "待复核"), ("FIX-104", "中心孔剖面", "B", "待复核"),
        ("FIX-104", "安装孔位图", "A", "已复核"), ("FIX-105", "轴套配合图", "B", "已复核"),
        ("FIX-106", "底座安装图", "A", "待复核"),
    ]
    library, body = sheet_layout("图纸资料夹")
    search = SearchInput("按工件号或名称搜索")
    search.setMaximumWidth(420)
    body.addWidget(search)
    filter_by = SegmentedControl(["全部", "待复核", "已复核"])
    body.addWidget(filter_by)
    rule = W.QTableWidget(0, 2)
    rule.setObjectName("galleryRecords")
    rule.setAccessibleName("图纸搜索结果")
    rule.setHorizontalHeaderLabels(["图纸", "修订"])
    rule.verticalHeader().hide()
    rule.setShowGrid(False)
    rule.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
    rule.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
    rule.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
    header = rule.horizontalHeader()
    header.setDefaultAlignment(C.Qt.AlignmentFlag.AlignLeading | C.Qt.AlignmentFlag.AlignVCenter)
    header.setSectionResizeMode(0, W.QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, W.QHeaderView.ResizeMode.ResizeToContents)
    row_height = max(32, rule.fontMetrics().height()+13)
    rule.verticalHeader().setDefaultSectionSize(row_height)
    # 不硬塞空行：给五份图纸留一个正常阅读窗口；窄窗仍可键盘滚动。
    rule.setFixedHeight(header.sizeHint().height() + row_height*5 + rule.frameWidth()*2 + 12)
    body.addWidget(rule)
    count = label("", 9, muted=True)
    count.setObjectName("catalogCount")
    body.addWidget(count)

    details, side = sheet_layout("所选图纸", inspector=True)
    file_id = label("", 9, muted=True)
    name = label("", 15, True)
    name.setObjectName("catalogTitle")
    name.setWordWrap(True)
    badge = Badge("")
    badge.setAccessibleName("当前复核状态")
    side.addWidget(file_id)
    side.addWidget(name)
    side.addWidget(badge)
    review = W.QPushButton("标记为已复核")
    review.setProperty("sindreRole", "primary")
    side.addWidget(compact_row(review))
    divider(side)
    side.addWidget(label("浏览选项", 11, True))
    current = Switch("仅当前工件（FIX-104）")
    notice = Switch("保存后显示通知")
    notice.setChecked(True)
    remote = Switch("同步至团队库")
    remote.setEnabled(False)
    remote.setToolTip("此示例只读写窗口中的合成数据。")
    for toggle in (current, notice, remote):
        side.addWidget(toggle)
    reload = W.QPushButton("重新读取列表")
    reload.setToolTip("短暂显示加载状态，然后重新读取本窗口的资料。")
    busy = Loading("正在读取")
    busy.hide()
    side.addWidget(compact_row(reload, busy))
    timer = C.QTimer(details)
    timer.setSingleShot(True)

    def selected():
        item = rule.item(rule.currentRow(), 0)
        return item.data(C.Qt.ItemDataRole.UserRole) if item is not None else None

    def show_selection(*_):
        idx = selected()
        file_id.setText(f"{docs[idx][0]}   /   修订 {docs[idx][2]}" if idx is not None else "无选择")
        name.setText(docs[idx][1] if idx is not None else "没有匹配的图纸")
        badge.setVisible(idx is not None)
        badge.setText(docs[idx][3] if idx is not None else "")
        review.setEnabled(idx is not None and docs[idx][3] == "待复核")

    def populate(*_):
        old = selected()
        query = search.text().strip().casefold()
        status = ("", "待复核", "已复核")[filter_by.get_index()]
        found = [idx for idx, (code, title, rev, tag) in enumerate(docs)
                 if (not current.isChecked() or code == "FIX-104") and
                 (not status or status == tag) and query in f"{code} {title}".casefold()]
        with C.QSignalBlocker(rule):
            rule.setRowCount(0)
            rule.setRowCount(len(found))
            for row_idx, idx in enumerate(found):
                code, title, rev, _ = docs[idx]
                item = W.QTableWidgetItem(title)
                item.setData(C.Qt.ItemDataRole.UserRole, idx)
                item.setToolTip(code + "  /  " + title)
                rule.setItem(row_idx, 0, item)
                rule.setItem(row_idx, 1, W.QTableWidgetItem(rev))
            if found:
                rule.selectRow(found.index(old) if old in found else 0)
        name_count = f"{len(found)} / {len(docs)} 份图纸"
        count.setText(name_count if found else "0 份图纸 · 请换个关键词或切回“全部”。")
        show_selection()

    def mark_reviewed():
        idx = selected()
        if idx is None or docs[idx][3] != "待复核":
            return
        code, title, rev, _ = docs[idx]
        docs[idx] = (code, title, rev, "已复核")
        populate()
        if notice.isChecked():
            Toast(f"已复核：{title}", host)

    def loading():
        reload.setEnabled(False)
        busy.show()
        timer.start(450)

    def loaded():
        populate()
        busy.hide()
        reload.setEnabled(True)

    rule.itemSelectionChanged.connect(show_selection)
    search.textChanged.connect(populate)
    filter_by.indexChanged.connect(populate)
    current.toggled.connect(populate)
    review.clicked.connect(mark_reviewed)
    reload.clicked.connect(loading)
    timer.timeout.connect(loaded)
    populate()
    return GroupedPanel((library, details), (3, 2))


def extra_page(host):
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(24, 16, 24, 15)
    outer.addWidget(label("扩展组件", 20, True))
    outer.addWidget(label("在图纸资料夹中查找修订、查看状态并保存本次复核。", 10, muted=True))
    tabs = W.QTabWidget()
    tabs.setObjectName("galleryPageTabs")
    tabs.tabBar().setObjectName("galleryPageTabBar")
    tabs.addTab(drawing_catalog(host), "常用")

    configure, b = form_group("参数与流程")
    rng = RangeSlider()
    rng.set_values(20, 80)
    b.addRow("阈值范围", rng)
    b.addRow("工作步骤", Stepper(["准备", "测量", "复核"]))
    open_command = action("查找命令…", host.open_commands)
    open_command.setMaximumWidth(180)
    b.addRow("命令", open_command)

    content, ct = form_group("内容和占位")
    ct.addRow("占位", Skeleton())
    ct.addRow("空状态", EmptyState("没有历史记录", "完成第一次复核后，记录将显示在这里。"))
    tabs.addTab(grouped_page(configure, content), "更多")
    mount_panel(outer, tabs, height=None)
    return page
