# 原生控件怎样参与主题

通常无需改业务控件。先创建 QApplication，再调用 set_theme；已有窗口和后来创建的控件共用同一套调色板与样式。主题不会把一个 QPushButton 换成自定义按钮，也不会为了绘制背景而给整个 QWidget 树增加特效。

现成控件可按业务语义标记主操作或内容面板。在控件首次显示前设置属性即可：

~~~python
from PySide6.QtWidgets import QFrame, QPushButton

save = QPushButton("保存")
save.setProperty("sindreRole", "primary")  # 不修改焦点规则，也不自动接管回车键
panel = QFrame()
panel.setProperty("sindreRole", "panel")
~~~

QDialog 内的原生默认按钮也会自动获得主操作样式；如希望按 Enter 触发它，仍然使用 Qt 自身的 setDefault(True)。不要仅为着色把普通按钮设成默认按钮。可选的 sindreRole="muted" 对 QLabel 生效。已经显示后动态改变这些属性时，Qt 不保证立即重算 QSS 选择器，应显式对该控件 unpolish/polish 并 update，或在下一次主题切换时统一刷新。

## 控件覆盖方式

| 类别 | 实际控件 | 应用方式与保留行为 |
| --- | --- | --- |
| 操作 | QPushButton、QToolButton | 常态、聚焦、悬停、按压、选中、禁用；按压时内容轻微下沉，外部几何保持不变。普通、默认、扁平按钮和工具栏按钮保持原生事件。 |
| 勾选 | QCheckBox、QRadioButton | 描边、勾号、半选横线或圆点；三态、互斥和键盘切换仍由 Qt 处理。 |
| 编辑与数值 | QLineEdit、QTextEdit、QPlainTextEdit、QComboBox、QSpinBox、QDoubleSpinBox、QDateTimeEdit | 聚焦、只读或禁用使用不同状态；嵌套编辑器不再叠第二层边框。步进、下拉、光标和原生文本选择都保留。业务自绘 delegate 或富文本内容不会被重写。 |
| 连续值 | QSlider、QScrollBar、QProgressBar | 水平/垂直轨道和手柄、填充与步进；保留 Qt 的键盘、滚轮、翻页和拖动逻辑。原生不确定进度的动画与平台样式有关。 |
| 布局与标签 | QGroupBox、QFrame、QScrollArea、QTabWidget、QTabBar | 组选区、面板边框、四向标签选中标记。普通 QFrame 默认不填充背景；应用可通过 panel 标记选择内容面板。 |
| 模型视图 | QTableWidget / QTableView、QTreeWidget / QTreeView、QListWidget / QListView、QHeaderView | 表格网格、表头、树展开标记和条目选区。未选中条目保留 Qt model 的 BackgroundRole / ForegroundRole；不遍历大型模型设置逐项样式。 |
| 窗口工具 | QMenu、QMenuBar、QToolBar、QStatusBar、QDockWidget、QToolTip | 菜单项、分隔线、选中态、工具区、状态栏、停靠标题和提示。系统绘制的原生菜单或浮动窗口外框不保证可由 QSS 改色。 |
| 窗口与对话框 | QWidget、QMainWindow、QDialog、QMessageBox、QWizard | Window / WindowText 角色以及各子控件随主题更新；不粗暴给通用 QWidget/视口刷背景。顶层外框由窗口管理模块负责，不是 QSS 的职责。 |
| 专项控件 | QCalendarWidget、QToolBox、QMdiArea、QMdiSubWindow、QDial、QLCDNumber | 日历与工具箱复用原生子控件；MDI 保留窗口管理行为；旋钮、液晶数字依赖 Fusion/QPalette 原生绘制而非替换控件。 |

三档密度以 **Qt 逻辑像素** 计算；默认字体下，常规单行输入、下拉、数值和按钮目标为 26 / 32 / 40，而不是硬设固定高度。系统字体非常大、控件带多行内容或有业务最小尺寸时，允许 Qt 撑大以防文字裁切。

数值与日期输入统一使用 QSS 盒模型计算最小高度，而不是假设各平台 QStyle 为 SpinBox 增加相同的行框。仅在这一族控件使用 Qt 官方 `-qt-style-features` 设置，不替换应用的基础 QStyle；测试同时核对真实上下箭头命中区及字体尺寸。

## 验证边界

- 运行原生工作台：`from sindreqtstyle import show_gallery; show_gallery()`。
- 在安装开发依赖的环境运行：`python -m pytest tests/integration/test_native_controls.py`。
- 无显示器 Linux 可以指定 `QT_QPA_PLATFORM=offscreen`。可另在新进程设置 `QT_SCALE_FACTOR=1.5` 验证逻辑与设备像素的转换。
- 控件专项覆盖实际键鼠事件、QWidget.grab() 的真实渲染、LTR/RTL 编辑区与箭头命中、业务模型颜色和用户 QSS 保留。离屏证据不等价于 Windows/macOS/Wayland 合成器、物理显示器、高 DPI 热插拔或 VTK/GPU 帧率验收。
- 依据：[Qt 控件样式表参考](https://doc.qt.io/qt-6/stylesheet-reference.html)、[Qt 样式表语法](https://doc.qt.io/qt-6/stylesheet-syntax.html)。第三方截图与开源组件源码未复制进控件模板。
