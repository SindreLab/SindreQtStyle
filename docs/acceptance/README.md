# V1 验收手册

[第七轮通用主题、同窗对照、安装包回归及未验证范围](visual-round7.md)

标准不等于实测。源码合入、wheel 构建成功、自动测试通过、人工视觉确认、物理平台验收是五个不同的状态。结果要绑定同一候选提交，报告用「通过 / 未通过 / 未验证」；不能用平台降级掩盖产品阻断。

[真实 Linux 开发快照：wheel、DPI 原图、千次稳定性和 3000 次内存对照](linux-qt6.12-offscreen.md)。其他平台按各次 CI 实际结果单列。 另见[增量实测：锁定安装、软件 VTK 帧率、Windows DWM 和明确的失败项](desktop-preview-2.md)。

[本轮整合：真实控件、交互与仍待人工/设备验收的边界](visual-round3.md)。

## 最短复现路径

在目标桌面会话用 Python 3.12；终端在仓库根目录：

    uv sync --group dev
    uv run pytest
    uv run python examples/gallery.py
    uv run python tests/performance/bench.py --output bench.json
    uv run python tests/visual/capture_matrix.py --output qt-evidence --dpi-samples

性能报告使用当前真实 QPA、屏幕、PySide6/Qt/Python 版本；不记录用户名、主机名、家庭目录和病例。1000 次切换和 1000 次窗口销毁是各自独立的真实循环，不用 1000 次设置同一状态替代。短跑使用 --cycles 5 --samples 3 --idle 0.5，只做冒烟，不得用于发布。性能预算为目标，不是所有硬件的保证。

构建与隔离：用 uv build 先生成 sdist 再由 sdist 生成纯 Python wheel；用新的空 venv 安装 wheel，而非 --editable，然后离开源码目录测试。CI 用公开托管 Runner，不访问业务 Runner；不应将外部 PR 调度到私有设备。默认不上传到 PyPI、不部署 Release。

## 平台矩阵：必须记录实测，而非仅按 OS 数量统计

| 场景 | 自动化支持与界限 | 发布前证据 |
| --- | --- | --- |
| Windows 10 / Windows 11 | 托管 Windows Server 控件冒烟不能代替二者 | 实际任务栏、贴靠、跨显示器拖动、四角缩放、双击最大化、系统菜单；100/125/150/200% |
| Ubuntu X11 / Wayland | Xvfb/xcb 可验控件、样式和软件尺寸；Wayland 需要真实 compositor 并验证 QPA | Wayland 交给 compositor 移动/缩放；不可按 X11 假定绝对坐标 |
| macOS | cocoa 托管 UI 冒烟不等于实体多屏/原生面板 | 全屏/任务控制、保留原生对话框、恢复应用样式 |
| 1080p、2K、4K；CPU、RTX 3060 / 4090 | 软件离屏截图不得冒充桌面截图；缩放变量模拟不得冒充真实跨屏 | 同份 Gallery、QPA、物理像素和 Qt 逻辑像素、DPR、设备与 OS |
| VTK / OpenGL | 可选依赖；不能用计时器模拟 FPS | 同份真实场景、分辨率、窗口、交替比较 Native/主题；GPU、驱动、采样分布、无上下文重建 |

## 在目标桌面复现 VTK 对照

在 RTX 3060 或 RTX 4090 的**本机可见图形会话**中，从源码根目录运行下面命令；不要设置 `QT_QPA_PLATFORM=offscreen`。VTK 只安装到该次验收环境，不是本库运行依赖：

```bash
uv sync --locked --python 3.12
uv run --with vtk==9.3.1 python tests/performance/bench.py --vtk --cycles 1000 --samples 21 --output qt-vtk-report.json
```

分别保存两张卡各自的报告；先核对 Qt 平台、OpenGL renderer 和相同的视口像素，再比较 Native 与 Studio 的每组秒数/FPS。托管 X11 的 Mesa/llvmpipe 单项是软件 CPU 基线，不能填成任何一张实体 GPU 的结果。这个合成场景也不能替代实际 CAD 操作手感、Windows 贴靠或双屏拖动的确认。若 Qt、VTK 或平台不能创建安全上下文，标“未测”，不要换成离屏成绩。

## 路径与定量门槛

- 原生控件不替换；普通 QWidget/QMainWindow 与对话框、Dock、已显示窗口、已有无边框窗口、Popup/QMenu/Tooltip、系统文件对话框逐类测接管与回退。保留中央控件、菜单、已有 signal、焦点、几何尺寸、全屏/最大化和模态语义。捕获 Qt 样式解析错误。
- 全局恢复：先给宿主应用已有 QSS/QPalette，再切换三主题，最后 native；恢复之前保存的值，不能用「换成 Fusion」代替恢复。类/动态属性、复合控件和局部 QSS 也需核验。
- 首次设置主题 ≤200 ms；普通已显示窗口切换 ≤150 ms；冷热与分位数分别报告。空闲 CPU 相比 Native 增量 ≤1 个百分点，RSS 增量 ≤30 MB（十进制）。记录运行次数与冷启动口径，不把解释器启动算成主题设置。
- 1000 次真实主题切换、1000 次实际销毁窗口且无崩溃；记录预热后分段 RSS 曲线、存活对象。净 RSS 上升可能是内存分配器；单次差值或简单拟合不足以证明无泄漏。
- 全部目标 GPU 的真实 VTK FPS 损失 ≤3%。交互和分辨率一致，固定场景、旋转与代表性体量；记录独立样本，不用某一帧耗时反推整套 FPS。无硬件时标注「未验证」。
- 控件状态：正常、悬停、按压、选中、焦点、禁用、只读按各控件适用性验收。覆盖菜单显示、键盘 Tab/Space/方向键、弹窗开合。动画应可关，空闲无全局常驻动画；禁用状态不能仅用低对比文字。
- 审美按原计划计分：视觉25、原生控件15、标题栏稳定15、性能15、API10、维护10、跨平台5、文档5。未取得物理设备/分数/截图不猜测；正式发布需 ≥90 分且无阻断。实际审图者需逐条写依据；不得用自动化冒充人工确认或用户认可。

## 发布时证据应包括什么

明确提交、构建产物、复现命令、实测环境、原始 JSON/PNG、在该环境的失败与回退。不要上传机器环境变量、用户名、私有路径或真实业务数据。用于 Windows 窗框、Snap、多屏、原生对话框的证据应来自实际桌面，不是 QWidget.grab() 得到的只有客户区的截图。

[第五轮：普通原生业务窗口的停靠、分隔与复选细节](visual-round5.md)

[第六轮：选中行空框与表头焦点线的交接](visual-round6.md)
