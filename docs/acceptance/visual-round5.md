# 第五轮：普通复核工作台的控件细节

以前一轮 `6315a27` 和本页所在修订的安装包，分别运行**同一个原生业务窗口**。宿主只有 PySide6 菜单、工具栏、QTableWidget、停靠面板、可勾选的 QGroupBox 和确认对话框，未设置业务 QSS。内容是合成测量数据。不是 Gallery、网页或系统截图。

[同窗细节前后对照](../screenshots/r5-native-details.png) · [Premium 深色完整原图](../screenshots/r5-native-premium-dark.png) · [逐主题实测及运行文件哈希](visual-round5.json)

| 核验项 | 第四轮 | 第五轮 |
| --- | --- | --- |
| 表格/可勾选分组空框，取轮廓实绘像素对内底色 | 三主题 × 明暗：1.33–1.72:1 | 3.56–4.25:1；使用已有的操作轮廓色，普通装饰线不加黑 |
| 分组复选区上边缘（同一窗口，默认字体） | 逻辑坐标 y = −1，上边缘被截 | y = 1，完整保留；文字仍用原生布局 |
| Premium 深色停靠栏：浮动 / 关闭图符 | 最强笔画像素 2.22 / 2.85:1 | 9.14 / 14.43:1；原生按钮、信号和自定义标题区不替换 |
| 停靠栏和分割器 | 整个拖拽区画实色；悬停整条高亮 | 只画 1 逻辑像素，悬停也只变这条线。6px 停靠命中区和宿主自定义 9px 分割区保持不变 |

分别在横、纵两个方向通过真实 Qt QWindow 发送按下、连续移动与释放，停靠区及分割器都实际移动了 35 个逻辑像素。六组同窗对照还验证了勾选、搜索/清除、菜单筛选、工具栏打开对话框、按钮按住、提交结果、停靠栏浮动/关闭/恢复、键盘选工件和恢复原生主题。应用自己给工具栏 QAction 的图标保持原样，不把改变宿主布局或图标算作主题改进。

**安装包验收。** Linux x86_64，Python 3.12.16，PySide6/Qt 6.12.1，offscreen 客户区。完整回归 167 通过、6 跳过（4 个 Windows 原生专项、2 个可选 VTK），四档独立 Qt 缩放进程 100% / 125% / 150% / 200%，定向各 8/8。该环境首次换肤并绘制 92.6 ms，热切换 P95 37.8 ms，首次 RSS 增量 12.15 MB，空闲 CPU 中位差 −0.16 个百分点；1000 次换肤及 1000 次建销没有崩溃、未归还的临时窗口为 0。RSS 样本不等价于长期零泄漏。

从安装 wheel 的环境执行定向回归：

```bash
python -m pytest --import-mode=importlib tests/visual/test_native_dock_details.py
```

设计参考是 [Apple 工具栏指引](https://developer.apple.com/design/human-interface-guidelines/toolbars) 与 [Fluent 2 的视觉层次](https://fluent2.microsoft.design/elevation)。这里只优化层次及可辨识性，不复制其图标或布局。以上证据不是物理 macOS / Windows 合成器、多屏实机或 RTX/VTK FPS 验收，也不代替用户对美观的确认。
