# SindreQtStyle

给已有的 **PySide6 Widgets** 应用换主题，不必改窗口继承关系，也不用换掉按钮和输入框。Modern 适合普通桌面工具；Premium 强调材质与反馈；Studio 为工具栏和三维工作区留出更多空间。

**当前是开发预览，不是 V1.0 正式版。** [研发及验收范围](docs/design/v1-plan.md) 区分设计目标和实测结果。本项目不会发布或改动你的应用。

## 先看实际效果

三套通用主题都支持浅色、深色和跟随系统。下面的 Premium 示例把设置、文件列表和导出对话框放在同一套界面里。图中内容为合成数据，截图来自运行中的 PySide6。

![Premium 浅色，设置页与主题选择](docs/screenshots/universal/premium-light-settings.png)

| 预设 | 适用场景 | 外观设置 | 普通表单只调用 `set_theme()` |
| --- | --- | --- | --- |
| Modern | 白色阅读面、蓝色操作，日常桌面工具 | [浅色](docs/screenshots/universal/modern-light-settings.png) · [深色](docs/screenshots/universal/modern-dark-settings.png) | [浅色](docs/screenshots/universal/modern-light-plain.png) · [深色](docs/screenshots/universal/modern-dark-plain.png) |
| Premium | 冰蓝背景、分层表面，偏好设置与内容管理 | [浅色](docs/screenshots/universal/premium-light-settings.png) · [深色](docs/screenshots/universal/premium-dark-settings.png) | [浅色](docs/screenshots/universal/premium-light-plain.png) · [深色](docs/screenshots/universal/premium-dark-plain.png) |
| Studio | 紧凑行高、青色焦点，表格与专业工作区 | [浅色](docs/screenshots/universal/studio-light-settings.png) · [深色](docs/screenshots/universal/studio-dark-settings.png) | [浅色](docs/screenshots/universal/studio-light-plain.png) · [深色](docs/screenshots/universal/studio-dark-plain.png) |

**接入已有应用**时，主题管理控件的颜色、尺寸和状态。导航结构、主题缩略图、示例图标及装饰由 [可选示例](examples/universal) 绘制。可用[同一表单的原生 Qt 基线](docs/screenshots/universal/native-light-plain.png)核对原有布局。

[文件列表](docs/screenshots/universal/studio-dark-files.png) · [行菜单](docs/screenshots/universal/premium-light-menu.png) · [导出对话框](docs/screenshots/universal/premium-light-dialog.png) · [实测与复现](docs/acceptance/visual-round7.md) · [原有工作台及历史对照](docs/screenshots/README.md)

## 从源码运行

```sh
git clone https://github.com/SindreLab/SindreQtStyle.git
cd SindreQtStyle
uv sync --locked --python 3.12
uv run python examples/universal/showcase.py --theme premium
# 关闭示例后也可以启动完整控件库
uv run python -c "from sindreqtstyle import show_gallery; show_gallery()"
```

正式运行时仅依赖 PySide6；本库不需要编译 C++。Gallery 是真实 Qt 应用，不是网页演示。

```python
from PySide6.QtWidgets import QApplication, QMainWindow
from sindreqtstyle import set_theme

app = QApplication([])
set_theme("modern")                   # 跟随系统色彩，自动处理兼容窗口
window = QMainWindow()
window.setWindowTitle("示例应用")
window.resize(1000, 660)
window.show()
app.exec()
```

## 切换与恢复

```python
from sindreqtstyle import get_theme, set_theme, set_titlebar

set_theme("premium", mode="dark", accent="#3478F6", animation="spring")
set_theme("studio", density="compact", titlebar=False)  # 整个应用沿用系统标题栏
set_titlebar(window, enabled=False)                    # 或：单独排除一个窗口
print(get_theme())                                     # 用户配置及实际深浅色
set_theme("native")                                    # 恢复接管前的全局设置
```

窗口拖动和缩放优先交给系统。已有无边框窗、原生文件选择器、弹出菜单及可能含原生渲染表面的窗口不强行接管。Glass 是局部控件材质。若需向支持的 Windows 显式请求系统背景，可传 `backdrop="mica"` 或 `backdrop="acrylic"`；系统读回成功也不等于实体桌面一定可见。**PyQt5 或 Qt Quick/QML 不属于本包的直接适配范围。**

- [API 与自定义主题](docs/api.md)
- [V1 设计与 18 项需求基线](docs/design/v1-plan.md) · [逐项已交付与未验收](docs/acceptance/v1-scope.md)
- [示例及运行方法](examples/README.md)
- [验收方法与平台限制](docs/acceptance/) · [Linux 真实 wheel 性能记录](docs/acceptance/linux-qt6.12-offscreen.md)
- [视觉参考](docs/references/)

公开展示源码与验证进度；正式版需要独立视觉、原生窗口及性能验收。
