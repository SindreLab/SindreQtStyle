# 真实 Qt 控件截图

七张图使用同一个 Gallery、相同的合成工程数据，运行真实 Python 3.12.16 / PySide6 6.12.1。Linux Qt offscreen，1280×820 逻辑与物理像素，DPR=1。它们是客户端绘制结果，不包括桌面合成器、系统阴影、Windows Snap 菜单或硬件 GPU 验收。没有浏览器模拟、AI 生成图或第三方商业素材。

| 主题 | 浅色 | 深色 |
|---|---|---|
| 原生对照 | [原图](gallery-native-light.png) | 未单列 |
| Modern | [原图](gallery-modern-light.png) | [原图](gallery-modern-dark.png) |
| Premium | [原图](gallery-premium-light.png) | [原图](gallery-premium-dark.png) |
| Studio | [原图](gallery-studio-light.png) | [原图](gallery-studio-dark.png) |

在仓库根目录复现：

```bash
uv run python -m sindreqtstyle.widgets.gallery --preset premium --mode dark --size 1280x820 --capture premium-dark.png
```

[工作台完整说明](../../examples/README.md) · [发布验收边界](../acceptance/)

第二轮同一离屏 Qt 6.12.1 环境、DPR=1、1280×820 实拍：[Modern 深色输入状态](gallery-input-states.png) · [Premium 深色扩展组件（Spring 档，可实际切换开关）](gallery-extras-premium-dark.png)。静态截图仅说明实际 Qt 控件与布局，回弹和减少动效另由 Qt 交互测试验证。

子页布局验收：当前两幅状态图已随紧凑分组布局重新实拍；1920×1080 与窄至 810×820 的实际 Qt 客户区使用相同布局，宽屏双列、窄屏顺序排列，控件行高及宽度由几何回归核对。独立编辑器亦验证实际 900/540 宽度两种布局，不以窗口请求尺寸冒充物理显示。

## macOS / Fluent 视觉改版：先看这三张

- [同一份检验单改版前后](material-comparison.png)：两幅 1280×820 的真实 Qt 客户区统一缩放至 75%，上旧下新。[旧版完整原图](https://github.com/SindreLab/SindreQtStyle/blob/70e90e578563f929f7bbf6e6784a830fc82c862e/docs/screenshots/gallery-modern-light.png) · [新版完整原图](gallery-modern-light.png)。
- [Premium 两种色彩的普通/主按钮](material-button-states.png)：原生 QPushButton 默认、Qt 收到鼠标悬停、实际按下未释放三个状态。这里拼接同一按钮的原始像素，外框不跳动。可以运行 `python tests/visual/capture_material_detail.py buttons.png` 复现。
- [参数页原图](material-settings-light.png)：图标导航与内容共享对齐线；原生分组标题进入表面，删除多套嵌套边框，不改变表单点击或键盘操作。

[外观取舍与一手参考](../references/README.md) · [头图/子页/缩放证据与随附原图 SHA-256](material-evidence.json)。图纸为程序真实交互的合成数据，立体/正视、安装孔数量和尺寸标注都可切换。按压图关闭动效用于定位稳态，不能从静态帧推断动画流畅度。视觉是否满意仍由使用者决定。

## 第二轮通用原生控件复核

[Premium 浅色同窗对照](native-controls-round2-light.png) · [Premium 深色同窗对照](native-controls-round2-dark.png)

上方是 #3 第一轮 `367259dc`，下方为第二轮。在完全相同的 960×650、DPR=1 原生 QDialog、QListWidget、QGroupBox、输入和默认按钮上实拍，未使用工件预览或业务自定义样式；像素按原尺寸拼版。列表内缩选中、视觉留白和密度通过通用主题获得，不要求业务改布局代码。接续上节的 Gallery 及按钮对照仍是第一轮原图，独立保留作为历史证据。

Qt 的 ItemView 初始显示和模式切换可能保留上次原生尺寸/属性缓存。新实现仅在相应 Qt 事件到达后合并原生布局请求，必要时更新 QSS 属性缓存；不安装自定义 delegate、不替换业务模型、不启动全局轮询。初次显示、三档密度、显式尺寸提示、运行时图标模式、模型颜色、键盘选区、多列树和主题恢复均有实际回归。

[复现脚本](../../tests/visual/capture_native_settings.py)；从各独立安装环境运行 `python tests/visual/capture_native_settings.py light capture`（深色用 `dark`，Modern 用 `modern`）。[同窗 SHA-256 记录](native-controls-round2-evidence.json)。原生客户区不代表系统合成器、屏幕或用户审美签收。
