"""控件标本与自行绘制的工程示例。没有业务库、在线服务和外部图片依赖。"""

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from .plate import Drawing
from .components import (
    Badge, Card, CommandPalette, EmptyState, Loading, RangeSlider, SearchInput,
    SegmentedControl, Skeleton, Stepper, Switch, Toast,
)


def label(text, size=None, bold=False, muted=False):
    widget = W.QLabel(text)
    font = widget.font()
    if size is not None:
        font.setPointSizeF(size)
    font.setBold(bold)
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

    def __init__(self, groups):
        super().__init__()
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
                self.columns.setStretch(i, stretch)


def grouped_page(*groups):
    return GroupedPanel(groups)


def mount_panel(layout, panel, *, height=585):
    """宽屏仍保留合理阅读宽度；内容之后留白，不向控件行分摊余量。"""
    panel.setMaximumWidth(1120)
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
    outer.setContentsMargins(24, 16, 24, 15)
    outer.setSpacing(7)
    title = label("定位法兰检验", 22, True)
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
    drawing_area.setContentsMargins(12, 9, 12, 12)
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
    settings.setContentsMargins(15, 13, 15, 14)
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
    outer.addWidget(label("覆盖可编辑、只读、禁用和连续输入状态。", 10, muted=True))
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

    toggles, f = form_group("选项与按钮")
    box = W.QCheckBox("显示尺寸")
    box.setToolTip("尺寸标注可随时隐藏")
    box.setChecked(True)
    tristate = W.QCheckBox("部分图层")
    tristate.setTristate(True)
    tristate.setCheckState(C.Qt.CheckState.PartiallyChecked)
    f.addRow("复选", compact_row(box, tristate))
    radio = W.QRadioButton("正视")
    radio.setChecked(True)
    f.addRow("视角", compact_row(radio, W.QRadioButton("剖视")))
    held = W.QPushButton("锁定选择")
    held.setCheckable(True)
    held.setChecked(True)
    off = W.QPushButton("未编辑")
    off.setDisabled(True)
    held.setMaximumWidth(160)
    off.setMaximumWidth(160)
    f.addRow("按钮", compact_row(held, off))

    values, vf = form_group("连续反馈")
    slider = W.QSlider(C.Qt.Orientation.Horizontal)
    slider.setAccessibleName("对比度")
    slider.setMinimumWidth(140)
    bar = W.QProgressBar()
    slider.valueChanged.connect(bar.setValue)
    slider.setValue(65)
    vf.addRow("对比度", slider)
    vf.addRow("当前值", bar)
    scroll = W.QScrollBar(C.Qt.Orientation.Horizontal)
    scroll.setAccessibleName("视图滚动")
    vf.addRow("滚动", scroll)
    dial = W.QDial()
    dial.setRange(0, 90)
    dial.setNotchesVisible(True)
    dial.setFixedSize(74, 74)
    lcd = W.QLCDNumber(3)
    lcd.setFixedSize(92, 42)
    dial.valueChanged.connect(lcd.display)
    dial.setValue(45)
    vf.addRow("转角", compact_row(dial, lcd))
    tabs.addTab(grouped_page(toggles, values), "操作状态")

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
    mount_panel(outer, tabs)
    return page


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


def extra_page(host):
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(24, 16, 24, 15)
    outer.addWidget(label("扩展组件", 20, True))
    outer.addWidget(label("配合原生控件使用；点击即可实际体验反馈。", 10, muted=True))
    tabs = W.QTabWidget()
    tabs.setObjectName("galleryPageTabs")
    tabs.tabBar().setObjectName("galleryPageTabBar")
    interaction, a = form_group("输入和选择")
    enabled = Switch("已开启")
    enabled.setChecked(True)
    disabled = Switch("不可用")
    disabled.setDisabled(True)
    a.addRow("开关", compact_row(Switch("已关闭"), enabled, disabled))
    search = SearchInput("按工件名称搜索…")
    search.setMaximumWidth(420)
    a.addRow("搜索", search)
    a.addRow("视图", SegmentedControl(["正视", "俯视", "剖视"]))

    feedback, fb = form_group("反馈和状态")
    fb.addRow("状态", Badge("已复核"))
    loading = Loading("读取图纸")
    loading.setMinimumWidth(210)
    loading.hide()
    trigger = W.QCheckBox("演示读取")
    trigger.toggled.connect(loading.setVisible)
    fb.addRow("进度", compact_row(trigger, loading))
    toast = action("显示通知", lambda: Toast("复核记录已保存", host))
    toast.setMaximumWidth(180)
    fb.addRow("提示", toast)
    tabs.addTab(grouped_page(interaction, feedback), "常用")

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
    mount_panel(outer, tabs)
    return page
