"""控件标本与自行绘制的工程示例。没有业务库、在线服务和外部图片依赖。"""

import math

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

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


class Drawing(W.QWidget):
    """用矢量路径绘制的原创法兰正视图。不是伪造的 VTK 或系统窗口截图。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dimensions = True
        self.holes = 6
        self.revision = "C"
        self.setAccessibleName("定位法兰正视工程图")
        self.setMinimumSize(200, 176)
        self.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        painter = G.QPainter(self)
        painter.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        bg = pal.color(G.QPalette.ColorRole.Base)
        fg = pal.color(G.QPalette.ColorRole.Text)
        accent = pal.color(G.QPalette.ColorRole.Highlight)
        # 工程尺寸文字使用前景色；选区填色不能用作细字。
        from sindreqtstyle import get_color, get_theme
        if get_theme()["theme"] != "native":
            accent = G.QColor(get_color("accent"))
        mid = G.QColor(fg)
        mid.setAlpha(32)
        fine = G.QColor(fg)
        fine.setAlpha(124)
        painter.fillRect(self.rect(), bg)
        width, height = self.width(), self.height()
        two_views = width >= 580 and height >= 170
        cx, cy = width * (.34 if two_views else .48), height * .53
        r = min(width * .239, height * .35)
        painter.setPen(G.QPen(mid, .7))
        for x in range(8, width, 16):
            for y in range(8, height, 16):
                painter.drawPoint(x, y)
        painter.setPen(G.QPen(fine, .8, C.Qt.PenStyle.DashDotLine))
        painter.drawLine(C.QPointF(cx-r*1.13, cy), C.QPointF(cx+r*1.13, cy))
        painter.drawLine(C.QPointF(cx, cy-r*1.16), C.QPointF(cx, cy+r*1.16))
        shape = G.QPainterPath()
        shape.setFillRule(C.Qt.FillRule.OddEvenFill)
        for i in range(193):
            a = 2*math.pi*i/192 - math.pi/2
            radius = r*(.93+.07*math.cos(self.holes*(a+math.pi/2)))
            pt = C.QPointF(cx+radius*math.cos(a), cy+radius*math.sin(a))
            shape.moveTo(pt) if i == 0 else shape.lineTo(pt)
        shape.closeSubpath()
        def circle(center, radius):
            shape.addEllipse(center, radius, radius)
        circle(C.QPointF(cx, cy), .33*r)
        for i in range(self.holes):
            a = -math.pi/2 + i*2*math.pi/self.holes
            circle(C.QPointF(cx+math.cos(a)*r*.70, cy+math.sin(a)*r*.70), r*.115)
        fill = G.QColor(fg)
        fill.setAlpha(26 if bg.lightness() > 150 else 48)
        painter.setBrush(fill)
        painter.setPen(G.QPen(fg, 1.55))
        painter.drawPath(shape)
        painter.setBrush(C.Qt.BrushStyle.NoBrush)
        painter.setPen(G.QPen(fine, .9))
        painter.drawEllipse(C.QPointF(cx,cy),r*.40,r*.40)
        if self.dimensions:
            painter.setPen(G.QPen(accent, 1.05))
            px, py = cx+r*.70, cy-r*.62
            painter.drawLine(C.QPointF(px,py), C.QPointF(px+r*.35,py-r*.37))
            painter.drawLine(C.QPointF(px+r*.35,py-r*.37), C.QPointF(px+r*.90,py-r*.37))
            font = painter.font()
            font.setPointSizeF(8.5)
            painter.setFont(font)
            painter.setPen(fg)
            painter.drawText(C.QPointF(px+r*.38,py-r*.41), f"{self.holes} × Ø 8")
        if two_views:
            # B–B 剖视：剖切材料用斜线，中心通孔留空。与左侧正视图共享标尺。
            sx, sy = width * .765, cy
            cut = G.QPainterPath()
            cut.addRect(C.QRectF(sx-r*.72,sy-r*.15,r*.46,r*.30))
            cut.addRect(C.QRectF(sx+r*.26,sy-r*.15,r*.46,r*.30))
            painter.setBrush(fill); painter.setPen(G.QPen(fg,1.1)); painter.drawPath(cut)
            painter.save(); painter.setClipPath(cut); painter.setPen(G.QPen(fine,.7))
            for i in range(-int(r), int(r)+1,6):
                painter.drawLine(C.QPointF(sx+i-r*.16,sy+r*.2),C.QPointF(sx+i+r*.16,sy-r*.2))
            painter.restore()
            painter.setPen(G.QPen(fine,.8,C.Qt.PenStyle.DashDotLine))
            painter.drawLine(C.QPointF(sx-r*.9,sy),C.QPointF(sx+r*.88,sy))
            painter.drawLine(C.QPointF(sx,sy-r*.29),C.QPointF(sx,sy+r*.29))
            painter.setPen(fine)
            painter.drawText(C.QRectF(sx-r,sy+r*.36,r*2,24),C.Qt.AlignmentFlag.AlignHCenter,"B–B  /  SECTION")
            if self.dimensions:
                x1,x2,y2=sx-r*.72,sx+r*.72,sy-r*.47
                painter.setPen(G.QPen(accent,.9))
                for end in (x1,x2):
                    painter.drawLine(C.QPointF(end,sy-r*.19),C.QPointF(end,y2-4))
                    painter.drawLine(C.QPointF(end-3,y2+3),C.QPointF(end+3,y2-3))
                painter.drawLine(C.QPointF(x1,y2),C.QPointF(x2,y2))
                painter.setPen(fg)
                painter.drawText(C.QRectF(x1,y2-20,x2-x1,18),C.Qt.AlignmentFlag.AlignCenter,"Ø 76")
        painter.setPen(fine)
        font = painter.font()
        font.setPointSizeF(8)
        font.setLetterSpacing(G.QFont.SpacingType.AbsoluteSpacing, .8)
        painter.setFont(font)
        painter.drawText(C.QPointF(13,20), "FRONT  /  A–A")
        painter.drawText(self.rect().adjusted(12, 0, -13, -8), C.Qt.AlignmentFlag.AlignRight|C.Qt.AlignmentFlag.AlignBottom,
                         f"MM     1 : 2     REV {self.revision}")


def inspection(host):
    """首页：同一批图纸的数据、参数与反馈；所有业务内容皆为合成示例。"""
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(8,6,8,8)
    outer.setSpacing(10)
    subtitle = label("MECHANICAL   /   INSPECTION FILE", 8, True, True)
    outer.addWidget(subtitle)
    title = label("定位法兰检验", 23, True)
    outer.addWidget(title)
    desc = label("FIX–104   /   修订 C     ·     铝合金 6061     ·     演示图纸", 10, False, True)
    outer.addWidget(desc)

    grid = W.QSplitter(C.Qt.Orientation.Horizontal)
    grid.setChildrenCollapsible(False)
    picture = card("图纸预览")
    canvas = Drawing()
    canvas.setObjectName("technicalDrawing")
    picture.body.addWidget(canvas, 1)
    grid.addWidget(picture)
    settings = card("检验参数")
    settings.setMinimumWidth(176)
    settings.body.addWidget(label("孔位布局", 9, muted=True))
    pattern = W.QComboBox()
    pattern.setAccessibleName("孔位布局")
    pattern.addItems(["六孔 / 60°", "四孔 / 90°", "八孔 / 45°"])
    pattern.currentIndexChanged.connect(lambda i: (setattr(canvas, "holes", (6,4,8)[i]), canvas.update()))
    settings.body.addWidget(pattern)
    settings.body.addWidget(label("显示选项", 9, muted=True))
    dims = W.QCheckBox("标注尺寸")
    dims.setChecked(True)
    dims.toggled.connect(lambda v: (setattr(canvas,"dimensions",v),canvas.update()))
    settings.body.addWidget(dims)
    locked = W.QCheckBox("锁定原点")
    locked.setChecked(True)
    locked.setEnabled(False)
    settings.body.addWidget(locked)
    settings.body.addStretch()
    settings.body.addWidget(action("记录复核", lambda: host.record_inspection(), primary=True))
    grid.addWidget(settings)
    grid.setStretchFactor(0, 3)
    grid.setStretchFactor(1, 1)
    outer.addWidget(grid, 3)

    heading = row(label("测量记录", 12, True), label("基本单位  /  毫米", 9, muted=True))
    outer.addWidget(heading)
    records = W.QTableWidget(5,4)
    host.records = records
    records.setAccessibleName("测量记录")
    records.setHorizontalHeaderLabels(["检验项", "要求", "测量值", "状态"])
    records.verticalHeader().hide()
    records.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
    records.setAlternatingRowColors(True)
    records.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
    records.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
    for r, line in enumerate((("中心孔径", "Ø 24.00 ± 0.05", "24.02", "通过"),("节圆直径", "Ø 52.00 ± 0.08", "52.04", "通过"),("同轴度", "≤ 0.05", "0.03", "通过"),("盘体厚度", "12.00 ± 0.10", "12.01", "通过"),("端面平面度", "≤ 0.08", "0.04", "通过"))):
        for c, value in enumerate(line):
            records.setItem(r,c,W.QTableWidgetItem(value))
    outer.addWidget(records,2)
    return page


def input_page(host):
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.addWidget(label("输入与反馈", 20, True))
    tabs = W.QTabWidget()
    forms = W.QWidget()
    form = W.QFormLayout(forms)
    text = W.QLineEdit("FIX-104")
    text.setClearButtonEnabled(True)
    readonly = W.QLineEdit("rev-C / 只读")
    readonly.setReadOnly(True)
    disabled = W.QLineEdit("不可编辑")
    disabled.setDisabled(True)
    for key, widget in (("图号",text),("修订号",readonly),("禁用",disabled)):
        form.addRow(key, widget)
    notes = W.QTextEdit()
    notes.setPlainText("确认孔距；保留装配间隙。")
    notes.setMaximumHeight(82)
    form.addRow("检验备注", notes)
    plain = W.QPlainTextEdit("RAW  |  A–A  24.02 mm")
    plain.setMaximumHeight(62)
    form.addRow("原始记录",plain)
    combo = W.QComboBox()
    combo.addItems(["毫米 (mm)", "英寸 (in)"])
    form.addRow("单位",combo)
    spin = W.QSpinBox()
    spin.setRange(1, 99)
    spin.setValue(6)
    fine = W.QDoubleSpinBox()
    fine.setDecimals(3)
    fine.setValue(.025)
    form.addRow("孔数 / 公差",row(spin,fine))
    tabs.addTab(forms, "字段")
    states = W.QWidget()
    f = W.QFormLayout(states)
    box = W.QCheckBox("显示尺寸")
    box.setToolTip("尺寸标注可随时隐藏")
    box.setChecked(True)
    tristate = W.QCheckBox("部分图层")
    tristate.setTristate(True)
    tristate.setCheckState(C.Qt.CheckState.PartiallyChecked)
    f.addRow("复选",row(box,tristate))
    radio = W.QRadioButton("正视")
    radio.setChecked(True)
    f.addRow("视角", row(radio,W.QRadioButton("剖视")))
    held = W.QPushButton("锁定选择")
    held.setCheckable(True)
    held.setChecked(True)
    off = W.QPushButton("未编辑")
    off.setDisabled(True)
    f.addRow("按钮",row(held,off))
    slider = W.QSlider(C.Qt.Orientation.Horizontal)
    slider.setAccessibleName("对比度")
    bar = W.QProgressBar()
    slider.valueChanged.connect(bar.setValue)
    slider.setValue(65)
    f.addRow("对比度", slider)
    f.addRow("当前值", bar)
    scroll = W.QScrollBar(C.Qt.Orientation.Horizontal)
    scroll.setAccessibleName("视图滚动")
    f.addRow("滚动", scroll)
    dial = W.QDial()
    dial.setRange(0,90)
    dial.setNotchesVisible(True)
    dial.setMaximumSize(80,80)
    lcd = W.QLCDNumber(3)
    lcd.setMaximumHeight(42)
    dial.valueChanged.connect(lcd.display)
    dial.setValue(45)
    f.addRow("转角", row(dial,lcd))
    tabs.addTab(states, "操作状态")
    when = W.QWidget()
    wt = W.QVBoxLayout(when)
    edit = W.QDateTimeEdit(C.QDateTime(C.QDate(2026,1,12),C.QTime(9,30)))
    edit.setCalendarPopup(True)
    wt.addWidget(edit)
    cal = W.QCalendarWidget()
    cal.setSelectedDate(edit.date())
    cal.clicked.connect(edit.setDate)
    wt.addWidget(cal)
    tabs.addTab(when, "日历")
    outer.addWidget(tabs)
    return page


def data_page(host):
    """同时测试便利类和使用模型的视图；模型由视图持有。"""
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.addWidget(label("数据视图",20,True))
    tabs = W.QTabWidget()
    for text, kind, headers, vals in (
        ("表格模型",W.QTableView,["项目","工序"],[("定位法兰","车削"),("轴套","磨削"),("底座","铣削")]),
        ("树模型",W.QTreeView,["装配关系"],[("试制件",),("检具",)]),
        ("列表模型",W.QListView,["文件"],[("正视图",),("剖视图",),("公差记录",)]),
    ):
        view = kind()
        model = G.QStandardItemModel(view)
        model.setHorizontalHeaderLabels(headers)
        for values in vals:
            items = [G.QStandardItem(x) for x in values]
            if isinstance(view,W.QTreeView):
                items[0].appendRow(G.QStandardItem("修订 C"))
            model.appendRow(items)
        view.setModel(model)
        if isinstance(view,W.QTreeView):
            view.expandAll()
        if isinstance(view,W.QTableView):
            view.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
        tabs.addTab(view,text)
    tree = W.QTreeWidget()
    tree.setHeaderLabels(["部件","层级"])
    root = W.QTreeWidgetItem(tree,["固定总成","01"])
    W.QTreeWidgetItem(root,["法兰盘","01.01"])
    tree.expandAll()
    tabs.addTab(tree,"树形条目")
    outer.addWidget(tabs)
    return page


def windows_page(host):
    page = W.QWidget()
    layout = W.QVBoxLayout(page)
    layout.addWidget(label("窗口实验台",20,True))
    box = W.QGroupBox("独立窗口")
    b = W.QVBoxLayout(box)
    b.addWidget(label("切换主题时可让窗口保持打开，观察已有窗口与后续窗口的标题栏行为。",9,muted=True))
    b.addWidget(row(action("普通窗口",host.open_sample),action("模态对话框",lambda:host.open_sample(True)),
                    action("消息框",host.open_message)))
    b.addWidget(row(action("停靠面板",host.toggle_dock),action("打开向导",host.open_wizard)))
    layout.addWidget(box)
    tools = W.QToolBox()
    mdi = W.QMdiArea()
    mdi.setMinimumHeight(150)
    child = mdi.addSubWindow(W.QLabel("  此为文档内部子窗口，不是系统顶层窗口。  "))
    child.setWindowTitle("检验便笺")
    child.resize(290,85)
    child.show()
    tools.addItem(mdi,"多文档子窗口")
    tools.addItem(W.QLabel("  高 DPI、多屏贴靠、任务栏与原生菜单请在目标桌面上实测。"),"平台说明")
    layout.addWidget(tools,1)
    return page


def extra_page(host):
    page = W.QWidget()
    outer = W.QVBoxLayout(page)
    outer.addWidget(label("扩展组件",20,True))
    tabs = W.QTabWidget()
    basic = W.QWidget()
    a = W.QFormLayout(basic)
    a.addRow("开关",Switch("显示工件轮廓"))
    a.addRow("状态",Badge("已复核"))
    a.addRow("搜索",SearchInput("按工件名称搜索…"))
    a.addRow("视图",SegmentedControl(["正视","俯视","剖视"]))
    a.addRow("进度",Loading("读取图纸"))
    a.addRow("提示",action("显示通知",lambda:Toast("复核记录已保存",host)))
    tabs.addTab(basic,"常用")
    advanced = W.QWidget()
    b = W.QFormLayout(advanced)
    rng = RangeSlider()
    rng.set_values(20,80)
    b.addRow("阈值范围",rng)
    b.addRow("工作步骤",Stepper(["准备","测量","复核"]))
    b.addRow("占位",Skeleton())
    b.addRow("空状态",EmptyState("没有历史记录","完成第一次复核后，记录将显示在这里。"))
    b.addRow("命令",action("查找命令…",host.open_commands))
    tabs.addTab(advanced,"更多")
    outer.addWidget(tabs,1)
    return page

