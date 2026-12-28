"""真实 Qt Widgets 工作台与主题编辑器。

命令行示例：
    python -m sindreqtstyle.widgets.gallery --preset premium --mode dark
    python -m sindreqtstyle.widgets.gallery --capture preview.png --size 1920x1080

导出的 PNG 来自 QWidget.grab()，包含 Qt 客户区，不包含系统合成器装饰。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from time import perf_counter

from sindreqtstyle._qt import BINDING, Signal, Slot, icon_pixmap
from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle._qt import QtWidgets as W

from .components import CommandPalette, Toast
from .specimens import (
    action,
    card,
    compact_row,
    data_page,
    extra_page,
    form_group,
    input_page,
    inspection,
    label,
    windows_page,
)


class Editor(W.QWidget):
    """主题参数编辑面板；显式值与预设默认值分开，草稿不参与其它操作。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        from sindreqtstyle import get_theme, get_themes
        self.setWindowTitle("主题编辑器 · SindreQtStyle")
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 15)
        layout.setSpacing(8)
        layout.addWidget(label("主题编辑器", 20, True))
        self.applied_line = label("", 10, muted=True)
        self.applied_line.setAccessibleName("当前已应用外观")
        self.applied_line.setWordWrap(True)
        layout.addWidget(self.applied_line)
        layout.addSpacing(4)
        groups = W.QWidget()
        groups.setMaximumWidth(1100)
        groups.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Fixed)
        self.groups_layout = W.QBoxLayout(W.QBoxLayout.Direction.TopToBottom, groups)
        self.groups_layout.setContentsMargins(0, 0, 0, 0)
        self.groups_layout.setSpacing(12)
        appearance, self.form = form_group("视觉和排版")
        advanced, self.advanced_form = form_group("交互和系统")
        self.groups_layout.addWidget(appearance, 1, C.Qt.AlignmentFlag.AlignTop)
        self.groups_layout.addWidget(advanced, 1, C.Qt.AlignmentFlag.AlignTop)
        layout.addWidget(groups)
        self.fields = {}
        self.choices = {
            "theme": ("预设", [(name.title(),name) for name in get_themes() if name != "native"]),
            "mode": ("色彩", [("跟随系统","system"),("浅色","light"),("深色","dark")]),
            "density": ("密度", [("紧凑","compact"),("常规","normal"),("宽松","comfortable")]),
            "radius": ("圆角", [("直角","sharp"),("小圆角","rounded"),("圆润","soft")]),
            "material": ("材质", [("平面","flat"),("悬浮","elevated"),("玻璃","glass"),("实色","solid")]),
            "animation": ("动效", [("轻微","subtle"),("弹簧","spring"),("机械","mechanical"),("关闭","none")]),
            "shadow": ("阴影", [("无","none"),("轻量","light"),("增强","enhanced")]),
            "backdrop": ("窗口背景",
                         [("不启用", "none"), ("尝试 Mica", "mica"), ("尝试 Acrylic", "acrylic")]),
        }
        for key, (title, choices) in self.choices.items():
            select = W.QComboBox()
            select.setAccessibleName(title)
            if key == "backdrop":
                select.setToolTip("仅在支持的 Windows 桌面尝试使用该背景；其他平台保持普通背景。")
            select.setObjectName("editor_" + key)
            if key not in {"theme","mode"}:
                select.addItem("使用主题默认", None)
            for name, value in choices:
                select.addItem(name,value)
            self.fields[key] = select
            target = self.advanced_form if key in {"animation", "shadow", "backdrop"} else self.form
            select.setMaximumWidth(330)
            target.addRow(title, select)
        self.accent = W.QLineEdit()
        self.accent.setPlaceholderText("主题默认，例如 #3478F6")
        self.accent.setAccessibleName("自定义品牌色")
        self.accent.setMaximumWidth(360)
        self.form.addRow("品牌色",self.accent)
        self.font_family = W.QLineEdit()
        self.font_family.setAccessibleName("字体名称")
        self.font_family.setPlaceholderText("系统字体")
        self.font_family.setMaximumWidth(360)
        self.form.addRow("字体",self.font_family)
        self.chrome = W.QCheckBox("使用自定义标题栏（平台支持时）")
        self.chrome.setChecked(True)
        self.advanced_form.addRow("窗口", self.chrome)
        self.note = label("未覆盖的选项沿用预设；修改仅在本次应用中生效。", 9, muted=True)
        self.note.setWordWrap(True)
        self.note.setAccessibleName("主题更新状态")
        buttons = compact_row(action("应用外观", self.apply, primary=True), action("恢复原生", self.native))
        layout.addSpacing(4)
        buttons.setMaximumWidth(300)
        layout.addWidget(buttons)
        self.note.setMaximumWidth(780)
        layout.addWidget(self.note)
        layout.addStretch()
        # 编辑中采用显式“应用”避免反复重建标题栏及意外丢失焦点。
        self.fields["theme"].currentIndexChanged.connect(self._reset_overrides)
        for select in self.fields.values():
            select.currentIndexChanged.connect(self._draft_changed)
        self.accent.textEdited.connect(self._draft_changed)
        self.font_family.textEdited.connect(self._draft_changed)
        self.chrome.clicked.connect(self._draft_changed)
        opts=get_theme()
        self.refresh(opts)
        from sindreqtstyle.theme.manager import manager
        manager().themeChanged.connect(self._theme_changed)
        self.resize(540, 720)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "groups_layout"):
            direction = (W.QBoxLayout.Direction.LeftToRight if self.width() >= 820
                         else W.QBoxLayout.Direction.TopToBottom)
            if self.groups_layout.direction() != direction:
                self.groups_layout.setDirection(direction)

    @Slot()
    def _theme_changed(self):
        from sindreqtstyle import get_theme
        self.refresh(get_theme())

    def _reset_overrides(self,*args):
        for key in self.fields:
            if key not in {"theme","mode"}:
                self.fields[key].setCurrentIndex(0)
        self.accent.clear()
        self.font_family.clear()

    def _draft_changed(self, *_):
        self.note.setText("有未应用的修改。点击“应用外观”后才会更新所有窗口。")

    def refresh(self, opts):
        # 表单显示用户提交的请求，不把渲染所用的实际颜色等默认值锁成显式覆盖。
        from sindreqtstyle.theme.manager import current_request
        request = current_request()
        for key, select in self.fields.items():
            value = request.get(key)
            if key == "theme":
                value = opts["theme"] if opts["theme"] != "native" else "modern"
            elif key == "mode":
                value = request.get("mode") or "system"
            idx = select.findData(value)
            with C.QSignalBlocker(select):
                select.setCurrentIndex(max(0, idx))
        current = opts.get("theme", "native")
        if current == "native":
            self.applied_line.setText("当前使用 Qt 原生外观。")
        else:
            mode = {"light": "浅色", "dark": "深色"}.get(opts.get("resolved_mode"), "跟随系统")
            density = {"normal": "常规", "compact": "紧凑", "comfortable": "宽松"}.get(opts.get("density"), "预设")
            self.applied_line.setText(f"当前已应用：{current.title()}  ·  {mode}  ·  {density}密度")
        self.note.setText("未覆盖的选项沿用预设；修改仅在本次应用中生效。")
        self.accent.setText(request.get("accent") or "")
        self.accent.setPlaceholderText(opts.get("accent") or "主题默认，例如 #3478F6")
        self.font_family.setText(request.get("font") or "")
        self.font_family.setPlaceholderText(str(opts.get("font") or "系统默认"))
        self.chrome.setChecked(bool(request.get("titlebar", True)) if opts["theme"] != "native" else True)

    def apply(self):
        from sindreqtstyle import get_theme, set_theme
        values={key: select.currentData() for key,select in self.fields.items() if select.currentData() is not None}
        value = self.accent.text().strip()
        if value and (len(value) != 7 or not value.startswith("#") or not G.QColor(value).isValid()):
            self.note.setText("品牌色应使用六位十六进制颜色，例如 #3478F6。")
            self.accent.setFocus()
            return
        values.update(accent=value or None,font=self.font_family.text().strip() or None,titlebar=self.chrome.isChecked())
        try:
            set_theme(**values)
        except (ValueError,TypeError,RuntimeError) as exc:
            self.note.setText(f"未能应用：{exc}")
            return
        self.refresh(get_theme())
        self.note.setText("已应用；所有窗口共用当前主题。")
        self.changed.emit()

    def native(self):
        from sindreqtstyle import get_theme, set_theme
        set_theme("native")
        self.refresh(get_theme())
        self.note.setText("已恢复应用的原生外观。")
        self.changed.emit()

    changed=Signal()


class Gallery(W.QMainWindow):
    """集中演示公共 API、控件状态、窗口、多主题和性能测量。"""

    PAGE_NAMES=("检验工作台","输入与反馈","数据视图","窗口与停靠","扩展组件","主题编辑器")
    def __init__(self):
        super().__init__()
        from sindreqtstyle import get_icon, get_themes
        self.setWindowIcon(get_icon("layers"))
        self.setWindowTitle("SindreQtStyle   /   工作台")
        self.resize(1280,820)
        self._windows = []
        self._comparison = None
        self._benchmark = None
        # 文档操作跟随当前文档；全局外观选择在导航底部，两者不占用两道平行的工具栏。
        tools = W.QToolBar("工作台操作", self)
        tools.setObjectName("gallery_toolbar")
        tools.setMovable(False)
        self.toolbar = tools
        tools.setIconSize(C.QSize(17,17))
        tools.setToolButtonStyle(C.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tools.layout().setSpacing(6)
        document_key = self.document_key = label("", 9, muted=True)
        document_key.setObjectName("galleryDocumentKey")
        tools.addWidget(document_key)
        self.preset=W.QComboBox()
        self.preset.setAccessibleName("视觉主题")
        self.preset.setObjectName("presetPicker")
        for name in get_themes():
            if name!="native":
                self.preset.addItem(name.title(),name)
        self.preset.addItem("Qt 原生","native")
        self.mode=W.QComboBox()
        self.mode.setAccessibleName("色彩模式")
        for name,value in (("跟随系统","system"),("浅色","light"),("深色","dark")):
            self.mode.addItem(name,value)
        stretch=W.QWidget()
        stretch.setSizePolicy(W.QSizePolicy.Policy.Expanding,W.QSizePolicy.Policy.Preferred)
        tools.addWidget(stretch)
        compare_action = tools.addAction(get_icon("panel"), "原生对照")
        compare_action.setToolTip("另起原生 Qt 进程，取得同一页面的真实对照截图")
        compare_action.triggered.connect(self.compare)
        export=tools.addAction(get_icon("save"), "导出截图")
        export.triggered.connect(self.export)
        # macOS 保留系统菜单；其它平台把这些低频动作收在同一个可键盘操作的菜单。
        system_menu = self.menuBar()
        system_menu.setVisible(system_menu.isNativeMenuBar())
        appmenu = W.QMenu("工作台", self)
        viewmenu = W.QMenu("窗口", self)
        appmenu.addAction(compare_action)
        appmenu.addAction(export)
        appmenu.addSeparator()
        appmenu.addAction("局部切换耗时",self.benchmark)
        find = appmenu.addAction("查找命令…",self.open_commands,G.QKeySequence.StandardKey.Find)
        self.addAction(find)
        appmenu.addMenu(viewmenu)
        quit_action = appmenu.addAction("关闭",self.close,G.QKeySequence.StandardKey.Close)
        self.addAction(quit_action)
        viewmenu.addAction("新建检验窗口",self.open_sample)
        viewmenu.addAction("显示停靠面板",self.toggle_dock)
        viewmenu.addAction("独立主题编辑器",self.open_editor)
        settings = W.QToolButton()
        settings.setIcon(get_icon("menu"))
        settings.setAutoRaise(True)
        settings.setAccessibleName("更多工作台操作")
        settings.setToolTip("更多工作台操作")
        settings.setPopupMode(W.QToolButton.ToolButtonPopupMode.InstantPopup)
        settings.setMenu(appmenu)
        tools.addWidget(settings)
        if system_menu.isNativeMenuBar():
            system_menu.addMenu(appmenu)
        outer = W.QWidget()
        self.setCentralWidget(outer)
        split = W.QHBoxLayout(outer)
        split.setContentsMargins(0,0,0,0)
        split.setSpacing(0)
        rail=W.QFrame()
        rail.setObjectName("galleryRail")
        navouter=W.QVBoxLayout(rail)
        navouter.setContentsMargins(14,20,14,16)
        navouter.setSpacing(6)
        # 工作区身份、导航与当前文件是三种不同的信息，不使用无意义的序号。
        brand = W.QHBoxLayout()
        brand.setSpacing(10)
        emblem = W.QLabel()
        emblem.setObjectName("galleryEmblem")
        emblem.setFixedSize(34,34)
        emblem.setAlignment(C.Qt.AlignmentFlag.AlignCenter)
        self.emblem = emblem
        brand.addWidget(emblem)
        name = W.QVBoxLayout()
        name.setSpacing(0)
        name.addWidget(label("Sindre",15,True))
        name.addWidget(label("桌面工作台",9,False,True))
        brand.addLayout(name,1)
        navouter.addLayout(brand)
        navouter.addSpacing(21)
        navouter.addWidget(label("  工作空间",9,True,True))
        self.nav=W.QListWidget()
        self.nav.setAccessibleName("标本导航")
        self.nav.setObjectName("galleryNavigation")
        self.nav.setHorizontalScrollBarPolicy(C.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setFrameShape(W.QFrame.Shape.NoFrame)
        self.nav.setIconSize(C.QSize(16,16))
        for name,icon in zip(self.PAGE_NAMES,("layers","settings","grid","panel","plus","sun")):
            item=W.QListWidgetItem(get_icon(icon),name)
            item.setSizeHint(C.QSize(106,37))
            self.nav.addItem(item)
        navouter.addWidget(self.nav,1)
        appearance = W.QFrame()
        appearance.setObjectName("galleryAppearance")
        appearance_layout = W.QVBoxLayout(appearance)
        appearance_layout.setContentsMargins(2, 12, 2, 0)
        appearance_layout.setSpacing(6)
        appearance_layout.addWidget(label("外观", 9, True, True))
        appearance_layout.addWidget(self.preset)
        appearance_layout.addWidget(self.mode)
        navouter.addWidget(appearance)
        split.addWidget(rail)
        self.rail=rail
        self.pages=W.QStackedWidget()
        self.pages.setObjectName("specimenPages")
        self.indexed=[]
        for factory in (inspection,input_page,data_page,windows_page,extra_page):
            self._add_page(factory(self))
        self.editor=Editor()
        self._add_page(self.editor)
        document = W.QWidget()
        document_layout = W.QVBoxLayout(document)
        document_layout.setContentsMargins(0, 0, 0, 0)
        document_layout.setSpacing(0)
        document_layout.addWidget(tools)
        document_layout.addWidget(self.pages, 1)
        split.addWidget(document, 1)
        self.nav.currentRowChanged.connect(self.select_page)
        self.nav.setCurrentRow(0)
        self._dock = None
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().showMessage("就绪   ·   数据及图纸均为合成示例")
        self.status=label("",8,True,True)
        self.statusBar().addPermanentWidget(self.status)
        self.preset.currentIndexChanged.connect(self.apply_preset)
        self.mode.currentIndexChanged.connect(self.apply_mode)
        from sindreqtstyle.theme.manager import manager
        manager().themeChanged.connect(self.refresh)
        self.refresh()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"rail"):
            self.rail.setFixedWidth(158 if self.width()<980 else 198)

    def select_page(self, index):
        """工具带随导航进入实际页面，离开检验单后不再显示其工件编号。"""
        if 0 <= index < len(self.PAGE_NAMES):
            self.pages.setCurrentIndex(index)
            self.document_key.setText("工作空间    /    " + self.PAGE_NAMES[index])

    def _add_page(self,page):
        holder=W.QScrollArea()
        holder.setFrameShape(W.QFrame.Shape.NoFrame)
        holder.setWidgetResizable(True)
        holder.setWidget(page)
        self.indexed.append(page)
        self.pages.addWidget(holder)

    def apply_preset(self,*args):
        from sindreqtstyle import set_theme
        set_theme(self.preset.currentData(),mode=self.mode.currentData())
        self.refresh()

    def apply_mode(self, *args):
        from sindreqtstyle import get_theme, set_theme
        from sindreqtstyle.theme.manager import current_request
        if get_theme()["theme"] == "native":
            return
        # 保留已提交的显式选项。未应用的表单与此操作完全隔离。
        request = current_request()
        request["mode"] = self.mode.currentData()
        try:
            set_theme(**request)
        finally:
            # 即使主题层出现异常，选择器也不能显示尚未生效的色彩模式。
            self.refresh()

    @Slot()
    def refresh(self):
        from sindreqtstyle import get_theme
        opts=get_theme()
        for picker, key, default in ((self.preset,"theme","native"),(self.mode,"mode","system")):
            with C.QSignalBlocker(picker):
                picker.setCurrentIndex(max(0,picker.findData(opts.get(key,default))))
        self.mode.setEnabled(opts.get("theme")!="native")
        from sindreqtstyle import get_icon
        # 这个标记使用当前内容色，切换主题时也重新取色；不固化第三方字体或素材。
        mark = get_icon("layers", color=self.palette().color(G.QPalette.ColorRole.WindowText))
        self.emblem.setPixmap(icon_pixmap(mark, C.QSize(21,21), self.devicePixelRatioF()))
        self.status.setText(f"  {opts.get('theme','native').upper()}   /   {opts.get('resolved_mode','system').upper()}   ")

    def record_inspection(self):
        number=self.records.rowCount()
        self.records.insertRow(number)
        for c, txt in enumerate(("人工复核","图纸修订 C","已确认","通过")):
            self.records.setItem(number,c,W.QTableWidgetItem(txt))
        self.record_total.setText(f"{number+1} 项   ·   单位 mm")
        self.records.selectRow(number)
        self.statusBar().showMessage(f"已添加第 {number+1} 条记录",3000)
        Toast("已记录复核",self)

    def _show(self,widget):
        widget.setAttribute(C.Qt.WidgetAttribute.WA_DeleteOnClose)
        self._windows.append(widget)
        def forget(*args):
            if widget in self._windows:
                self._windows.remove(widget)
        widget.destroyed.connect(forget)
        widget.show()
        return widget

    def open_editor(self):
        ed=Editor()
        return self._show(ed)

    def open_sample(self, modal=False):
        win=W.QDialog(self) if modal else W.QWidget(None,C.Qt.WindowType.Window)
        win.setWindowTitle("检验参数 · 独立窗口")
        if modal:
            win.setWindowModality(C.Qt.WindowModality.WindowModal)
        layout=W.QVBoxLayout(win)
        layout.addWidget(label("样件备注",14,True))
        layout.addWidget(W.QLineEdit("FIX-104 / 独立窗口"))
        layout.addWidget(action("完成",win.close,primary=True))
        win.resize(360,180)
        return self._show(win)

    def open_message(self):
        msg=W.QMessageBox(W.QMessageBox.Icon.Information,"检查结果","已完成样件检验。",W.QMessageBox.StandardButton.Ok,self)
        return self._show(msg)

    def open_wizard(self):
        wiz=W.QWizard(self)
        wiz.setWindowTitle("创建检验单")
        for name,body in (("选择工件","定位法兰 / FIX–104"),("完成","演示工单已就绪。")):
            page=W.QWizardPage(); page.setTitle(name)
            W.QVBoxLayout(page).addWidget(W.QLabel(body)); wiz.addPage(page)
        return self._show(wiz)

    def toggle_dock(self):
        if self._dock is None:
            self._dock=W.QDockWidget("检查清单",self)
            self._dock.setObjectName("galleryChecklist")
            items=W.QListWidget(); items.addItems(["确认材料","复核尺寸","保存记录"])
            self._dock.setWidget(items)
            self.addDockWidget(C.Qt.DockWidgetArea.RightDockWidgetArea,self._dock)
        else:
            self._dock.setVisible(not self._dock.isVisible())

    def open_commands(self):
        dlg=CommandPalette(self.PAGE_NAMES,self)
        dlg.selected.connect(lambda name:self.nav.setCurrentRow(self.PAGE_NAMES.index(name)))
        return self._show(dlg)

    def export(self):
        path,_=W.QFileDialog.getSaveFileName(self,"导出当前 Qt 客户区","sindreqtstyle.png","PNG 图像 (*.png)")
        if path:
            ok=self.grab().save(path,"PNG")
            self.statusBar().showMessage("已导出 PNG" if ok else "保存失败，请检查路径或写入权限。",5000)

    def benchmark(self):
        from sindreqtstyle import set_theme
        from sindreqtstyle.theme.manager import current_request
        if self._benchmark:
            return
        original = current_request() or {"theme": "native"}
        self._benchmark=True
        try:
            samples=[]
            for name in ("modern","premium","studio"):
                start=perf_counter()
                set_theme(name,mode="light")
                W.QApplication.sendPostedEvents(None, C.QEvent.Type.LayoutRequest)
                self.grab()
                samples.append(f"{name} {(perf_counter()-start)*1000:.1f} ms")
        finally:
            set_theme(**original)
            self._benchmark=None
            self.refresh()
        self.statusBar().showMessage("本窗口切换至完成一次 Qt 抓图（非 FPS/硬件验收）： "+"  ·  ".join(samples),14000)

    def compare(self):
        """另起原生 QApplication，避免切换当前窗口、焦点和主题。"""
        if self._comparison is not None:
            self.statusBar().showMessage("正在生成原生对照…",3000)
            return
        temp = C.QTemporaryDir()
        if not temp.isValid():
            self.statusBar().showMessage("临时目录不可写，无法生成对照。",5000)
            return
        page_index = self.nav.currentRow()
        page = self.indexed[page_index]
        tabs = page.findChild(W.QTabWidget) or page.findChild(W.QToolBox)
        tab_index = tabs.currentIndex() if tabs is not None else None
        ctx = {"tmp":temp,"images":[],"index":0}
        process = C.QProcess(self)
        # 双绑定环境下，原生对照的子进程也必须沿用当前应用的 Qt 版本。
        env = C.QProcessEnvironment.systemEnvironment()
        env.insert("QT_API", BINDING.lower())
        process.setProcessEnvironment(env)
        ctx["proc"] = process
        self._comparison=ctx
        import json

        from sindreqtstyle.theme.manager import current_request
        from sindreqtstyle.theme.tokens import presets
        # 两侧在各自新进程中用同一布局、数据和尺寸；仅继承已经提交的请求。
        snapshot = current_request()
        preset_name = snapshot.pop("theme", "native")
        requests = [("native", {}), (preset_name, snapshot)]
        # add_theme() 属于当前进程。只向子进程传当前已注册主题的受校验设计参数；
        # 不复制应用的其它预设、工作目录内容或未提交表单。
        current_preset = presets().get(preset_name) if preset_name != "native" else None
        timer=C.QTimer(process);timer.setSingleShot(True)
        def stop(*_):
            timer.stop()
            self._comparison=None
            process.deleteLater()
        def failed(*_):
            if self._comparison is ctx:
                self.statusBar().showMessage("原生截图进程未成功完成。可直接使用 Gallery 的 --capture 命令检查。",6000)
                stop()
        def start():
            i=ctx["index"]
            preset,kwargs=requests[i]
            path=temp.filePath(f"side-{i}.png")
            arguments = ["-m", "sindreqtstyle.widgets.gallery", "--capture", path, "--preset", preset,
                         "--settings", json.dumps(kwargs), "--size", f"{self.width()}x{self.height()}",
                         "--page", str(page_index), "--locale", C.QLocale().name()]
            if tab_index is not None:
                arguments.extend(("--tab", str(tab_index)))
            if i == 1 and current_preset is not None:
                arguments.extend(("--preset-config", json.dumps(current_preset)))
            process.start(sys.executable, arguments)
            timer.start(45000)
        def finished(code,*_):
            if self._comparison is not ctx: return
            timer.stop()
            if code != 0: failed(); return
            image=G.QImage(temp.filePath(f"side-{ctx['index']}.png"))
            if image.isNull(): failed(); return
            ctx["images"].append(image)
            if ctx["index"]==0:
                ctx["index"]=1
                start();return
            self._show_compare(ctx["images"])
            stop()
        timer.timeout.connect(process.kill)
        process.finished.connect(finished)
        process.errorOccurred.connect(failed)
        self.statusBar().showMessage("正在渲染当前页签的两份初始数据对照…",5000)
        start()

    def _show_compare(self, images):
        dlg=W.QDialog(self)
        dlg.setWindowTitle("原生与当前样式 · 当前页签的初始样本")
        outer=W.QVBoxLayout(dlg)
        outer.addWidget(label("原生对照",16,True))
        outer.addWidget(label("同一页签，使用初始示例数据而非当前修改；均为真实 Qt 客户区，不含桌面阴影。",9,muted=True))
        cols=W.QHBoxLayout()
        outer.addLayout(cols)
        for text,img in zip(("Qt 原生","当前主题"),images):
            panel=card(text)
            picture=W.QLabel()
            picture.setObjectName("galleryRenderedComparison")
            picture.setAccessibleName(text + "原始画面")
            picture.setPixmap(G.QPixmap.fromImage(img).scaled(460,340,C.Qt.AspectRatioMode.KeepAspectRatio,C.Qt.TransformationMode.SmoothTransformation))
            panel.body.addWidget(picture)
            def save(image=img,suggest=text):
                name,_=W.QFileDialog.getSaveFileName(dlg,"导出原尺寸截图",suggest+".png","PNG (*.png)")
                if name:
                    ok=image.save(name,"PNG")
                    self.statusBar().showMessage("已导出原尺寸图" if ok else "截图保存失败。",4000)
            panel.body.addWidget(action("另存原图",save))
            cols.addWidget(panel)
        self._show(dlg)

    def closeEvent(self,event):
        if self._comparison:
            self._comparison["proc"].kill()
            self._comparison["proc"].waitForFinished(1000)
        for window in self._windows.copy():
            window.close()
        super().closeEvent(event)


def _present(factory):
    """复用已有 GUI 的事件循环，单独运行时则拥有 QApplication 及其循环。"""
    existing=C.QCoreApplication.instance()
    if existing is not None and not isinstance(existing,W.QApplication):
        raise RuntimeError("已存在非 GUI 的 QCoreApplication；展示工作台需要 QApplication。")
    app=existing or W.QApplication(sys.argv[:1])
    if C.QThread.currentThread() != app.thread():
        raise RuntimeError("请在 Qt GUI 主线程中打开工作台。")
    if existing is None:
        from sindreqtstyle import set_theme
        set_theme("modern")
    window=factory()
    # Python 保留无父对象窗口；关闭即移除，避免长期运行应用中的窗口泄漏。
    if not hasattr(app,"_sindreqtstyle_demo_windows"):
        app._sindreqtstyle_demo_windows=[]
    refs=app._sindreqtstyle_demo_windows
    refs.append(window)
    window.setAttribute(C.Qt.WidgetAttribute.WA_DeleteOnClose)
    def cleanup(*args):
        if window in refs: refs.remove(window)
    window.destroyed.connect(cleanup)
    window.show()
    if existing is None:
        return app.exec()
    return window


def show_gallery():
    """打开真实 Qt 控件工作台；嵌入 GUI 时返回窗口，独立运行时返回退出码。"""
    return _present(Gallery)


def show_theme_editor():
    """打开独立主题编辑器；已有 QApplication 时不嵌套启动事件循环。"""
    return _present(Editor)


def main(argv=None):
    import json
    parser=argparse.ArgumentParser(description="SindreQtStyle 原生控件工作台")
    parser.add_argument("--preset",default="modern")
    parser.add_argument("--mode",default="system",choices=["system","light","dark"])
    parser.add_argument("--size",default="1280x820")
    parser.add_argument("--capture",type=Path)
    parser.add_argument("--locale", default="zh_CN",
                        help="独立中文演示使用的界面区域，例如 zh_CN；传 system 保留系统设置。")
    page_names = ("inspection", "input", "data", "windows", "extras", "editor")
    tab_names = {1: ("fields", "states", "calendar"),
                 2: ("table", "tree", "list", "tree-items"),
                 3: ("mdi", "platform"), 4: ("common", "advanced")}
    parser.add_argument("--page", default="inspection", help="页面: " + " / ".join(page_names))
    parser.add_argument("--tab", help="页面内页签：索引或语义名称，如 input states，data tree")
    parser.add_argument("--settings",default="{}",help=argparse.SUPPRESS)
    parser.add_argument("--preset-config", help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    try:
        width,height=(int(x) for x in args.size.lower().split("x"))
        if not (320<=width<=8192 and 240<=height<=8192): raise ValueError
        config=json.loads(args.settings)
        if not isinstance(config,dict): raise ValueError
    except (ValueError,TypeError):
        parser.error("尺寸格式应为 1280x820，范围 320×240 至 8192×8192；settings 应为 JSON 对象。")
    def section(value, names):
        if value in names:
            return names.index(value)
        if value.isdecimal() and 0 <= int(value) < len(names):
            return int(value)
        parser.error("无效页面或页签: " + value + "；可选：" + ", ".join(names))

    page_index = section(args.page, page_names)
    tab_index = section(args.tab, tab_names.get(page_index, ())) if args.tab is not None else None
    if W.QApplication.instance() is not None:
        parser.error("已有 Qt 应用时请调用 show_gallery()，命令行入口仅用于独立进程。")
    if args.locale != "system":
        locale = C.QLocale(args.locale)
        if locale.language() == C.QLocale.Language.C and args.locale != "C":
            parser.error("无法识别 --locale；请使用 zh_CN、en_US 或 system。")
        # 只在独立演示进程声明其界面语言。库 API 与嵌入宿主不改 Qt 或系统默认区域。
        C.QLocale.setDefault(locale)
    app=W.QApplication(sys.argv[:1])
    from sindreqtstyle import add_theme, set_theme
    config.setdefault("mode",args.mode)
    try:
        if args.preset_config:
            add_theme(args.preset, json.loads(args.preset_config), replace=True)
        set_theme(args.preset, **config)
    except (TypeError, ValueError) as exc:
        parser.error(str(exc))
    window=Gallery()
    window.resize(width,height)
    window.nav.setCurrentRow(page_index)
    if tab_index is not None:
        item = window.indexed[page_index]
        tabs = item.findChild(W.QTabWidget) or item.findChild(W.QToolBox)
        if tabs is None or tab_index >= tabs.count():
            parser.error("当前页面没有指定的页签")
        tabs.setCurrentIndex(tab_index)
    window.show()
    if args.capture:
        def capture():
            if not window.grab().save(str(args.capture),"PNG"):
                sys.stderr.write("无法保存 PNG，请检查目录及写权限。\n")
                app.exit(2);return
            app.exit(0)
        C.QTimer.singleShot(250,capture)
    return app.exec()


if __name__=="__main__":
    sys.exit(main())
